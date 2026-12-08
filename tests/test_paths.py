#!/usr/bin/env python3
"""Tests for paths module (containment + heading resolution helpers)."""

import os
import sys
import unittest
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from paths import (
    is_within_root,
    is_root_relative,
    join_paths,
    ResolvedHeading,
)


class TestIsWithinRoot(unittest.TestCase):
    def test_same_root_file(self):
        root = os.path.join(os.getcwd(), "scanroot")
        self.assertTrue(is_within_root(root, root))

    def test_nested_file_within_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = os.path.join(tmp, "sub")
            os.makedirs(sub)
            f = os.path.join(sub, "file.md")
            open(f, "w").close()
            self.assertTrue(is_within_root(f, tmp))

    def test_string_prefix_is_not_containment(self):
        # /root vs /root-evil: same string prefix, different directories
        with tempfile.TemporaryDirectory() as tmp:
            evil = tmp + "-evil"
            os.makedirs(evil, exist_ok=True)
            f = os.path.join(evil, "file.md")
            open(f, "w").close()
            try:
                self.assertFalse(is_within_root(f, tmp))
            finally:
                os.unlink(f)
                os.rmdir(evil)

    def test_outside_file_not_contained(self):
        with tempfile.TemporaryDirectory() as tmp:
            outside = tempfile.mkdtemp()
            self.addCleanup(shutil.rmtree, outside, True)
            f = os.path.join(outside, "file.md")
            open(f, "w").close()
            self.assertFalse(is_within_root(f, tmp))

    def test_root_slash(self):
        # Root '/' must contain any absolute path
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(is_within_root(tmp, "/"))

    def test_symlink_escape_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            outside = tempfile.mkdtemp()
            self.addCleanup(shutil.rmtree, outside, True)
            outside_file = os.path.join(outside, "secret.md")
            open(outside_file, "w").close()
            link = os.path.join(tmp, "link.md")
            os.symlink(outside_file, link)
            self.assertFalse(is_within_root(link, tmp))

    def test_symlink_inside_root_contained(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = os.path.join(tmp, "real.md")
            open(real, "w").close()
            link = os.path.join(tmp, "link.md")
            os.symlink(real, link)
            self.assertTrue(is_within_root(link, tmp))


class TestIsRootRelative(unittest.TestCase):
    def test_root_relative(self):
        self.assertTrue(is_root_relative("/docs/file.md"))
        self.assertFalse(is_root_relative("./file.md"))
        self.assertFalse(is_root_relative(""))
        self.assertFalse(is_root_relative("file.md"))

    def test_dotdot_filename_is_not_escape(self):
        # '..draft.md' is a legitimate filename, not an escape
        self.assertFalse(is_root_relative("..draft.md"))


class TestJoinPaths(unittest.TestCase):
    def test_join_paths(self):
        result = join_paths("/a", "b", "c")
        self.assertTrue(result.endswith(os.path.join("a", "b", "c")))


class TestResolvedHeading(unittest.TestCase):
    def test_status_ok(self):
        h = ResolvedHeading(anchor="x", heading_path="a.md", line_number=1, exists=True)
        self.assertEqual(h.status, "ok")

    def test_status_missing(self):
        h = ResolvedHeading(anchor="x", heading_path="a.md", line_number=1, exists=False)
        self.assertEqual(h.status, "missing")

    def test_status_outside_root(self):
        h = ResolvedHeading(anchor="x", heading_path="a.md", line_number=1, exists=False,
                            is_outside_root=True)
        self.assertEqual(h.status, "outside-root")

    def test_outside_root_wins_over_exists(self):
        h = ResolvedHeading(anchor="x", heading_path="a.md", line_number=1, exists=True,
                            is_outside_root=True)
        self.assertEqual(h.status, "outside-root")


if __name__ == "__main__":
    unittest.main()
