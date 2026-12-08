#!/usr/bin/env python3
"""Benchmark-ish regression test over the real-world fixtures.

Not a benchmark: just a generous time bound on the full-file parse of the
larger real-world fixture, to catch accidental quadratic blowups (e.g. a
regex that degrades on real documents). If this is ever exceeded, profile
`parse_links`/`parse_headings` before loosening the bound.
"""

import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import parser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestPerformance(unittest.TestCase):
    def test_real_world_fixture_parse_time_is_bounded(self):
        fixture = os.path.join(ROOT, "test_data", "real-world-xarray-readme.md")
        with open(fixture, encoding="utf-8") as f:
            content = f.read()
        start = time.perf_counter()
        for _ in range(20):
            links = parser.parse_links(content)
            headings = parser.parse_headings(content)
        elapsed = time.perf_counter() - start
        self.assertGreater(len(links), 0)  # sanity: the parse did something
        self.assertLess(elapsed, 5.0, f"parse took {elapsed:.2f}s for 20 iterations")


if __name__ == "__main__":
    unittest.main()
