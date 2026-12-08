#!/usr/bin/env python3
"""Tests for the authoritative resolver module."""

import os
import sys
import unittest
import tempfile
import shutil
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from resolver import (
    resolve_link,
    is_external_url,
    url_unescape,
    normalize_link_path,
)


class TestIsExternal(unittest.TestCase):
    def test_https_http(self):
        self.assertTrue(is_external_url("https://www.google.com"))
        self.assertTrue(is_external_url("http://example.com/path"))

    def test_mailto_tel(self):
        self.assertTrue(is_external_url("mailto:test@example.com"))

    def test_internal(self):
        self.assertFalse(is_external_url("./file.md"))
        self.assertFalse(is_external_url("../other/file.md"))
        self.assertFalse(is_external_url("/absolute/path.md"))

    def test_anchor_only_internal(self):
        self.assertFalse(is_external_url("#section-anchor"))
        self.assertFalse(is_external_url("#top"))

    def test_empty_internal(self):
        self.assertFalse(is_external_url(""))


class TestDecodeUrlPath(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(url_unescape("hello%20world"), "hello world")

    def test_special_chars(self):
        self.assertEqual(
            url_unescape("file%20name.txt%3Fid%3D1%26flag%3Dtrue"),
            "file name.txt?id=1&flag=true"
        )


class TestNormalizeLinkPath(unittest.TestCase):
    def test_fragment_query(self):
        path, fragment, query = normalize_link_path("file.md?query=1#fragment")
        self.assertEqual(path, "file.md")
        self.assertEqual(fragment, "fragment")
        self.assertEqual(query, "query=1")

    def test_percent_encoded_query_decoded(self):
        # The query component is percent-decoded like the path and fragment.
        path, fragment, query = normalize_link_path(
            "file.md?a%20b=1%26c%3D2#frag%20ment"
        )
        self.assertEqual(path, "file.md")
        self.assertEqual(fragment, "frag ment")
        self.assertEqual(query, "a b=1&c=2")


class TestResolveLink(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_relative(self):
        sub = os.path.join(self.tmp, "sub")
        os.makedirs(sub)
        src = os.path.join(sub, "index.md")
        Path(src).write_text("# hi")
        r = resolve_link("./other.md", src, self.tmp)
        self.assertEqual(r.kind, "file")
        self.assertEqual(r.resolved_rel, "sub/other.md")
        self.assertFalse(r.is_outside_root)

    def test_root_relative(self):
        src = os.path.join(self.tmp, "sub", "index.md")
        os.makedirs(os.path.dirname(src))
        Path(src).write_text("# hi")
        r = resolve_link("/docs/page.md", src, self.tmp)
        self.assertEqual(r.resolved_rel, "docs/page.md")
        self.assertFalse(r.is_outside_root)

    def test_anchor_only(self):
        r = resolve_link("#section", "/tmp/root/sub/index.md", "/tmp/root")
        self.assertEqual(r.kind, "anchor")
        self.assertEqual(r.resolved_rel, "")

    def test_external(self):
        r = resolve_link("https://example.com/x", "/tmp/root/sub/index.md", "/tmp/root")
        self.assertEqual(r.kind, "external")
        self.assertEqual(r.resolved_rel, "")

    def test_empty_is_anchor(self):
        r = resolve_link("", "/tmp/root/sub/index.md", "/tmp/root")
        self.assertEqual(r.kind, "anchor")

    def test_parent_escape(self):
        src = os.path.join(self.tmp, "index.md")
        Path(src).write_text("# hi")
        r = resolve_link("../escape.md", src, self.tmp)
        self.assertTrue(r.is_outside_root)
        self.assertEqual(r.resolved_rel, "../escape.md")

    def test_dotdot_filename_is_not_escape(self):
        # "..draft.md" is a legitimate filename, not an escape
        src = os.path.join(self.tmp, "index.md")
        Path(src).write_text("# hi")
        r = resolve_link("..draft.md", src, self.tmp)
        self.assertFalse(r.is_outside_root)
        self.assertEqual(r.resolved_rel, "..draft.md")

    def test_docs_dotdot_normalized_not_escape(self):
        sub = os.path.join(self.tmp, "docs")
        os.makedirs(sub)
        src = os.path.join(sub, "page.md")
        Path(src).write_text("# hi")
        r = resolve_link("/docs/../index.md", src, self.tmp)
        self.assertFalse(r.is_outside_root)
        self.assertEqual(r.resolved_rel, "index.md")

    def test_fragment_and_query_extracted(self):
        src = os.path.join(self.tmp, "index.md")
        Path(src).write_text("# hi")
        r = resolve_link("target.md?query=1#fragment", src, self.tmp)
        self.assertEqual(r.kind, "file")
        self.assertEqual(r.resolved_rel, "target.md")
        self.assertEqual(r.fragment, "fragment")
        self.assertEqual(r.query, "query=1")

    def test_percent_encoded_components(self):
        src = os.path.join(self.tmp, "index.md")
        Path(src).write_text("# hi")
        r = resolve_link("docs/my%20page.md#sec%20tion", src, self.tmp)
        self.assertEqual(r.resolved_rel, "docs/my page.md")
        self.assertEqual(r.fragment, "sec tion")

    def test_symlink_escape_detected(self):
        with tempfile.TemporaryDirectory() as outside:
            outside_file = os.path.join(outside, "secret.md")
            Path(outside_file).write_text("# secret")
            link = os.path.join(self.tmp, "link.md")
            os.symlink(outside_file, link)
            r = resolve_link("./link.md", os.path.join(self.tmp, "index.md"), self.tmp)
            self.assertTrue(r.is_outside_root)

    def test_symlink_inside_root_ok(self):
        real = os.path.join(self.tmp, "real.md")
        Path(real).write_text("# real")
        link = os.path.join(self.tmp, "link.md")
        os.symlink(real, link)
        src = os.path.join(self.tmp, "index.md")
        Path(src).write_text("# hi")
        r = resolve_link("./link.md", src, self.tmp)
        self.assertFalse(r.is_outside_root)


class TestProtocolRelative(unittest.TestCase):
    def test_protocol_relative_is_external(self):
        self.assertTrue(is_external_url("//example.com/docs"))
        self.assertTrue(is_external_url("//cdn.example.org/a"))

    def test_ordinary_root_relative_is_internal(self):
        self.assertFalse(is_external_url("/docs/page.md"))
        self.assertFalse(is_external_url("/docs"))


class TestExtensionlessMarkdownFallback(unittest.TestCase):
    """Obsidian-style resolution: an extensionless link target may name an
    existing .md/.markdown file. Exact targets always win; targets that
    already carry an extension are never suffixed."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src = os.path.join(self.tmp, "index.md")
        Path(self.src).write_text("# S")

    def _r(self, url):
        return resolve_link(url, self.src, self.tmp)

    def test_extensionless_resolves_to_md(self):
        Path(os.path.join(self.tmp, "note.md")).write_text("# N")
        r = self._r("note")
        self.assertEqual(r.kind, "file")
        self.assertEqual(r.resolved_rel, "note.md")
        self.assertTrue(os.path.isfile(r.abs_path))
        self.assertFalse(r.is_outside_root)

    def test_extensionless_resolves_to_markdown(self):
        Path(os.path.join(self.tmp, "page.markdown")).write_text("# P")
        r = self._r("page")
        self.assertEqual(r.resolved_rel, "page.markdown")
        self.assertTrue(os.path.isfile(r.abs_path))

    def test_md_takes_precedence_over_markdown(self):
        Path(os.path.join(self.tmp, "note.md")).write_text("# N")
        Path(os.path.join(self.tmp, "note.markdown")).write_text("# N2")
        r = self._r("note")
        self.assertEqual(r.resolved_rel, "note.md")

    def test_exact_target_wins_over_md_candidate(self):
        Path(os.path.join(self.tmp, "note")).write_text("exact")
        Path(os.path.join(self.tmp, "note.md")).write_text("# N")
        r = self._r("note")
        self.assertEqual(r.resolved_rel, "note")
        self.assertEqual(r.abs_path, os.path.join(self.tmp, "note"))

    def test_explicit_md_target_still_works(self):
        Path(os.path.join(self.tmp, "note.md")).write_text("# N")
        r = self._r("./note.md")
        self.assertEqual(r.resolved_rel, "note.md")
        self.assertTrue(os.path.isfile(r.abs_path))

    def test_png_target_does_not_trigger_markdown_fallback(self):
        # image.png does not exist, but image.png.md does: the .png target
        # must NOT be suffixed; it stays a broken link.
        Path(os.path.join(self.tmp, "image.png.md")).write_text("not an image")
        r = self._r("image.png")
        self.assertEqual(r.resolved_rel, "image.png")
        self.assertFalse(os.path.exists(r.abs_path))

    def test_missing_extensionless_target_stays_broken(self):
        r = self._r("nope")
        self.assertEqual(r.kind, "file")
        self.assertEqual(r.resolved_rel, "nope")
        self.assertFalse(os.path.exists(r.abs_path))

    def test_percent_encoded_spaces_and_unicode(self):
        name = "gcommit – workflow pro Git commit messages.md"
        Path(os.path.join(self.tmp, name)).write_text("# T")
        url = ("gcommit%20%E2%80%93%20workflow%20pro%20Git%20commit%20"
               "messages")
        r = self._r(url)
        self.assertEqual(r.resolved_rel, name)
        self.assertEqual(os.path.basename(r.abs_path), name)
        self.assertTrue(os.path.isfile(r.abs_path))

    def test_extensionless_with_fragment_resolves_to_real_file(self):
        Path(os.path.join(self.tmp, "page two.md")).write_text("# P2")
        r = self._r("page%20two?x=1#sec%20tion")
        self.assertEqual(r.resolved_rel, "page two.md")
        self.assertEqual(r.fragment, "sec tion")
        self.assertEqual(r.query, "x=1")
        self.assertTrue(os.path.isfile(r.abs_path))

    def test_root_relative_extensionless_uses_scan_root(self):
        Path(os.path.join(self.tmp, "note.md")).write_text("# N")
        sub_src = os.path.join(self.tmp, "sub", "index.md")
        os.makedirs(os.path.dirname(sub_src))
        Path(sub_src).write_text("# S")
        r = resolve_link("/note", sub_src, self.tmp)
        self.assertEqual(r.resolved_rel, "note.md")
        self.assertFalse(r.is_outside_root)

    def test_dot_in_parent_directory_is_not_an_extension(self):
        d = os.path.join(self.tmp, "v1.2")
        os.makedirs(d)
        Path(os.path.join(d, "notes.md")).write_text("# N")
        r = self._r("v1.2/notes")
        self.assertEqual(r.resolved_rel, "v1.2/notes.md")
        self.assertTrue(os.path.isfile(r.abs_path))

    def test_dangling_symlink_keeps_exact_target(self):
        # A dangling symlink named 'note' counts as present (lexists), so
        # the fallback must not kick in; symlink behavior is unchanged.
        os.symlink(os.path.join(self.tmp, "gone.md"),
                   os.path.join(self.tmp, "note"))
        Path(os.path.join(self.tmp, "note.md")).write_text("# N")
        r = self._r("note")
        self.assertEqual(r.resolved_rel, "note")

    def test_fallback_cannot_bypass_outside_root(self):
        # An extensionless link whose .md candidate escapes the root must
        # still be flagged as outside-root.
        with tempfile.TemporaryDirectory() as outside:
            Path(os.path.join(outside, "secret.md")).write_text("# S")
            os.symlink(os.path.join(outside, "secret.md"),
                       os.path.join(self.tmp, "esc.md"))
            r = self._r("esc")
            self.assertEqual(r.resolved_rel, "esc.md")
            self.assertTrue(r.is_outside_root)

    def test_allow_markdown_fallback_false_disables_fallback(self):
        # Image links disable the fallback: a missing extensionless image
        # stays broken even when a same-basename Markdown document exists.
        Path(os.path.join(self.tmp, "diagram.md")).write_text("# D")
        r = resolve_link("diagram", self.src, self.tmp,
                         allow_markdown_fallback=False)
        self.assertEqual(r.resolved_rel, "diagram")
        self.assertFalse(os.path.exists(r.abs_path))
        # Default (ordinary links) is unchanged.
        r = self._r("diagram")
        self.assertEqual(r.resolved_rel, "diagram.md")

    def test_directory_md_candidate_rejected(self):
        # 'note.md' as a DIRECTORY is not a regular file, so it must not
        # qualify as a fallback candidate.
        os.makedirs(os.path.join(self.tmp, "note.md"))
        r = self._r("note")
        self.assertEqual(r.resolved_rel, "note")
        self.assertFalse(os.path.isfile(r.abs_path))

    def test_fifo_candidate_rejected(self):
        # Special filesystem objects (FIFOs) are not regular files either.
        os.mkfifo(os.path.join(self.tmp, "pipe.md"))
        r = self._r("pipe")
        self.assertEqual(r.resolved_rel, "pipe")
        self.assertFalse(os.path.isfile(r.abs_path))

    def test_symlink_to_regular_file_candidate_ok(self):
        # Symlinks pointing at regular files still qualify as candidates.
        Path(os.path.join(self.tmp, "real-note.md")).write_text("# R")
        os.symlink(os.path.join(self.tmp, "real-note.md"),
                   os.path.join(self.tmp, "sym.md"))
        r = self._r("sym")
        self.assertEqual(r.resolved_rel, "sym.md")
        self.assertTrue(os.path.isfile(r.abs_path))


if __name__ == "__main__":
    unittest.main()
