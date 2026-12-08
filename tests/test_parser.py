#!/usr/bin/env python3
"""Tests for parser module."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parser import parse_headings, parse_links, sanitize_heading_anchor, get_anchor_counts
from models import Heading, Link


class TestParseHeadings(unittest.TestCase):
    def test_simple(self):
        content = """# Main Title

## Section 1

### Subsection A

Some text here.

## Section 2
"""
        headings = parse_headings(content)
        self.assertEqual(len(headings), 4)
        self.assertTrue(all(isinstance(h, Heading) for h in headings))
        self.assertEqual(headings[0].text, "Main Title")
        self.assertEqual(headings[0].level, 1)
        self.assertEqual(headings[0].line_number, 1)
        self.assertEqual(headings[0].commonmark_id, "main-title")

    def test_special_chars(self):
        content = """# Hello World! @ #

## Section <with> "quotes" & {braces} [brackets] (parens) -- dashes—dash

### Test_underscore and spaces
"""
        headings = parse_headings(content)
        self.assertEqual(len(headings), 3)
        self.assertEqual(headings[0].commonmark_id.lower(), "hello-world")
        self.assertIn("_", headings[2].commonmark_id)

    def test_levels_and_dedup(self):
        content = "## First Second Level Heading\n\n## First Second Level Heading\n"
        headings = parse_headings(content)
        self.assertEqual(len(headings), 2)
        self.assertTrue(all(h.level == 2 for h in headings))
        self.assertEqual(headings[0].commonmark_id, "first-second-level-heading")
        self.assertEqual(headings[1].commonmark_id, "first-second-level-heading-2")

    def test_skips_code_fences(self):
        content = "# Real\n\n```\n# Not a heading\n```\n"
        headings = parse_headings(content)
        self.assertEqual(len(headings), 1)
        self.assertEqual(headings[0].commonmark_id, "real")


class TestParseLinks(unittest.TestCase):
    def test_reference_style_explicit(self):
        content = "[docs][readme]\n\n[readme]: https://example.com/readme\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].text, "docs")
        self.assertEqual(links[0].path, "https://example.com/readme")
        self.assertEqual(links[0].line_number, 1)

    def test_reference_style_shortcut_and_collapsed(self):
        content = "[docs][]\n\n[docs]: ./internal-docs.md\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./internal-docs.md")

    def test_reference_style_undefined_ref(self):
        content = "[missing][]\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "")
        self.assertEqual(links[0].text, "missing")

    def test_reference_style_image(self):
        content = "![logo][logo]\n\n[logo]: images/logo.png\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertTrue(links[0].image)
        self.assertEqual(links[0].path, "images/logo.png")

    def test_reference_style_label_is_case_insensitive(self):
        content = "[Text][Flask]\n\n[flask]: https://flask.palletsprojects.com/\n"
        links = parse_links(content)
        self.assertEqual(links[0].path, "https://flask.palletsprojects.com/")

    def test_inline_link_with_title(self):
        content = '[docs](https://example.com/ "the docs")\n'
        links = parse_links(content)
        self.assertEqual(links[0].path, "https://example.com/")

    def test_reference_definition_line_not_treated_as_link(self):
        content = "[Label]: ./file.md\n"
        links = parse_links(content)
        self.assertEqual(len(links), 0)

    def test_def_in_code_block_not_used(self):
        content = "```\n[Label]: ./file.md\n```\n\n[text][label]\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "")  # undefined because def is inside code fence

    def test_masked_code_span_does_not_span_newlines(self):
        content = "```python\nprint('`')\n```\n\n[real](./ok.md)\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./ok.md")
        self.assertEqual(links[0].line_number, 5)

    def test_inline_code_spans_ignored(self):
        content = "Inline code: `[not-a-link](./nope.md)`\n\nReal: [ok](./ok.md)\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./ok.md")
        self.assertEqual(links[0].line_number, 3)

    def test_fenced_code_block_ignored(self):
        content = "```\n[not-a-link](./nope.md)\n```\n\nReal: [ok](./ok.md)\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./ok.md")

    def test_simple(self):
        content = """[Google](https://www.google.com)

[GitHub Local Link](./some-file.md#section)

[Relative Link](../other.md)

[Anchor Only](#top-anchor)

![Image Link](./images/logo.png)

[Email Link](mailto:test@example.com)
"""
        links = parse_links(content)
        self.assertEqual(len(links), 6)
        self.assertTrue(all(isinstance(l, Link) for l in links))
        self.assertEqual(links[0].text, "Google")
        self.assertEqual(links[0].path, "https://www.google.com")
        self.assertEqual(links[0].line_number, 1)
        self.assertTrue(links[4].image)

    def test_no_text_links(self):
        content = "[](https://example.com)\n\n[Text](./file.md)\n"
        links = parse_links(content)
        self.assertEqual(len(links), 2)
        self.assertEqual(links[0].text, "")
        self.assertEqual(links[1].text, "Text")

    def test_same_line_multiple(self):
        content = "[Link A](url1) and [Link B](url2) together.\n"
        links = parse_links(content)
        self.assertEqual(len(links), 2)
        self.assertEqual(links[0].line_number, 1)
        self.assertEqual(links[1].line_number, 1)


class TestSanitizeHeadingAnchor(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(sanitize_heading_anchor("# Hello World"), "hello-world")

    def test_special_chars(self):
        self.assertEqual(sanitize_heading_anchor("# Foo @ Bar & Baz"), "foo-bar-baz")

    def test_empty(self):
        self.assertEqual(sanitize_heading_anchor("#"), "")

    def test_unicode(self):
        result = sanitize_heading_anchor("# 你好世界")
        self.assertTrue(len(result) > 0)


class TestAnchorDedupInvariant(unittest.TestCase):
    def test_dedup_sequence_is_same_2_3(self):
        # Property: N identical headings yield same, same-2, ..., same-N
        content = "\n\n".join(["# Dup"] * 5)
        headings = parse_headings(content)
        ids = [h.commonmark_id for h in headings]
        self.assertEqual(ids, ["dup", "dup-2", "dup-3", "dup-4", "dup-5"])

    def test_dedup_stable_across_interleaved_siblings(self):
        content = "# Dup\n\n# Other\n\n# Dup\n\n# Dup\n"
        headings = parse_headings(content)
        ids = [h.commonmark_id for h in headings]
        self.assertEqual(ids, ["dup", "other", "dup-2", "dup-3"])


class TestGetAnchorCounts(unittest.TestCase):
    def test_duplicates(self):
        # Counts come from raw slugs, so duplicates remain detectable even
        # though final anchor ids are unique.
        headings = parse_headings("# Same\n\n# Same\n")
        self.assertEqual(get_anchor_counts(headings), {"same": 2})

    def test_multiple_duplicates_and_natural_suffix_collision(self):
        content = "# Section\n\n# Section\n\n# Section-2\n\n# Section\n"
        headings = parse_headings(content)
        ids = [h.commonmark_id for h in headings]
        self.assertEqual(len(set(ids)), 4, ids)
        self.assertEqual(get_anchor_counts(headings), {"section": 3})

    def test_exact_duplicate_ids_detected(self):
        # Hand-constructed headings with identical slugs are counted
        h = Heading(text="x", level=1, anchors=["same"], lines=[1], slug="same")
        headings = [h, Heading(text="y", level=1, anchors=["same"], lines=[2], slug="same")]
        self.assertEqual(get_anchor_counts(headings), {"same": 2})


if __name__ == "__main__":
    unittest.main()
