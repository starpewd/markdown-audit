#!/usr/bin/env python3
"""Tests for scanner module."""

import os
import sys
import unittest
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pathlib import Path
from scanner import discover_markdown_files, get_absolute_path


class TestScannerRecursive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_find_recursive(self):
        subdir = os.path.join(self.tmp, "sub", "directory")
        os.makedirs(subdir)
        Path(os.path.join(self.tmp, "index.md")).write_text("# Root")
        Path(os.path.join(subdir, "nested.md")).write_text("# Nested")
        result = discover_markdown_files(self.tmp)
        self.assertEqual(len(result.markdown_files), 2)

    def test_empty_dir(self):
        result = discover_markdown_files(self.tmp)
        self.assertEqual(len(result.markdown_files), 0)

    def test_case_insensitive_extensions(self):
        Path(os.path.join(self.tmp, "readme.md")).write_text("# Test")
        Path(os.path.join(self.tmp, "guide.markdown")).write_text("# Test")
        Path(os.path.join(self.tmp, "notes.MARKDOWN")).write_text("# Test")
        Path(os.path.join(self.tmp, "note.txt")).write_text("# Test")
        result = discover_markdown_files(self.tmp, ['.md', '.markdown'])
        files = result.markdown_files
        self.assertIn("readme.md", files)
        self.assertIn("guide.markdown", files)
        self.assertIn("notes.MARKDOWN", files)
        self.assertNotIn("note.txt", files)

    def test_unicode_names(self):
        Path(os.path.join(self.tmp, "日本語.md")).write_text("# ファイル")
        result = discover_markdown_files(self.tmp)
        self.assertGreaterEqual(len(result.markdown_files), 1)

    def test_symlink_escape_skipped(self):
        # Symlink pointing outside the scan root must be skipped
        with tempfile.TemporaryDirectory() as outside:
            outside_file = os.path.join(outside, "secret.md")
            Path(outside_file).write_text("# secret")
            link = os.path.join(self.tmp, "link.md")
            os.symlink(outside_file, link)
            result = discover_markdown_files(self.tmp, ['.md'])
            self.assertEqual(len(result.markdown_files), 0)


class TestGetAbsolutePath(unittest.TestCase):
    def test_simple(self):
        with tempfile.TemporaryDirectory() as tmp:
            abs_path = get_absolute_path(tmp, "sub/file.md")
            self.assertTrue(abs_path.endswith(os.path.join("sub", "file.md")))

    def test_leading_sep_treated_relative_to_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            abs_path = get_absolute_path(tmp, "/docs/file.md")
            self.assertTrue(abs_path.startswith(tmp))
            self.assertTrue(abs_path.endswith(os.path.join("docs", "file.md")))


class TestStatErrorCategories(unittest.TestCase):
    """Deterministic stat-failure tests (no chmod dependence)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _make_symlink(self):
        target = os.path.join(self.tmp, "target.md")
        with open(target, "w") as f:
            f.write("# T\n")
        link = os.path.join(self.tmp, "link.md")
        os.symlink(target, link)
        return target, link

    def _permission_error_stat(self, original_stat, victim):
        def fake(path, *args, **kwargs):
            if os.path.abspath(path) == os.path.abspath(victim):
                raise PermissionError(13, "Permission denied")
            return original_stat(path, *args, **kwargs)
        return fake

    def test_permission_error_during_discovery_is_recorded(self):
        from unittest import mock
        _, link = self._make_symlink()
        with mock.patch('os.stat', side_effect=self._permission_error_stat(os.stat, link)):
            result = discover_markdown_files(self.tmp, ['.md'])
        # The real target.md is still discovered; the link itself is not.
        self.assertNotIn("link.md", result.markdown_files)
        self.assertTrue(any("cannot stat symlink target" in e for e in result.errors),
                        result.errors)

    def test_broken_symlink_still_silently_skipped(self):
        link = os.path.join(self.tmp, "broken.md")
        os.symlink(os.path.join(self.tmp, "nonexistent.md"), link)
        result = discover_markdown_files(self.tmp, ['.md'])
        self.assertEqual(result.errors, [])
        self.assertEqual(len(result.markdown_files), 0)

    def test_validate_reports_honest_category(self):
        from unittest import mock
        from scanner import validate_markdown_file
        _, link = self._make_symlink()
        with mock.patch('os.stat', side_effect=self._permission_error_stat(os.stat, link)):
            path, error = validate_markdown_file(link, self.tmp)
        self.assertIsNone(path)
        self.assertIsNotNone(error)
        self.assertIn("cannot stat symlink target", error)
        self.assertNotIn("broken symlink", error)

    def test_cli_prints_error_to_stderr_and_exits_2(self):
        import contextlib
        import io
        import sys
        from unittest import mock
        import main as main_mod
        _, link = self._make_symlink()
        # Also a broken symlink to confirm it stays silent in discovery.
        os.symlink(os.path.join(self.tmp, "nonexistent.md"),
                   os.path.join(self.tmp, "broken.md"))
        argv = ['main.py', self.tmp]
        with mock.patch('sys.argv', argv), \
             mock.patch('os.stat', side_effect=self._permission_error_stat(os.stat, link)):
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main_mod.main()
        self.assertEqual(code, 2)
        self.assertIn("cannot stat symlink target", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
