#!/usr/bin/env python3
"""Structural validation of CLI JSON output against schemas/issues.schema.json.

No jsonschema library is vendored (stdlib only) — this test checks the shape
field-by-field the same way a validator would.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_schema():
    with open(os.path.join(ROOT, "schemas", "issues.schema.json"), encoding="utf-8") as f:
        return json.load(f)


class TestIssuesSchema(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, rel, content):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    def _run_cli_json(self, *extra):
        result = subprocess.run(
            [sys.executable, "main.py", self.tmp, "-f", "json", *extra],
            capture_output=True, text=True, cwd=ROOT,
        )
        return json.loads(result.stdout)

    def test_schema_file_exists_and_is_valid_json(self):
        schema = load_schema()
        self.assertEqual(schema["type"], "object")
        self.assertIn("issues", schema["properties"])

    def test_cli_output_matches_schema_shape(self):
        self._write("ok.md", "# Fine\n")
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n\n[missing-anchor](./ok.md#no-such)\n")
        data = self._run_cli_json("-a")
        schema = load_schema()
        issue_schema = schema["properties"]["issues"]["items"]

        self.assertIsInstance(data, dict)
        self.assertIn("issues", data)
        self.assertIsInstance(data["issues"], list)
        self.assertGreater(len(data["issues"]), 0)

        required = issue_schema["required"]
        allowed = set(issue_schema["properties"])
        for issue in data["issues"]:
            for key in required:
                self.assertIn(key, issue)
            for key, value in issue.items():
                self.assertIn(key, allowed)
                if key == "type":
                    self.assertIn(value, issue_schema["properties"]["type"]["enum"])
                elif key in ("file", "message", "url", "anchor"):
                    self.assertIsInstance(value, str)
                elif key == "line":
                    self.assertIsInstance(value, int)
                    self.assertGreaterEqual(value, 0)
                elif key == "reason":
                    self.assertIsInstance(value, str)

    def test_explain_output_still_valid_with_reason_key(self):
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n")
        data = self._run_cli_json("--explain")
        self.assertEqual(data["issues"][0]["reason"], "target file missing on disk")


if __name__ == "__main__":
    unittest.main()
