import io
import unittest

import chess

from opening_tree import OpeningTree


def pgn_game(moves, result="*", tags=""):
    return f'[Event "Test game"]\n[Result "{result}"]\n{tags}\n{moves} {result}\n\n'


def read_tree(*games, **options):
    return OpeningTree.from_pgn(io.StringIO("".join(games)), **{"min_games": 1, **options})


class OpeningTreeTests(unittest.TestCase):
    def setUp(self):
        self.tree = read_tree(
            *(pgn_game("1. e4 e5 2. Nf3 Nc6", result)
              for result in ("1-0", "1-0", "1-0", "0-1", "1/2-1/2", "*")),
            *(pgn_game("1. d4 d5 2. c4 e6", result)
              for result in ("1-0", "1-0", "0-1", "1/2-1/2")),
            pgn_game("1. Nf3 d5 2. d4 e6", "1-0"),
            pgn_game("1. Nf3 d5 2. d4 e6", "0-1"),
            pgn_game("1. c4 e5"),
            pgn_game("1. g3 d5", "0-1"),
        )

    def test_parent_child_ply_and_outcomes(self):
        root = self.tree.root
        self.assertEqual(root.stats.games, 14)
        self.assertIsNone(root.parent)
        e4 = root.children["e2e4"]
        e5 = self.tree.follow(root, ["e2e4", "e7e5"])
        self.assertIs(e4.parent, root)
        self.assertIs(e5.parent, e4)
        self.assertEqual(e5.ply, 2)
        self.assertEqual(e5.line, ("e4", "e5"))
        self.assertEqual(e5.stats.games, 6)
        self.assertEqual(e5.stats.completed, 5)
        self.assertEqual((e5.stats.white_wins, e5.stats.draws, e5.stats.black_wins), (3, 1, 1))
        self.assertEqual(e5.stats.unknown, 1)
        self.assertEqual(e5.stats.win_percentage(chess.WHITE), 60)
        with self.assertRaises(ValueError):
            self.tree.follow(root, ["h4"])

    def test_dfs_and_bfs_visit_branches_in_expected_order(self):
        tree = read_tree(pgn_game("1. e4 e5"), pgn_game("1. d4 d5"))
        dfs = [node.line for node in tree.walk(order="dfs")]
        bfs = [node.line for node in tree.walk(order="bfs")]
        self.assertEqual(dfs, [(), ("e4",), ("e4", "e5"), ("d4",), ("d4", "d5")])
        self.assertEqual(bfs, [(), ("e4",), ("d4",), ("e4", "e5"), ("d4", "d5")])
        self.assertEqual(list(tree.walk(depth=0)), [tree.root])

    def test_top_moves_and_rank_use_deterministic_ties(self):
        root = self.tree.root
        self.assertEqual([node.san for node in self.tree.top_moves(root, 3)], ["e4", "d4", "Nf3"])
        best = self.tree.top_variations(root, 2, 10)
        self.assertEqual([node.line for node in best], [
            ("e4", "e5"), ("d4", "d5"), ("Nf3", "d5"), ("c4", "e5"), ("g3", "d5"),
        ])
        for rank, node in enumerate(best, 1):
            self.assertIs(self.tree.kth_variation(root, 2, rank), node)
        with self.assertRaises(IndexError):
            self.tree.kth_variation(root, 2, 6)
        self.assertEqual(self.tree.top_variations(root, 5, 2), [])

    def test_range_includes_boundaries_and_equal_rates(self):
        root = self.tree.root
        moves = self.tree.moves_in_win_rate_range(root, 50, 60)
        self.assertEqual([node.san for node in moves], ["d4", "Nf3", "e4"])
        moves = self.tree.moves_in_win_rate_range(root, 50, 50, chess.BLACK)
        self.assertEqual([node.san for node in moves], ["Nf3"])
        moves = self.tree.moves_in_win_rate_range(root, 0, 0)
        self.assertEqual([node.san for node in moves], ["g3"])
        with self.assertRaises(ValueError):
            self.tree.moves_in_win_rate_range(root, 60, 50)

    def test_transposition_uses_fen_without_clocks(self):
        tree = read_tree(
            pgn_game("1. Nf3 d5 2. d4 Nf6 3. c4"),
            pgn_game("1. d4 Nf6 2. Nf3 d5 3. c4"),
        )
        order_a = tree.follow(tree.root, ["Nf3", "d5", "d4", "Nf6"])
        order_b = tree.follow(tree.root, ["d4", "Nf6", "Nf3", "d5"])
        position = order_a.fen.rsplit(" ", 2)[0]
        self.assertNotEqual(order_a.fen, order_b.fen)
        self.assertEqual(tree.find_position(position), (order_a, order_b))
        self.assertEqual(tree.find_position(f"{position} 89 32"), (order_a, order_b))
        self.assertEqual(tree.find_position(order_b.fen.replace(" - ", " d6 ")), (order_a, order_b))
        self.assertEqual(tree.find_position(position.replace(" KQkq ", " - ")), ())
        self.assertEqual(tree.find_position(position.replace(" w ", " b ")), ())
        with self.assertRaises(ValueError):
            tree.find_position("not a FEN")

    def test_en_passant_is_kept_if_it_is_legal(self):
        tree = read_tree(pgn_game("1. e4 Nf6 2. e5 d5"))
        child = tree.follow(tree.root, ["e4", "Nf6", "e5", "d5"])
        self.assertEqual(child.fen.split()[3], "d6")
        self.assertEqual(tree.find_position(child.fen), (child,))
        self.assertEqual(tree.find_position(child.fen.replace(" d6 ", " - ")), ())

    def test_pruning_removes_fens_but_keeps_ancestor_counts(self):
        common = pgn_game("1. e4 e5 2. Nf3 Nc6", "1-0")
        uncommon = pgn_game("1. e4 c5", "0-1")
        tree = read_tree(common, common, uncommon, max_plies=2, min_games=2)
        start = tree.root
        first = tree.follow(start, ["e4"])
        second = tree.follow(start, ["e4", "e5"])
        self.assertEqual(first.stats.games, 3)
        self.assertEqual(second.stats.games, 2)
        self.assertEqual(second.children, {})
        board = chess.Board()
        board.push_san("e4")
        board.push_san("c5")
        self.assertEqual(tree.find_position(board.fen()), ())
        self.assertEqual(sum(map(len, tree.positions.values())), 3)

    def test_pgn_parser_ignores_annotations_and_skips_invalid_games(self):
        tree = read_tree(
            pgn_game("1. e5"),
            pgn_game("1. d4 {annotation} d5 (1... Nf6) 2. c4 $1"),
            pgn_game("1. g3 d5", tags='[Variant "Atomic"]\n'),
            pgn_game("", "1/2-1/2"),
            pgn_game("1. Nf3 --"),
            '[Result "1-0"]\n\n1. Nc3 e5 0-1\n\n',
        )
        self.assertEqual(tree.report.read, 6)
        self.assertEqual(tree.report.loaded, 1)
        self.assertEqual(tree.report.invalid, 3)
        self.assertEqual(tree.report.unsupported, 1)
        self.assertEqual(tree.report.empty, 1)
        self.assertEqual(list(tree.root.children), ["d2d4"])
        self.assertEqual(list(tree.root.children["d2d4"].children), ["d7d5"])

    def test_max_games_is_global_across_input_streams(self):
        first = io.StringIO(pgn_game("1. e5") + pgn_game("1. e4 e5"))
        second = io.StringIO(pgn_game("1. d4 d5") + pgn_game("1. c4 e5"))
        tree = OpeningTree.from_pgn(first, second, min_games=1, max_games=3)
        self.assertEqual(tree.report.read, 3)
        self.assertEqual(tree.report.loaded, 2)
        self.assertEqual(set(tree.root.children), {"e2e4", "d2d4"})


if __name__ == "__main__":
    unittest.main()
