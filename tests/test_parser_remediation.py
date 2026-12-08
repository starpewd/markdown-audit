#!/usr/bin/env python3
"""Regression tests for parser remediation (plain brackets, fences, anchors)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parser import parse_links, parse_headings, sanitize_heading_anchor


class TestPlainBracketsNotLinks(unittest.TestCase):
    def test_todo_not_a_link(self):
        self.assertEqual(parse_links("[TODO]"), [])

    def test_code_index_not_a_link(self):
        self.assertEqual(parse_links("array[index]"), [])

    def test_plain_brackets_not_a_link_in_line(self):
        content = "See array[index] and [TODO] here.\n\nReal: [ok](./ok.md)\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./ok.md")

    def test_shortcut_ref_not_parsed_as_link(self):
        # Plain shortcut refs (e.g. [label]) are plain text, not links
        content = "[missing]\n\n[missing]: ./file.md\n"
        links = parse_links(content)
        self.assertEqual(len(links), 0)


class TestFenceHandling(unittest.TestCase):
    def test_4_tick_fence_with_3_tick_inside(self):
        content = "````\n```\n# Not a heading\n```\n````\n\n# Real\n"
        headings = parse_headings(content)
        self.assertEqual([h.commonmark_id for h in headings], ["real"])

    def test_mixed_fence_chars_not_closing(self):
        content = "```\n# Not in fence\n~~~\n# Also still in fence\n```\n\n# Real\n"
        headings = parse_headings(content)
        self.assertEqual([h.commonmark_id for h in headings], ["real"])

    def test_tilde_fence(self):
        content = "~~~\n# Not a heading\n~~~\n\n# Real\n"
        headings = parse_headings(content)
        self.assertEqual([h.commonmark_id for h in headings], ["real"])

    def test_fence_with_info_string_ignored(self):
        content = "```python\n# Not a heading\n```\n\n# Real\n"
        headings = parse_headings(content)
        self.assertEqual([h.commonmark_id for h in headings], ["real"])

    def test_multi_backtick_code_span_masked(self):
        content = "``[not-a-link](./nope.md)``\n\nReal: [ok](./ok.md)\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./ok.md")

    def test_code_span_never_spans_newlines(self):
        # An unclosed code span on line 1 must not swallow the link on line 2
        content = "``[x](./nope.md)\n[y](./ok.md)\n"
        links = parse_links(content)
        paths = [l.path for l in links]
        self.assertIn("./ok.md", paths)


class TestAnchorDedup(unittest.TestCase):
    def test_numeric_suffix_collision(self):
        # "# Section" twice plus a natural "# Section-2" must stay unique:
        # the duplicate shifts to "section-3" so the natural heading keeps
        # "section-2" (generated IDs never collide with natural slugs).
        content = "# Section\n\n# Section\n\n# Section-2\n"
        headings = parse_headings(content)
        ids = [h.commonmark_id for h in headings]
        self.assertEqual(ids, ["section", "section-3", "section-2"])

    def test_repeated_natural_suffix_collisions(self):
        # Generated candidates must also skip natural slugs of repeated
        # groups: "# A-2" appears twice and "# A-3" once, so the second
        # "# A" cannot take "a-2"/"a-3" and lands on "a-4".
        content = "# A\n\n# A\n\n# A-2\n\n# A-2\n\n# A-3\n\n# A\n"
        headings = parse_headings(content)
        ids = [h.commonmark_id for h in headings]
        self.assertEqual(
            ids, ["a", "a-4", "a-2", "a-2-2", "a-3", "a-5"]
        )
        self.assertEqual(len(ids), len(set(ids)))

    def test_natural_numeric_slug_not_deduped(self):
        content = "# Installation\n\n# Installation-99\n"
        headings = parse_headings(content)
        ids = [h.commonmark_id for h in headings]
        self.assertIn("installation-99", ids)


class TestSanitize(unittest.TestCase):
    def test_empty_input(self):
        self.assertEqual(sanitize_heading_anchor(""), "")

    def test_empty_after_strip(self):
        self.assertEqual(sanitize_heading_anchor("#"), "")

    def test_trailing_hashes_stripped(self):
        self.assertEqual(sanitize_heading_anchor("## Title ##"), "title")


class TestEscapeRestoration(unittest.TestCase):
    def test_escaped_text_char_restored(self):
        links = parse_links("[A\\*B](./file.md)")
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].text, "A*B")

    def test_escaped_paren_in_url_restored(self):
        links = parse_links("[Link](./file\\)name.md)")
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./file)name.md")

    def test_escaped_bracket_in_text_restored(self):
        links = parse_links("[a\\[b](./x.md)")
        # Escaped bracket is masked so it cannot start/end the label;
        # the link must still be found and the escaped char restored.
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].text, "a[b")

    def test_backslash_parity_not_escape_of_bracket(self):
        # An escaped backslash (\\) must NOT escape the following bracket:
        # only the escaped backslash is masked, not the literal bracket.
        links = parse_links("[a\\\\[b](./x.md)")
        # Two backslashes + literal bracket: the bracket stays a real bracket.
        self.assertGreaterEqual(len(links), 1)
        # Either the link is found via inner bracket (text 'b') or not at all;
        # in no case may the link text contain the raw backslash.
        for link in links:
            self.assertNotIn("\\", link.text)

    def test_escaped_backslash_restored_in_text(self):
        links = parse_links("[a\\\\b](./x.md)")
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].text, "a\\b")

    def test_trailing_literal_control_char_no_crash(self):
        # A literal U+0001 at the end of a label or URL is not a placeholder;
        # restoration must not IndexError and must preserve the character.
        links = parse_links("[a\x01](./x.md)")
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].text, "a\x01")
        self.assertEqual(links[0].path, "./x.md")

        links = parse_links("[t](./x\x01)")
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].text, "t")
        self.assertEqual(links[0].path, "./x\x01")


class TestExactLengthCodeSpans(unittest.TestCase):
    def test_opening_run_longer_than_closing_is_not_a_span(self):
        # Opening 2-backtick run, closer is 3-backtick run: not a valid span.
        links = parse_links("``start ``` [not-a-link](./missing.md) end``")
        self.assertEqual(links, [])

    def test_opening_run_shorter_than_closing_is_not_a_span(self):
        links = parse_links("`start `` [not-a-link](./missing.md) end`")
        self.assertEqual(links, [])

    def test_equal_length_runs_mask_span(self):
        links = parse_links("``[not-a-link](./missing.md)``")
        self.assertEqual(links, [])

    def test_multiline_span_masked_with_newline_preserved(self):
        links = parse_links("``[not-a-link](./missing.md)\nmore``")
        self.assertEqual(links, [])
        links2 = parse_links("``x``\n[real](./real.md)")
        self.assertEqual([l.path for l in links2], ["./real.md"])

    def test_no_valid_closer_treated_as_plain_text(self):
        # Unclosed span opening run must not swallow later content: link found.
        links = parse_links("``[x](./nope.md)\n[y](./ok.md)\n")
        paths = [l.path for l in links]
        self.assertIn("./ok.md", paths)


class TestFenceAwareCodeSpans(unittest.TestCase):
    """Fused masking pass: code spans are fence-aware and escapes are literal
    inside spans (backslashes never suppress a span closer)."""

    def test_span_cannot_open_on_fence_line(self):
        # The lone backtick on the fence-content line must not pair with the
        # backtick on line 4: fence lines never open spans, so the real link
        # on line 4 is still found.
        content = "```text\n`\n````\ntext ` [real](./missing.md)\n"
        links = parse_links(content)
        self.assertEqual([l.path for l in links], ["./missing.md"])

    def test_escaped_backtick_does_not_suppress_closer(self):
        # Escapes do not apply inside code spans (CommonMark): the escaped
        # backtick is a literal closer, so only the real link survives.
        content = "`[not-a-link](./bad.md)\\` [real](./ok.md)"
        links = parse_links(content)
        self.assertEqual([l.path for l in links], ["./ok.md"])

    def test_closer_search_stops_at_fence_boundary(self):
        # An unclosed span opening before a fence must not close across the
        # fence: the opening run is plain text and both links are parsed.
        content = "` [x](./a.md)\n```\n`\n```\n\n[real](./b.md)\n"
        links = parse_links(content)
        self.assertEqual([l.path for l in links], ["./a.md", "./b.md"])

    def test_span_masking_does_not_fabricate_indent(self):
        # A span at the start of a line is masked to spaces; that must not
        # make a following link look like indented code (indentation is
        # judged from the original line).
        content = "`code` [real](./ok.md)\n"
        links = parse_links(content)
        self.assertEqual([l.path for l in links], ["./ok.md"])

    def test_genuinely_indented_line_still_excluded(self):
        # A real 4-space-indented line is an indented code block; its link
        # stays excluded even with a span on the line.
        content = "    `code` [not-a-link](./nope.md)\n"
        links = parse_links(content)
        self.assertEqual(links, [])


class TestReferenceDefinitionEscapeRestoration(unittest.TestCase):
    def test_escaped_paren_in_reference_target_url(self):
        content = "[Link][ref]\n\n[ref]: ./file\\)name.md\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./file)name.md")

    def test_escaped_paren_in_reference_target_url_angle_wrapped(self):
        content = "[Link][ref]\n\n[ref]: <./file\\)name.md>\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./file)name.md")

    def test_escaped_char_in_reference_label(self):
        content = "[Link][l\\)ab]\n\n[l\\)ab]: ./other.md\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].ref_state.name, "OK")
        self.assertEqual(links[0].path, "./other.md")

    def test_escaped_backslash_parity_in_reference_target(self):
        # An escaped backslash (\\) must NOT escape the following ] — the
        # bracket is part of the URL, not syntax.
        content = "[Link][ref]\n\n[ref]: ./f\\\\]ile.md\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./f\\]ile.md")

    def test_escaped_bracket_in_reference_target(self):
        content = "[Link][ref]\n\n[ref]: ./f\\]ile.md\n"
        links = parse_links(content)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].path, "./f]ile.md")


if __name__ == "__main__":
    unittest.main()
