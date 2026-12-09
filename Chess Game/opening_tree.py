"""Build and query an opening move tree from standard-chess PGN files."""

from collections import deque
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from fractions import Fraction
from heapq import nsmallest
from itertools import islice
from pathlib import Path
from typing import Optional, TextIO

import chess
import chess.pgn

from bst import BSTree


DEFAULT_MAX_PLIES = 12
DEFAULT_MIN_GAMES = 5
SAMPLE_PGN = Path(__file__).resolve().parent / "data" / "lichess_sample.pgn"


def position_key(board: chess.Board) -> str:
    """Keep the four FEN fields that identify the position for this explorer."""
    return board.epd(en_passant="legal")


@dataclass
class LoadReport:
    loaded: int = 0
    invalid: int = 0
    unsupported: int = 0
    empty: int = 0

    @property
    def read(self) -> int:
        return self.loaded + self.invalid + self.unsupported + self.empty


class _MainlineBuilder(chess.pgn.GameBuilder):
    def begin_variation(self):
        return chess.pgn.SKIP

    def end_variation(self):
        # The parser reports the closing parenthesis even for a skipped line.
        pass

    def visit_comment(self, comment):
        pass

    def visit_nag(self, nag):
        pass

    def visit_move(self, board, move):
        if not move:
            self.handle_error(ValueError("Null move in game."))
        super().visit_move(board, move)

    def visit_result(self, result):
        declared = self.game.headers["Result"]
        if declared not in ("*", result):
            self.handle_error(ValueError("Conflicting PGN results."))
        super().visit_result(result)

    def handle_error(self, error):
        self.game.errors.append(error)


def standard_games(
    source: TextIO, report: LoadReport, max_games: Optional[int] = None
) -> Iterator[chess.pgn.Game]:
    """Stream legal mainlines from the standard starting position."""
    while max_games is None or report.read < max_games:
        game = chess.pgn.read_game(source, Visitor=_MainlineBuilder)
        if game is None:
            return
        if game.errors:
            report.invalid += 1
            continue
        board = game.board()
        if board.uci_variant != "chess" or board.chess960 or board.fen() != chess.STARTING_FEN:
            report.unsupported += 1
            continue
        if not game.variations:
            report.empty += 1
            continue
        report.loaded += 1
        yield game


@dataclass
class GameStats:
    white_wins: int = 0
    draws: int = 0
    black_wins: int = 0
    unknown: int = 0

    @property
    def completed(self) -> int:
        return self.white_wins + self.draws + self.black_wins

    @property
    def games(self) -> int:
        return self.completed + self.unknown

    def record(self, result: str) -> None:
        if result == "1-0":
            self.white_wins += 1
        elif result == "1/2-1/2":
            self.draws += 1
        elif result == "0-1":
            self.black_wins += 1
        else:
            self.unknown += 1

    def win_percentage(self, color: chess.Color) -> Optional[Fraction]:
        if not self.completed:
            return None
        wins = self.white_wins if color == chess.WHITE else self.black_wins
        return Fraction(100 * wins, self.completed)


@dataclass(eq=False)
class OpeningNode:
    fen: str
    san: str = ""
    ply: int = 0
    parent: Optional["OpeningNode"] = field(default=None, repr=False)
    children: dict[str, "OpeningNode"] = field(default_factory=dict, repr=False)
    stats: GameStats = field(default_factory=GameStats)

    @property
    def line(self) -> tuple[str, ...]:
        """Return the SAN moves from the starting position to this node."""
        moves = []
        node = self
        while node.parent is not None:
            moves.append(node.san)
            node = node.parent
        return tuple(reversed(moves))


def _popularity_key(node: OpeningNode) -> tuple[int, tuple[str, ...]]:
    return -node.stats.games, node.line


class OpeningTree:
    def __init__(self):
        self.root = OpeningNode(chess.STARTING_FEN)
        self.report = LoadReport()
        self.positions = {position_key(chess.Board()): [self.root]}

    @classmethod
    def from_pgn(
        cls,
        *sources: TextIO,
        max_plies: int = DEFAULT_MAX_PLIES,
        min_games: int = DEFAULT_MIN_GAMES,
        max_games: Optional[int] = None,
    ) -> "OpeningTree":
        """Read one or more PGN streams, prune infrequent lines, and index the FENs."""
        if max_plies < 1 or min_games < 1 or (max_games is not None and max_games < 1):
            raise ValueError("Depth and game limits must be positive.")

        tree = cls()
        for source in sources:
            for game in standard_games(source, tree.report, max_games):
                tree._record_game(game, max_plies)
        tree._prune_and_index(min_games)
        return tree

    def _record_game(self, game: chess.pgn.Game, max_plies: int) -> None:
        board = game.board()
        result = game.headers["Result"]
        node = self.root
        node.stats.record(result)
        for move in islice(game.mainline_moves(), max_plies):
            uci = move.uci()
            child = node.children.get(uci)
            if child is None:
                san = board.san(move)
                board.push(move)
                child = OpeningNode(board.fen(), san, node.ply + 1, node)
                node.children[uci] = child
            else:
                board.push(move)
            child.stats.record(result)
            node = child

    def _prune_and_index(self, min_games: int) -> None:
        self.positions.clear()
        pending = [self.root]
        while pending:
            node = pending.pop()
            key = node.fen.rsplit(" ", 2)[0]
            self.positions.setdefault(key, []).append(node)
            node.children = {
                uci: child for uci, child in node.children.items()
                if child.stats.games >= min_games
            }
            pending.extend(reversed(node.children.values()))

    def find_position(self, fen: str) -> tuple[OpeningNode, ...]:
        """Return all retained move orders for a four- or six-field FEN."""
        fields = fen.split()
        if len(fields) not in (4, 6):
            raise ValueError("Enter a four- or six-field FEN.")
        board = chess.Board(" ".join(fields))
        if not board.is_valid():
            raise ValueError("The FEN describes an invalid chess position.")
        return tuple(self.positions.get(position_key(board), ()))

    def follow(self, node: OpeningNode, moves: Iterable[str]) -> OpeningNode:
        """Follow a sequence of SAN or UCI moves through retained branches."""
        board = chess.Board(node.fen)
        for token in moves:
            try:
                move = board.parse_san(token)
            except ValueError:
                try:
                    move = board.parse_uci(token)
                except ValueError:
                    raise ValueError(f"Illegal or ambiguous move {token!r}.") from None
            if not move:
                raise ValueError(f"Illegal move {token!r}.")
            child = node.children.get(move.uci())
            if child is None:
                raise ValueError(f"No retained branch for {board.san(move)}.")
            node = child
            board.push(move)
        return node

    def walk(
        self, node: Optional[OpeningNode] = None, *,
        order: str = "dfs", depth: Optional[int] = None
    ) -> Iterator[OpeningNode]:
        """Yield the start node and its descendants in DFS or BFS order."""
        if order not in ("dfs", "bfs"):
            raise ValueError("Traversal order must be dfs or bfs.")
        if depth is not None and depth < 0:
            raise ValueError("Traversal depth must be nonnegative.")

        start = self.root if node is None else node
        frontier = deque([start])
        depth_first = order == "dfs"
        while frontier:
            current = frontier.pop() if depth_first else frontier.popleft()
            yield current
            if depth is None or current.ply - start.ply < depth:
                children = current.children.values()
                frontier.extend(reversed(children) if depth_first else children)

    def top_moves(self, node: OpeningNode, limit: int) -> list[OpeningNode]:
        if limit < 1:
            raise ValueError("The move limit must be positive.")
        return nsmallest(limit, node.children.values(), key=_popularity_key)

    def _variations(self, node: OpeningNode, plies: int) -> Iterator[OpeningNode]:
        if plies < 1:
            raise ValueError("Variation depth must be positive.")
        target = node.ply + plies
        return (child for child in self.walk(node, depth=plies) if child.ply == target)

    def top_variations(self, node: OpeningNode, plies: int, limit: int) -> list[OpeningNode]:
        if limit < 1:
            raise ValueError("The variation limit must be positive.")
        return nsmallest(limit, self._variations(node, plies), key=_popularity_key)

    def kth_variation(self, node: OpeningNode, plies: int, rank: int) -> OpeningNode:
        """Rank same-length continuation lines by frequency using the HW08 BST."""
        entries = {_popularity_key(child): child for child in self._variations(node, plies)}
        index = BSTree.from_sorted(sorted(entries))
        return entries[index.kth_smallest(rank)]

    def moves_in_win_rate_range(
        self, node: OpeningNode, lower: float, upper: float,
        color: chess.Color = chess.WHITE
    ) -> list[OpeningNode]:
        """Return next moves within the inclusive percentage bounds via BST search."""
        low, high = Fraction(str(lower)), Fraction(str(upper))
        if not 0 <= low <= high <= 100:
            raise ValueError("Enter increasing win percentages between 0 and 100.")

        by_rate: dict[Fraction, list[OpeningNode]] = {}
        for child in node.children.values():
            rate = child.stats.win_percentage(color)
            if rate is not None:
                by_rate.setdefault(rate, []).append(child)
        index = BSTree.from_sorted(sorted(by_rate))
        return [
            child
            for rate in index.range_query(low, high)
            for child in sorted(by_rate[rate], key=_popularity_key)
        ]
