import unittest

from bst import BSTree, Node


class BSTExtensionTests(unittest.TestCase):
    def test_insert_remove_and_inorder_with_centipawn_scores(self):
        tree = BSTree()
        for score in (35, -10, 110, 90, 0, -25, 35):
            tree.insert(score)
        self.assertEqual(tree.inorder(), [-25, -10, 0, 35, 90, 110])
        tree.remove(35)
        self.assertEqual(tree.inorder(), [-25, -10, 0, 90, 110])
        self.assertNotIn(35, tree)
        self.assertIn(90, tree)
        self.assertTrue(tree.is_valid_bst())

    def test_balanced_construction_and_inclusive_range(self):
        tree = BSTree.from_sorted(range(500))
        self.assertTrue(tree.is_balanced())
        self.assertEqual(tree.height(), 8)
        self.assertEqual(tree.range_query(150, 153), [150, 151, 152, 153])
        self.assertEqual(tree.range_query(0, 0), [0])
        self.assertEqual(tree.range_query(-10, -1), [])
        with self.assertRaises(ValueError):
            tree.range_query(10, 5)
        with self.assertRaises(ValueError):
            BSTree.from_sorted([2, 2, 3])

    def test_one_based_rank_on_composite_keys(self):
        keys = [(-8, "Nf3"), (-8, "e4"), (-5, "d4")]
        tree = BSTree.from_sorted(keys)
        self.assertEqual(tree.kth_smallest(2), (-8, "e4"))
        tree.remove(keys[0])
        self.assertEqual(tree.kth_smallest(2), keys[2])
        for rank in (0, 3):
            with self.assertRaises(IndexError):
                tree.kth_smallest(rank)

    def test_deep_chain_search_and_deletion(self):
        root = None
        for key in reversed(range(5_000)):
            root = Node(key, right=root)
        tree = BSTree(root)
        self.assertIn(4_999, tree)
        self.assertNotIn(5_001, tree)
        self.assertEqual(tree.range_query(4_997, 5_000), [4_997, 4_998, 4_999])
        tree.remove(4_999)
        tree.insert(5_000)
        self.assertEqual(tree.kth_smallest(5_000), 5_000)
        self.assertEqual(tree.height(), 4_999)


if __name__ == "__main__":
    unittest.main()
