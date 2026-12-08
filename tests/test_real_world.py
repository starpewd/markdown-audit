#!/usr/bin/env python3
"""Smoke tests running the CLI against real-world Markdown fixtures.

These fixtures are intentionally byte-identical copies of real, free-to-use
documents (README files from well-known open-source projects). The tests
verify the CLI remains usable and clean on documents it did not generate.
"""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_DATA = os.path.join(ROOT, "test_data")


def _real_world_fixtures():
    return sorted(
        str(Path(TEST_DATA) / f)
        for f in os.listdir(TEST_DATA)
        if f.startswith("real-world-") and f.endswith(".md")
    )


class TestRealWorldFixtures(unittest.TestCase):
    def test_fixtures_present(self):
        # Guard against accidentally deleting/moving the real-world fixtures
        self.assertTrue(_real_world_fixtures(), "no real-world fixtures found in test_data/")

    def test_each_fixture_passes_clean(self):
        for fixture in _real_world_fixtures():
            with self.subTest(fixture=os.path.basename(fixture)):
                result = subprocess.run(
                    [sys.executable, "main.py", fixture],
                    capture_output=True, text=True, cwd=ROOT,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("No broken links found", result.stdout)

    def test_json_output_valid_for_each_fixture(self):
        for fixture in _real_world_fixtures():
            with self.subTest(fixture=os.path.basename(fixture)):
                result = subprocess.run(
                    [sys.executable, "main.py", fixture, "-f", "json"],
                    capture_output=True, text=True, cwd=ROOT,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                data = json.loads(result.stdout)
                self.assertEqual(data["issues"], [])

    def test_anchor_check_passes_for_each_fixture(self):
        for fixture in _real_world_fixtures():
            with self.subTest(fixture=os.path.basename(fixture)):
                result = subprocess.run(
                    [sys.executable, "main.py", fixture, "-a"],
                    capture_output=True, text=True, cwd=ROOT,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
