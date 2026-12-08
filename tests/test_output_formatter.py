#!/usr/bin/env python3
"""Tests for output formatter module."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from output_formatter import format_issue, format_results_json, format_results_text


class TestFormatIssue(unittest.TestCase):
    def test_broken_link(self):
        issue = format_issue({
            "type": "broken-link",
            "file": "docs/index.md",
            "line": 10,
            "url": "./missing.md",
            "message": "Target does not exist: ./missing.md",
        })
        self.assertEqual(issue["type"], "broken-link")
        self.assertEqual(issue["line"], 10)
        self.assertIn("does not exist", issue["message"].lower())

    def test_missing_anchor(self):
        issue = format_issue({
            "type": "missing-anchor",
            "file": "docs/readme.md",
            "line": 3,
            "anchor": "header",
            "message": "Anchor 'header' not found in docs/readme.md",
        })
        self.assertEqual(issue["type"], "missing-anchor")
        self.assertEqual(issue["anchor"], "header")


class TestFormatResultsJson(unittest.TestCase):
    def test_empty(self):
        parsed = json.loads(format_results_json([]))
        self.assertEqual(parsed["issues"], [])

    def test_with_issues(self):
        issues = [
            {"type": "broken-link", "file": "a.md", "line": 1, "url": "./x.md", "message": "not found"},
            {"type": "missing-anchor", "file": "b.md", "line": 2, "anchor": "h", "message": "missing"},
        ]
        parsed = json.loads(format_results_json(issues))
        self.assertEqual(len(parsed["issues"]), 2)
        self.assertEqual(parsed["issues"][0]["type"], "broken-link")
        self.assertEqual(parsed["issues"][1]["type"], "missing-anchor")


class TestFormatResultsText(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(format_results_text([]), "")

    def test_contains_message(self):
        issues = [{"type": "broken-link", "file": "a.md", "line": 5, "url": "./x.md", "message": "not found"}]
        text = format_results_text(issues)
        self.assertIn("not found", text)
        self.assertIn("a.md", text)


if __name__ == "__main__":
    unittest.main()
