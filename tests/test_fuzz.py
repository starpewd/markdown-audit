#!/usr/bin/env python3
"""Simple seeded fuzz tests for parser.py — no crashes on random markdown."""

import random
import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parser import parse_headings, parse_links

TOKENS = [
    "#", "##", "###", "[text](url)", "[ref][ref]", "[ref]", "![img](i.png)",
    "```", "~~~", "[label]: ./file.md", "`code`", "`multi\nline`", "\n", " ",
    "word", "(nested)", ".md", ":", "/", "-", "#", "[", "]", "(", ")",
]


def random_fragment(rng):
    n = rng.randint(0, 60)
    return "".join(rng.choice(TOKENS) for _ in range(n))


class TestParserFuzz(unittest.TestCase):
    def test_parse_links_never_crashes(self):
        rng = random.Random(20260730)
        for i in range(500):
            with self.subTest(iteration=i):
                links = parse_links(random_fragment(rng))
                for link in links:
                    self.assertIsInstance(link.text, str)
                    self.assertIsInstance(link.path, str)

    def test_parse_headings_never_crashes(self):
        rng = random.Random(90210)
        for i in range(500):
            with self.subTest(iteration=i):
                headings = parse_headings(random_fragment(rng))
                for h in headings:
                    self.assertIsInstance(h.level, int)
                    self.assertTrue(1 <= h.level <= 6)

    def test_idempotent_on_empty_and_plain_text(self):
        for content in ["", "no markdown here", "\n\n\n", "   "]:
            self.assertEqual(parse_links(content), [])
            self.assertEqual(parse_headings(content), [])


if __name__ == "__main__":
    unittest.main()
