from collections import deque
from itertools import islice

from tree_print import pretty_tree


class Node:
    def __init__(self, key, left=None, right=None):
        self.key = key
        self.left = left
        self.right = right


class BSTree:
    # Constructor
    def __init__(self, root=None):
        self.root = root

    # Clear the tree
    def clear(self):
        self.root = None

    # Insert a Node with a given key into the tree
    def insert(self, key):
        self.root = self._insert(self.root, key)

    # Helper function for insert
    def _insert(self, root, key):
        if root is None:
            return Node(key)

        current = root
        while key != current.key:
            if key < current.key:
                if current.left is None:
                    current.left = Node(key)
                    break
                current = current.left
            else:
                if current.right is None:
                    current.right = Node(key)
                    break
                current = current.right
        return root

    # Magic method: check if the tree contains a key
    def __contains__(self, key):
        return self._search(self.root, key)

    # Helper function for contains
    def _search(self, root, key):
        while root is not None:
            if key == root.key:
                return True
            if key < root.key:
                root = root.left
            else:
                root = root.right
        return False

    # Inorder traversal
    def inorder(self):
        return list(self._inorder_generator(self.root))

    # Magic method: generator for inorder traversal
    def __iter__(self):
        yield from self._inorder_generator(self.root)

    def _inorder_generator(self, root):
        ancestors = []
        while ancestors or root is not None:
            while root is not None:
                ancestors.append(root)
                root = root.left
            root = ancestors.pop()
            yield root.key
            root = root.right

    # Magic method: get the length of the tree
    def __len__(self):
        return sum(1 for _ in self)

    def height(self):
        """Return height in edges, or -1 for an empty tree."""
        if self.root is None:
            return -1

        frontier = deque([self.root])
        height = -1
        while frontier:
            height += 1
            for _ in range(len(frontier)):
                node = frontier.popleft()
                if node.left is not None:
                    frontier.append(node.left)
                if node.right is not None:
                    frontier.append(node.right)
        return height

    # Remove a Node with a given key
    def remove(self, key):
        self.root = self._remove(self.root, key)

    # Helper function for remove
    def _remove(self, root, key):
        parent = None
        current = root
        while current is not None and key != current.key:
            parent = current
            current = current.left if key < current.key else current.right
        if current is None:
            return root

        if current.left is not None and current.right is not None:
            successor_parent = current
            successor = current.right
            while successor.left is not None:
                successor_parent = successor
                successor = successor.left
            current.key = successor.key
            parent, current = successor_parent, successor

        replacement = current.left if current.left is not None else current.right
        if parent is None:
            return replacement
        if parent.left is current:
            parent.left = replacement
        else:
            parent.right = replacement
        return root

    # Helper function to find minimum value
    def _min_value_node(self, root):
        current = root

        while current.left is not None:
            current = current.left

        return current.key

    # Write BFS traversal to a list
    def write_bfs(self):
        if self.root is None:
            return []

        frontier = deque([self.root])
        bfs = []

        while frontier:
            node = frontier.popleft()

            if node is None:
                bfs.append(None)

            else:
                bfs.append(node.key)
                frontier.append(node.left)
                frontier.append(node.right)

        while bfs and bfs[-1] is None:
            bfs.pop()

        return bfs

    # Magic method: string representation
    def __str__(self):
        return pretty_tree(self)

    # ---- Homework Methods ----

    # Preorder traversal
    def preorder(self):
        return self._preorder(self.root)

    # Helper function for preorder
    def _preorder(self, root):
        if root is None:
            return []

        return (
            [root.key]
            + self._preorder(root.left)
            + self._preorder(root.right)
        )

    # Postorder traversal
    def postorder(self):
        return self._postorder(self.root)

    # Helper function for postorder
    def _postorder(self, root):
        if root is None:
            return []

        return (
            self._postorder(root.left)
            + self._postorder(root.right)
            + [root.key]
        )

    # Check if the tree is balanced
    def is_balanced(self):
        return self._is_balanced(self.root)[0]

    # Helper function for is_balanced
    def _is_balanced(self, root):
        if root is None:
            return True, -1

        left_balanced, left_height = self._is_balanced(root.left)
        right_balanced, right_height = self._is_balanced(root.right)

        balanced = (
            left_balanced
            and right_balanced
            and abs(left_height - right_height) <= 1
        )

        height = 1 + max(left_height, right_height)

        return balanced, height

    # Invert the tree
    def invert(self):
        self.root = self._invert(self.root)

    # Helper function for invert
    def _invert(self, root):
        if root is None:
            return None

        root.left, root.right = (
            self._invert(root.right),
            self._invert(root.left)
        )

        return root

    # Get all paths from root to leaves
    def paths(self):
        return self._paths(self.root)

    # Helper function for paths
    def _paths(self, root, path=[]):
        if root is None:
            return []

        path = path + [root.key]

        if root.left is None and root.right is None:
            return [path]

        return (
            self._paths(root.left, path)
            + self._paths(root.right, path)
        )

    # Read a list in BFS order and construct the tree
    def read_bfs(self, lst):
        self.root = None

        if not lst or lst[0] is None:
            return

        self.root = Node(lst[0])
        frontier = deque([self.root])
        i = 1

        while frontier and i < len(lst):
            parent = frontier.popleft()

            if i < len(lst) and lst[i] is not None:
                parent.left = Node(lst[i])
                frontier.append(parent.left)

            i += 1

            if i < len(lst) and lst[i] is not None:
                parent.right = Node(lst[i])
                frontier.append(parent.right)

            i += 1

    # Check if the tree is a valid BST
    def is_valid_bst(self):
        return list(self) == sorted(set(self))

    @classmethod
    def from_sorted(cls, keys):
        """Build a balanced BST from strictly increasing keys in O(n)."""
        keys = list(keys)
        if any(not first < second for first, second in zip(keys, keys[1:])):
            raise ValueError("Keys must be unique and sorted in increasing order.")

        def build(start, stop):
            if start == stop:
                return None
            middle = (start + stop) // 2
            return Node(keys[middle], build(start, middle), build(middle + 1, stop))

        return cls(build(0, len(keys)))

    def range_query(self, lower, upper):
        """Return sorted keys in the inclusive interval without scanning outside it."""
        if upper < lower:
            raise ValueError("The lower bound must not exceed the upper bound.")

        ancestors = []
        matches = []
        current = self.root
        while ancestors or current is not None:
            while current is not None:
                if current.key < lower:
                    current = current.right
                else:
                    ancestors.append(current)
                    current = current.left
            if not ancestors:
                break

            current = ancestors.pop()
            if upper < current.key:
                break
            matches.append(current.key)
            current = current.right
        return matches

    def kth_smallest(self, rank):
        """Return the 1-based key in sorted order in O(height + rank)."""
        if rank < 1:
            raise IndexError("Rank must be at least 1.")
        try:
            return next(islice(iter(self), rank - 1, None))
        except StopIteration:
            raise IndexError("Rank exceeds the number of keys.") from None
