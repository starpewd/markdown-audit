#!/usr/bin/env python3
"""Integration tests - end-to-end scan + parse pipeline."""

import os
import sys
import unittest
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pathlib import Path
import scanner
import parser
import resolver
import paths


class TestIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_full_pipeline(self):
        Path(os.path.join(self.tmp, "index.md")).write_text(
            "# Intro\n\n[Link](./other.md#section)\n"
        )
        Path(os.path.join(self.tmp, "other.md")).write_text("# Section\n")

        index = scanner.discover_markdown_files(self.tmp, ['.md'])
        self.assertEqual(index.total_files_discovered, 2)

        index_file = os.path.join(self.tmp, "index.md")
        content = Path(index_file).read_text()
        headings = parser.parse_headings(content)
        self.assertEqual(len(headings), 1)
        self.assertEqual(headings[0].commonmark_id, "intro")

        links = parser.parse_links(content)
        self.assertEqual(len(links), 1)
        result = resolver.resolve_link("./other.md#section", Path(self.tmp, "index.md"), self.tmp)
        self.assertEqual(result.resolved_rel, "other.md")
        self.assertFalse(result.is_outside_root)

    def test_scan_parse_resolve_images(self):
        Path(os.path.join(self.tmp, "page.md")).write_text(
            "# Page\n\n![img](./pic.png)\n\n[text](./other.md)\n"
        )
        Path(os.path.join(self.tmp, "other.md")).write_text("# Other\n")
        index = scanner.discover_markdown_files(self.tmp, ['.md'])
        self.assertEqual(index.total_files_discovered, 2)
        content = Path(os.path.join(self.tmp, "page.md")).read_text()
        links = parser.parse_links(content)
        images = [l for l in links if l.image]
        non_images = [l for l in links if not l.image]
        self.assertEqual(len(images), 1)
        self.assertEqual(len(non_images), 1)
        self.assertEqual(images[0].path, "./pic.png")
        self.assertEqual(non_images[0].path, "./other.md")

    def test_deduped_anchors_stable_across_pipeline(self):
        Path(os.path.join(self.tmp, "dup.md")).write_text(
            "# Section\n\n# Section\n\n# Section-2\n"
        )
        index = scanner.discover_markdown_files(self.tmp, ['.md'])
        self.assertEqual(index.total_files_discovered, 1)
        content = Path(os.path.join(self.tmp, "dup.md")).read_text()
        headings = parser.parse_headings(content)
        ids = [h.commonmark_id for h in headings]
        self.assertEqual(len(ids), 3)
        self.assertEqual(len(set(ids)), 3)
        self.assertIn("section-2", ids)

    def test_reference_style_pipeline(self):
        Path(os.path.join(self.tmp, "ref.md")).write_text(
            "# Ref\n\n[doc][mydoc]\n\n[mydoc]: ./target.md\n"
        )
        Path(os.path.join(self.tmp, "target.md")).write_text("# Target\n")
        index = scanner.discover_markdown_files(self.tmp, ['.md'])
        self.assertEqual(index.total_files_discovered, 2)
        content = Path(os.path.join(self.tmp, "ref.md")).read_text()
        links = parser.parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./target.md")
        result = resolver.resolve_link("./target.md", Path(self.tmp, "ref.md"), self.tmp)
        self.assertEqual(result.resolved_rel, "target.md")

    def test_multidot_escape_detected(self):
        subdir = os.path.join(self.tmp, "sub")
        os.makedirs(subdir)
        Path(os.path.join(subdir, "deep.md")).write_text("# Deep\n\n[up](../../escape.md)\n")
        index = scanner.discover_markdown_files(self.tmp, ['.md'])
        self.assertEqual(index.total_files_discovered, 1)
        content = Path(os.path.join(subdir, "deep.md")).read_text()
        links = parser.parse_links(content)
        self.assertEqual(len(links), 1)
        result = resolver.resolve_link("../../escape.md", Path(os.path.join(subdir, "deep.md")), self.tmp)
        self.assertTrue(result.is_outside_root)

    def test_symlink_inside_root_not_skipped(self):
        real = os.path.join(self.tmp, "real.md")
        Path(real).write_text("# Real\n")
        link = os.path.join(self.tmp, "link.md")
        os.symlink("real.md", link)
        index = scanner.discover_markdown_files(self.tmp, ['.md'])
        files = sorted(index.markdown_files)
        self.assertIn("real.md", files)
        self.assertIn("link.md", files)

    def test_symlink_outside_root_skipped(self):
        outside = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, outside, True)
        outside_file = os.path.join(outside, "secret.md")
        Path(outside_file).write_text("# secret\n")
        link = os.path.join(self.tmp, "link.md")
        os.symlink(outside_file, link)
        index = scanner.discover_markdown_files(self.tmp, ['.md'])
        self.assertNotIn("link.md", index.markdown_files)

    def test_root_relative_resolution(self):
        subdir = os.path.join(self.tmp, "sub")
        os.makedirs(subdir)
        Path(os.path.join(subdir, "source.md")).write_text("# S\n\n[t](/target.md)\n")
        Path(os.path.join(self.tmp, "target.md")).write_text("# T\n")
        index = scanner.discover_markdown_files(self.tmp, ['.md'])
        self.assertEqual(index.total_files_discovered, 2)
        # Root-relative target resolves against the scan root
        result = resolver.resolve_link("/target.md", Path(os.path.join(subdir, "source.md")), self.tmp)
        self.assertEqual(result.resolved_rel, "target.md")


if __name__ == "__main__":
    unittest.main()
