"""Interactive and scripted terminal entry point for the opening explorer."""

import argparse
import cmd
from contextlib import ExitStack
from fractions import Fraction
from itertools import islice
import sys

import chess

from opening_tree import DEFAULT_MAX_PLIES, DEFAULT_MIN_GAMES, SAMPLE_PGN, OpeningTree


def positive_int(value):
    number = int(value)
    if number < 1:
        raise ValueError("Expected a positive integer.")
    return number


def format_line(node):
    return " ".join(
        f"{ply // 2 + 1}. {san}" if ply % 2 == 0 else san
        for ply, san in enumerate(node.line)
    ) or "Starting position"


def percent(part, whole):
    return f"{part / whole:.1%}" if whole else "-"


class Explorer(cmd.Cmd):
    intro = "Enter help for commands or moves to see the most played continuations."
    prompt = "opening> "

    def __init__(self, tree, stdout=None):
        super().__init__(stdout=stdout)
        self.tree = tree
        self.node = tree.root
        self.matches = ()
        self.command_failed = False

    def onecmd(self, line):
        self.command_failed = False
        try:
            return super().onecmd(line)
        except (ValueError, IndexError, ZeroDivisionError) as error:
            self._print(f"Error. {error}")
            self.command_failed = True
            return False

    def emptyline(self):
        return False

    def default(self, line):
        raise ValueError(f"Unknown command {line.split()[0]!r}. Enter help for commands.")

    def _print(self, message=""):
        print(message, file=self.stdout)

    def _show_rows(self, nodes, *, lines=False):
        if not nodes:
            self._print("No matching continuations.")
            return

        label = "Variation" if lines else "Move"
        self._print(
            f"{'Games':>7}  {'Share':>7}  {'White':>7}  {'Draw':>7}  "
            f"{'Black':>7}  {'Unknown':>7}  {label}"
        )
        for node in nodes:
            stats = node.stats
            self._print(
                f"{stats.games:7,}  {percent(stats.games, self.node.stats.games):>7}  "
                f"{percent(stats.white_wins, stats.completed):>7}  "
                f"{percent(stats.draws, stats.completed):>7}  "
                f"{percent(stats.black_wins, stats.completed):>7}  {stats.unknown:7,}  "
                f"{format_line(node) if lines else node.san}"
            )

    def _select(self, node):
        self.node = node
        self._print(f"{format_line(node)}  |  {node.stats.games:,} games")

    def do_show(self, arg):
        """show   Display the board, line, FEN, and game outcomes."""
        if arg:
            raise ValueError("Use show without arguments.")
        self._print(format_line(self.node))
        board = chess.Board(self.node.fen)
        for rank, row in zip(range(8, 0, -1), str(board).splitlines()):
            self._print(f"{rank}  {row}")
        self._print("   a b c d e f g h")
        self._print(f"{'White' if board.turn else 'Black'} to move  |  FEN {self.node.fen}")
        stats = self.node.stats
        self._print(
            f"{stats.games:,} games  |  White wins {stats.white_wins:,}  |  "
            f"Draws {stats.draws:,}  |  Black wins {stats.black_wins:,}  |  "
            f"Unknown {stats.unknown:,}"
        )

    def do_moves(self, arg):
        """moves [k]   Show up to k next moves by games played. Default 10."""
        limit = positive_int(arg) if arg else 10
        self._show_rows(self.tree.top_moves(self.node, limit))

    def do_play(self, arg):
        """play <move>   Follow a move given in SAN (e4) or UCI (e2e4)."""
        if len(arg.split()) != 1:
            raise ValueError("Enter one move after play.")
        self._select(self.tree.follow(self.node, [arg]))

    def do_back(self, arg):
        """back   Go to the parent position."""
        if arg:
            raise ValueError("Use back without arguments.")
        if self.node.parent is None:
            self._print("Already at the starting position.")
            return
        self._select(self.node.parent)

    def do_root(self, arg):
        """root   Return to the starting position."""
        if arg:
            raise ValueError("Use root without arguments.")
        self._select(self.tree.root)

    def do_goto(self, arg):
        """goto <moves>   Follow a sequence from the root, such as goto e4 c5 Nf3."""
        if not arg:
            raise ValueError("Enter a move sequence after goto.")
        self._select(self.tree.follow(self.tree.root, arg.split()))

    def do_find(self, arg):
        """find [FEN]   List every retained line for a FEN. Defaults to this position."""
        self.matches = self.tree.find_position(arg or self.node.fen)
        if not self.matches:
            self._print("No retained line reaches this position.")
            return
        self._print(f"{len(self.matches):,} move sequence(s) reach this position.")
        for index, node in enumerate(self.matches, 1):
            self._print(f"  {index:>3}  {format_line(node)}  ({node.stats.games:,} games)")

    def do_jump(self, arg):
        """jump <number>   Select a line from the most recent find results."""
        index = positive_int(arg)
        if index > len(self.matches):
            raise ValueError("Enter a line number from the most recent find results.")
        self._select(self.matches[index - 1])

    def do_top(self, arg):
        """top <plies> [k]   Rank up to k lines of that length from here. Default 5."""
        values = arg.split()
        if len(values) not in (1, 2):
            raise ValueError("Enter top <plies> [k].")
        plies = positive_int(values[0])
        limit = positive_int(values[1]) if len(values) == 2 else 5
        self._show_rows(self.tree.top_variations(self.node, plies, limit), lines=True)

    def do_rank(self, arg):
        """rank <plies> <k>   Find the k-th most popular line using the BST."""
        values = arg.split()
        if len(values) != 2:
            raise ValueError("Enter rank <plies> <k>.")
        plies, rank = map(positive_int, values)
        node = self.tree.kth_variation(self.node, plies, rank)
        self._show_rows([node], lines=True)

    def do_range(self, arg):
        """range <low> <high> [white|black]   Filter next moves by win percentage."""
        values = arg.split()
        if len(values) not in (2, 3):
            raise ValueError("Enter range <low> <high> [white|black].")
        color = values[2].lower() if len(values) == 3 else "white"
        if color not in ("white", "black"):
            raise ValueError("Choose white or black.")
        low, high = map(Fraction, values[:2])
        self._show_rows(self.tree.moves_in_win_rate_range(self.node, low, high, color == "white"))

    def do_tree(self, arg):
        """tree [plies] [dfs|bfs]   List branches. Default 2 plies in DFS order."""
        values = arg.split()
        if len(values) > 2:
            raise ValueError("Enter tree [plies] [dfs|bfs].")
        depth = int(values[0]) if values else 2
        order = values[1].lower() if len(values) == 2 else "dfs"
        nodes = list(islice(self.tree.walk(self.node, order=order, depth=depth), 41))
        for node in nodes[:40]:
            indent = "  " * (node.ply - self.node.ply)
            self._print(f"{indent}{format_line(node)}  ({node.stats.games:,} games)")
        if len(nodes) > 40:
            self._print("Showing the first 40 nodes. Follow a branch or reduce the depth.")

    def do_quit(self, arg):
        """quit   Exit the explorer."""
        return True

    def do_EOF(self, arg):
        self._print()
        return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="Explore opening moves from standard-chess PGNs.")
    parser.add_argument("pgn", nargs="*", help="PGN files. Defaults to the bundled Lichess sample.")
    parser.add_argument("--max-plies", type=positive_int, default=DEFAULT_MAX_PLIES,
                        help="maximum depth in half moves (default %(default)s)")
    parser.add_argument("--min-games", type=positive_int, default=DEFAULT_MIN_GAMES,
                        help="minimum games per retained branch (default %(default)s)")
    parser.add_argument("--max-games", type=positive_int, help="maximum PGN records to read")
    parser.add_argument("-c", "--command", action="append",
                        help="run an explorer command and exit. Repeat for multiple commands")
    args = parser.parse_args(argv)
    paths = args.pgn or [SAMPLE_PGN]
    if paths.count("-") > 1 or ("-" in paths and not args.command):
        parser.error("Use - once with --command to read a PGN from standard input.")

    try:
        with ExitStack() as files:
            streams = [
                sys.stdin if path == "-" else files.enter_context(
                    open(path, encoding="utf-8-sig", errors="replace")
                )
                for path in paths
            ]
            tree = OpeningTree.from_pgn(
                *streams, max_plies=args.max_plies, min_games=args.min_games,
                max_games=args.max_games,
            )
    except OSError as error:
        parser.exit(1, f"Could not read PGN. {error}\n")

    report = tree.report
    print(
        f"Loaded {report.loaded:,}/{report.read:,} games  |  "
        f"{sum(map(len, tree.positions.values())):,} tree nodes  |  "
        f"{len(tree.positions):,} distinct positions"
    )
    if report.loaded != report.read:
        print(f"Skipped {report.invalid:,} invalid, {report.unsupported:,} unsupported, "
              f"and {report.empty:,} with no moves.")
    if not report.loaded:
        return 1

    print(f"Depth limit {args.max_plies} plies  |  Minimum {args.min_games} games per branch")
    explorer = Explorer(tree)
    if args.command:
        for command in args.command:
            if explorer.onecmd(command):
                break
            if explorer.command_failed:
                return 2
    else:
        try:
            explorer.cmdloop()
        except KeyboardInterrupt:
            print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
