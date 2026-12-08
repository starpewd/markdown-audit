#!/usr/bin/env python3
"""Tests for posix-style display/resolution context in main.py.

(os.sep is '/' here; every display path goes through a relpath + replace
so no separators leak into JSON or text output.)
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import _display_path, _longest_containing_root, _assign_display_paths


class TestDisplayPath(unittest.TestCase):
    def test_display_path_is_posix_style(self):
        root = os.path.join(os.getcwd(), "scanroot")
        abs_path = os.path.join(root, "sub", "file.md")
        display = _display_path(abs_path, [root])
        self.assertEqual(display, "sub/file.md")
        self.assertNotIn("\\", display)

    def test_display_path_falls_back_to_abs_when_outside_root(self):
        root = os.path.join(os.getcwd(), "scanroot")
        display = _display_path("/elsewhere/file.md", [root])
        self.assertEqual(display, "/elsewhere/file.md")

    def test_deepest_root_wins(self):
        root1 = os.path.join(os.getcwd(), "root1")
        root2 = os.path.join(root1, "root2")
        other = os.path.join(root2, "inner", "file.md")
        display = _display_path(other, [root1, root2])
        self.assertEqual(display, "inner/file.md")


class TestLongestContainingRoot(unittest.TestCase):
    def test_nested_roots_prefer_longest(self):
        root1 = os.path.join(os.getcwd(), "root1")
        root2 = os.path.join(root1, "root2")
        f = os.path.join(root2, "x.md")
        self.assertEqual(_longest_containing_root(f, [root1, root2]), root2)

    def test_argument_order_does_not_matter(self):
        root1 = os.path.join(os.getcwd(), "root1")
        root2 = os.path.join(root1, "root2")
        f = os.path.join(root2, "x.md")
        self.assertEqual(_longest_containing_root(f, [root2, root1]), root2)

    def test_no_containing_root_returns_none(self):
        root = os.path.join(os.getcwd(), "scanroot")
        self.assertIsNone(_longest_containing_root("/elsewhere/file.md", [root]))

    def test_dotdot_filename_not_treated_as_escape(self):
        # A file named ..draft.md inside the scan root must be attributed
        # to the root, never treated as outside
        root = os.path.join(os.getcwd(), "scanroot")
        f = os.path.join(root, "..draft.md")
        self.assertEqual(_longest_containing_root(f, [root]), root)


class TestAssignDisplayPaths(unittest.TestCase):
    def test_collision_fallback_keeps_files_distinct(self):
        with os.scandir(os.getcwd()) as _:
            pass
        root_a = os.path.join(os.getcwd(), "collide_a")
        root_b = os.path.join(os.getcwd(), "collide_b")
        files = [
            (os.path.join(root_a, "same.md"), root_a),
            (os.path.join(root_b, "same.md"), root_b),
        ]
        displays = _assign_display_paths(files, [root_a, root_b])
        self.assertEqual(len(set(displays.values())), 2, displays)
        # Unique displays distinguish files under different roots
        self.assertNotEqual(
            displays[files[0][0]], displays[files[1][0]]
        )

    def test_unique_rel_paths_unchanged(self):
        root = os.path.join(os.getcwd(), "root")
        files = [
            (os.path.join(root, "a.md"), root),
            (os.path.join(root, "b.md"), root),
        ]
        displays = _assign_display_paths(files, [root])
        self.assertEqual(displays[files[0][0]], "a.md")
        self.assertEqual(displays[files[1][0]], "b.md")


if __name__ == "__main__":
    unittest.main()
