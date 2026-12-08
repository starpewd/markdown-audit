#!/usr/bin/env python3
"""CLI integration tests for main.py (subprocess-based)."""

import json
import os
import subprocess
import sys
import tempfile
import shutil
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cli(*args, cwd=None):
    return subprocess.run(
        [sys.executable, "main.py", *args],
        capture_output=True, text=True, cwd=cwd or ROOT,
    )


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _write(self, rel, content):
        p = Path(self.tmp) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        return p

    def test_missing_path_exits_2(self):
        result = run_cli(os.path.join(self.tmp, "does-not-exist.md"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("Error", result.stderr)

    def test_non_markdown_file_exits_2(self):
        p = self._write("notes.txt", "hello")
        result = run_cli(str(p))
        self.assertEqual(result.returncode, 2)

    def test_clean_file_exits_0(self):
        self._write("good.md", "# Title\n\n[ok](./good.md)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)
        self.assertIn("No broken links", result.stdout)

    def test_broken_link_exits_1(self):
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 1)
        self.assertIn("BROKEN LINK", result.stdout)

    def test_json_output_stdout_parses(self):
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n")
        result = run_cli(self.tmp, "-f", "json")
        self.assertEqual(result.returncode, 1)
        # stdout must be valid JSON (summary goes to stderr)
        data = json.loads(result.stdout)
        self.assertIn("issues", data)
        self.assertEqual(data["issues"][0]["type"], "broken-link")

    def test_quiet_suppresses_output(self):
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n")
        result = run_cli(self.tmp, "-q")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.strip(), "")
        self.assertEqual(result.stderr.strip(), "")

    def test_quiet_suppresses_json_output_too(self):
        # In JSON mode, -q means no stdout at all (exit code still signals).
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n")
        result = run_cli(self.tmp, "-q", "-f", "json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.strip(), "")
        self.assertEqual(result.stderr.strip(), "")

    def test_check_anchors_flags_missing_anchor(self):
        self._write("target.md", "# Real Anchor\n")
        self._write("src.md", "# S\n\n[link](./target.md#does-not-exist)\n")
        result = run_cli(self.tmp, "-a")
        self.assertEqual(result.returncode, 1)
        self.assertIn("MISSING ANCHOR", result.stdout)

    def test_check_anchors_passes_for_valid_anchor(self):
        self._write("target.md", "# Real Anchor\n")
        self._write("src.md", "# S\n\n[link](./target.md#real-anchor)\n")
        result = run_cli(self.tmp, "-a")
        self.assertEqual(result.returncode, 0)

    def test_duplicate_paths_deduped(self):
        self._write("a.md", "# A\n")
        result = run_cli(self.tmp, self.tmp)
        self.assertEqual(result.returncode, 0)
        self.assertIn("Scanning 1 markdown file(s)", result.stdout)

    def test_version_flag(self):
        result = run_cli("-V")
        self.assertEqual(result.returncode, 0)
        self.assertIn("markdown-audit", result.stdout)

    def test_non_utf8_file_exits_2(self):
        p = Path(self.tmp) / "bad-bytes.md"
        p.write_bytes(b"# T\n\n[bad](./nope.md)\n\xff\xfe invalid utf-8\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 2)
        self.assertIn("bad-bytes.md", result.stderr)

    def test_unreadable_file_exits_2(self):
        p = self._write("locked.md", "# T\n")
        os.chmod(p, 0o000)
        try:
            # Skip when running with privileges that bypass permission bits
            with open(p):
                pass
            self.skipTest("environment grants read access despite mode 000")
        except OSError:
            pass
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 2)

    def test_external_links_not_flagged(self):
        self._write("ext.md", "# T\n\n[web](https://example.com/path)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_root_relative_link_resolves_against_containing_root(self):
        # `/sub/target.md` resolves against the scan root that contains the file,
        # not the first scan root.
        self._write("sub/source.md", "# S\n\n[t](/sub/target.md)\n")
        self._write("sub/target.md", "# T\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_root_relative_link_missing_target_exits_1(self):
        self._write("sub/source.md", "# S\n\n[t](/sub/missing.md)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Target does not exist", result.stdout)

    def test_root_relative_link_uses_containing_root_across_roots(self):
        # Two scan roots; a root-relative link in the second root resolves
        # against that root, not the first root.
        root1 = os.path.join(self.tmp, "root1")
        root2 = os.path.join(self.tmp, "root2")
        Path(root2).mkdir(parents=True)
        Path(root1).mkdir(parents=True)
        with open(os.path.join(root1, "x.md"), "w") as f:
            f.write("# X\n")
        with open(os.path.join(root2, "source.md"), "w") as f:
            # Same relative layout as a subroot inside root1
            f.write("# S\n\n[t](/fixed.md)\n")
        with open(os.path.join(root2, "fixed.md"), "w") as f:
            f.write("# F\n")
        result = run_cli(root1, root2)
        self.assertEqual(result.returncode, 0)

    def test_root_relative_anchor_check(self):
        self._write("source.md", "# S\n\n[t](/target.md#real-anchor)\n")
        self._write("target.md", "# Real Anchor\n")
        result = run_cli(self.tmp, "-a")
        self.assertEqual(result.returncode, 0)

    def test_root_relative_anchor_missing_exits_1(self):
        self._write("source.md", "# S\n\n[t](/target.md#nope)\n")
        self._write("target.md", "# Real Anchor\n")
        result = run_cli(self.tmp, "-a")
        self.assertEqual(result.returncode, 1)

    def test_issue_shape_is_canonical_across_types(self):
        # broken-link and missing-anchor issues must share the same keys
        self._write("target.md", "# Real Anchor\n")
        self._write(
            "source.md",
            "# S\n\n[missing](./nope.md)\n\n[t](./target.md#nope)\n",
        )
        result = run_cli(self.tmp, "-a", "-f", "json")
        issues = json.loads(result.stdout)["issues"]
        types = {i["type"] for i in issues}
        self.assertIn("broken-link", types)
        self.assertIn("missing-anchor", types)
        key_sets = {frozenset(i.keys()) for i in issues}
        self.assertEqual(len(key_sets), 1)

    def test_issues_are_sorted_by_file_line_type(self):
        # Multiple files with several issues each; output must be sorted by
        # (file, line, type).
        self._write("a-later.md", "# A\n\n[x](./nope-1.md)\n\n[y](./nope-2.md)\n")
        self._write("a-earlier.md", "# B\n\n[z](./nope.md)\n")
        self._write("sub/nested.md", "# C\n\n[q](./missing.md)\n")
        result = run_cli(self.tmp, "-f", "json")
        issues = json.loads(result.stdout)["issues"]
        keys = [(i["file"], i["line"], i["type"]) for i in issues]
        self.assertEqual(keys, sorted(keys))

    def test_empty_file_exits_0(self):
        self._write("empty.md", "")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_heading_only_file_exits_0(self):
        self._write("headings.md", "# Title\n\n## Sub\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_symlinked_file_is_scanned(self):
        # A symlink to a real file inside the root is followed during discovery
        self._write("real.md", "# Real\n")
        os.symlink(os.path.join(self.tmp, "real.md"), os.path.join(self.tmp, "link.md"))
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)
        self.assertIn("Scanning", result.stdout)

    def test_explain_flag_adds_reason_to_output(self):
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n")
        result = run_cli(self.tmp, "--explain")
        self.assertEqual(result.returncode, 1)
        self.assertIn("why:", result.stdout)

    def test_explain_flag_adds_reason_to_json(self):
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n")
        result = run_cli(self.tmp, "--explain", "-f", "json")
        issues = json.loads(result.stdout)["issues"]
        self.assertEqual(issues[0]["reason"], "target file missing on disk")

    def test_normal_output_has_no_reason_field(self):
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n")
        result = run_cli(self.tmp, "-f", "json")
        issues = json.loads(result.stdout)["issues"]
        self.assertNotIn("reason", issues[0])

    def test_image_with_fragment_is_not_anchor_checked(self):
        # Images have no markdown anchors; fragments on image links must not be
        # flagged as missing anchors (targets aren't markdown files).
        self._write("src.md", "# T\n\n![img](./img.png#frag)\n")
        self._write("img.png", "x")
        result = run_cli(self.tmp, "-a")
        self.assertEqual(result.returncode, 0)


class TestProtocolRelativeCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_protocol_relative_link_not_flagged(self):
        p = Path(self.tmp) / "page.md"
        p.write_text("# T\n\n[docs](//example.com/docs)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_escaped_punctuation_link_resolves(self):
        # './file\\)name.md' must resolve to a file literally named
        # 'file)name.md'.
        target = Path(self.tmp) / "file)name.md"
        target.write_text("# T\n")
        (Path(self.tmp) / "src.md").write_text("# S\n\n[x](./file\\)name.md)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)


class TestDisplayPathFallback(unittest.TestCase):
    def test_component_aware_display_fallback(self):
        # A filename like "..draft.md" is a legitimate relative display,
        # not an escape; the component-aware check must keep it.
        import main as main_mod
        cwd = os.getcwd()
        abs_path = os.path.join(cwd, "..draft.md")
        files = [(abs_path, cwd), (abs_path, cwd)]
        out = main_mod._assign_display_paths(files, [cwd])
        self.assertEqual(out[abs_path], "..draft.md")



if __name__ == "__main__":
    unittest.main()


class TestCLIRegression(unittest.TestCase):
    """P2 regression tests: path resolution, symlink policy, overlapping roots."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _write(self, rel, content):
        p = Path(self.tmp) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        return p

    def test_dotdot_filename_not_flagged(self):
        # '..draft.md' is a legitimate filename, not an escape
        self._write("..draft.md", "# T\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_parent_escape_link_flagged(self):
        self._write("index.md", "# T\n\n[x](../outside.md)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 1)
        self.assertIn("OUTSIDE ROOT", result.stdout)

    def test_parent_escape_link_json(self):
        self._write("index.md", "# T\n\n[x](../outside.md)\n")
        result = run_cli(self.tmp, "-f", "json")
        issues = json.loads(result.stdout)["issues"]
        self.assertEqual(issues[0]["type"], "outside-root-link")

    def test_symlink_escape_in_scan_root_flagged(self):
        # A symlink pointing outside the scan root is skipped by the scanner,
        # so its target is never scanned; a relative link from a file to the
        # symlink is flagged as outside-root.
        outside = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, outside, True)
        with open(os.path.join(outside, "secret.md"), "w") as f:
            f.write("# SECRET\n")
        os.symlink(os.path.join(outside, "secret.md"),
                   os.path.join(self.tmp, "escape.md"))
        self._write("src.md", "# S\n\n[x](./escape.md)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 1)
        self.assertIn("OUTSIDE ROOT", result.stdout)

    def test_symlink_inside_root_scanned(self):
        self._write("real.md", "# Real\n")
        os.symlink(os.path.join(self.tmp, "real.md"),
                   os.path.join(self.tmp, "link.md"))
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_explicit_symlink_input_outside_root_exits_2(self):
        # An explicitly supplied symlink file that escapes the root is rejected
        outside = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, outside, True)
        with open(os.path.join(outside, "secret.md"), "w") as f:
            f.write("# SECRET\n")
        link = os.path.join(self.tmp, "link.md")
        os.symlink(os.path.join(outside, "secret.md"), link)
        result = run_cli(link)
        self.assertEqual(result.returncode, 2)

    def test_explicit_symlink_input_inside_root_ok(self):
        self._write("real.md", "# Real\n")
        link = os.path.join(self.tmp, "link.md")
        os.symlink(os.path.join(self.tmp, "real.md"), link)
        result = run_cli(link)
        self.assertEqual(result.returncode, 0)

    def test_broken_symlink_input_exits_2(self):
        link = os.path.join(self.tmp, "broken.md")
        os.symlink(os.path.join(self.tmp, "nonexistent.md"), link)
        result = run_cli(link)
        self.assertEqual(result.returncode, 2)

    def test_overlapping_directory_args_deduped(self):
        # Passing a root and its subdirectory must scan each file once.
        self._write("sub/a.md", "# A\n")
        self._write("b.md", "# B\n")
        result = run_cli(self.tmp, os.path.join(self.tmp, "sub"))
        self.assertEqual(result.returncode, 0)
        self.assertIn("Scanning 2 markdown file(s)", result.stdout)

    def test_multiple_directory_args(self):
        r1 = os.path.join(self.tmp, "r1")
        r2 = os.path.join(self.tmp, "r2")
        Path(r1).mkdir()
        Path(r2).mkdir()
        with open(os.path.join(r1, "a.md"), "w") as f:
            f.write("# A\n")
        with open(os.path.join(r2, "b.md"), "w") as f:
            f.write("# B\n")
        result = run_cli(r1, r2)
        self.assertEqual(result.returncode, 0)
        self.assertIn("Scanning 2 markdown file(s)", result.stdout)

    def test_duplicate_relative_filenames_distinct_display(self):
        # Two roots each containing a file with the same relative name;
        # each broken link must display with a unique file path.
        r1 = os.path.join(self.tmp, "r1")
        r2 = os.path.join(self.tmp, "r2")
        Path(r1).mkdir()
        Path(r2).mkdir()
        with open(os.path.join(r1, "same.md"), "w") as f:
            f.write("# Same\n\n[x](./nope.md)\n")
        with open(os.path.join(r2, "same.md"), "w") as f:
            f.write("# Same\n\n[x](./nope.md)\n")
        result = run_cli(r1, r2, "-f", "json")
        self.assertEqual(result.returncode, 1)
        issues = json.loads(result.stdout)["issues"]
        files = [i["file"] for i in issues]
        self.assertEqual(len(files), 2)
        self.assertEqual(len(set(files)), 2, files)

    def test_empty_destination_not_flagged(self):
        self._write("ok.md", "# T\n\n[link]()\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_undefined_reference_flagged(self):
        self._write("bad.md", "# T\n\n[Missing][undefined]\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Reference definition not found", result.stdout)

    def test_indented_code_block_not_flagged(self):
        self._write("ok.md", "# T\n\n    [not-a-link](./nope.md)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_multiline_code_span_not_flagged(self):
        self._write("ok.md", "# T\n\n`[not-a-link](./nope.md)\n\nmore`\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_escaped_bracket_not_flagged(self):
        self._write("ok.md", "# T\n\n\\[not a link](./nope.md)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0)

    def test_multiple_heading_duplicates_with_natural_suffix(self):
        content = "# Section\n\n# Section\n\n# Section-2\n\n# Section\n"
        self._write("dups.md", content)
        result = run_cli(self.tmp, "-a")
        # No issues -> clean exit
        self.assertEqual(result.returncode, 0)

    def test_same_file_anchor_missing_exits_1(self):
        self._write("src.md", "# S\n\n[x](#does-not-exist)\n")
        result = run_cli(self.tmp, "-a")
        self.assertEqual(result.returncode, 1)
        self.assertIn("MISSING ANCHOR", result.stdout)

    def test_unreadable_referenced_markdown_exits_2(self):
        # A referenced markdown target that cannot be read must surface as
        # exit 2 (validation error), never as silent success.
        p = self._write("target.md", "# T\n")
        self._write("src.md", "# S\n\n[x](./target.md#t)\n")
        os.chmod(p, 0o000)
        try:
            with open(p):
                pass
            self.skipTest("environment grants read access despite mode 000")
        except OSError:
            pass
        result = run_cli(self.tmp, "-a")
        self.assertEqual(result.returncode, 2)

    def test_quiet_json_mode_exit_code_and_empty_output(self):
        self._write("bad.md", "# T\n\n[missing](./nope.md)\n")
        result = run_cli(self.tmp, "-q", "-f", "json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.strip(), "")
        self.assertEqual(result.stderr.strip(), "")

    def test_scan_error_exits_2(self):
        # Nonexistent directory argument -> error, exit 2
        result = run_cli(os.path.join(self.tmp, "nonexistent-dir"))
        self.assertEqual(result.returncode, 2)


class TestSymlinkStatErrorClassification(unittest.TestCase):
    """Explicit symlink input whose target stat fails with a non-ENOENT
    error must be reported as a real error, never misclassified as
    'Not found' (os.path.isfile/isdir swallow such failures)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _make_symlink(self):
        target = os.path.join(self.tmp, "target.md")
        with open(target, "w", encoding="utf-8") as f:
            f.write("# T\n")
        link = os.path.join(self.tmp, "link.md")
        os.symlink(target, link)
        return link

    def _denying_stat(self, original_stat, victim):
        def fake(path, *args, **kwargs):
            if os.fspath(path) == victim:
                raise PermissionError(13, "Permission denied", victim)
            return original_stat(path, *args, **kwargs)
        return fake

    def test_permission_error_on_target_stat_is_not_misreported(self):
        import contextlib
        import io
        from unittest import mock
        import main as main_mod

        link = self._make_symlink()
        argv = ["main.py", link]
        stderr = io.StringIO()
        stdout = io.StringIO()
        with mock.patch("sys.argv", argv), \
             mock.patch("os.stat", side_effect=self._denying_stat(os.stat, link)), \
             contextlib.redirect_stderr(stderr), \
             contextlib.redirect_stdout(stdout):
            code = main_mod.main()
        self.assertEqual(code, 2)
        self.assertIn("cannot stat symlink target", stderr.getvalue())
        self.assertNotIn("Not found", stderr.getvalue())

    def test_broken_symlink_input_reports_not_found(self):
        import main as main_mod

        link = os.path.join(self.tmp, "broken.md")
        os.symlink(os.path.join(self.tmp, "nonexistent.md"), link)
        files, errors, roots = main_mod._collect_inputs([link])
        self.assertEqual(files, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("Not found", errors[0])
        self.assertNotIn("cannot stat", errors[0])


class TestExtensionlessLinkCLI(unittest.TestCase):
    """CLI regression tests for Obsidian-style extensionless link targets."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _write(self, rel, content):
        p = Path(self.tmp) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        return p

    def test_extensionless_real_world_link_with_fragment_passes(self):
        # The real-world pattern: a percent-encoded extensionless URL
        # resolving to 'gcommit – workflow pro Git commit messages.md',
        # with a fragment checked via --check-anchors.
        self._write("gcommit – workflow pro Git commit messages.md",
                    "# Gcommit\n\n## Real Anchor\n")
        self._write("src.md", "# S\n\n"
                    "[workflow](gcommit%20%E2%80%93%20workflow%20pro%20Git%20"
                    "commit%20messages#real-anchor)\n")
        result = run_cli(self.tmp, "-a")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("No broken links", result.stdout)

    def test_missing_extensionless_target_still_broken(self):
        # An extensionless link with neither exact nor .md/.markdown
        # candidate remains a broken link.
        self._write("src.md", "# S\n\n[x](./nope)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Target does not exist", result.stdout)

    def test_png_target_does_not_get_markdown_fallback(self):
        # img.png is missing but img.png.md exists: the CLI must still
        # report a broken link (no extension fallback for .png targets).
        self._write("img.png.md", "not an image")
        self._write("src.md", "# S\n\n![i](./img.png)\n")
        result = run_cli(self.tmp, "-f", "json")
        self.assertEqual(result.returncode, 1)
        issues = json.loads(result.stdout)["issues"]
        self.assertEqual([i["type"] for i in issues], ["broken-link"])

    def test_root_relative_extensionless_resolves_against_scan_root(self):
        self._write("sub/target.md", "# T\n")
        self._write("sub/source.md", "# S\n\n[t](/sub/target)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_missing_extensionless_image_still_broken_when_md_exists(self):
        # Images never use the .md/.markdown fallback: ![Diagram](diagram)
        # must stay broken even though diagram.md exists.
        self._write("diagram.md", "# Diagram doc\n")
        self._write("index.md", "# I\n\n![Diagram](diagram)\n")
        result = run_cli(self.tmp, "-f", "json")
        self.assertEqual(result.returncode, 1)
        issues = json.loads(result.stdout)["issues"]
        self.assertEqual([i["type"] for i in issues], ["broken-link"])

    def test_extensionless_image_exact_target_ok(self):
        # An image link whose exact extensionless target exists is valid;
        # no fallback is involved.
        self._write("diagram", "binary-ish content")
        self._write("index.md", "# I\n\n![Diagram](diagram)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_ordinary_extensionless_link_still_resolves(self):
        # Ordinary links keep the fallback: [document](document) resolves
        # to document.md (contrast with the image cases above).
        self._write("document.md", "# D\n")
        self._write("index.md", "# I\n\n[document](document)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class TestImageDirectoryTarget(unittest.TestCase):
    """Image links accept only regular files; ordinary links may point to
    directories. An image whose target is an existing directory is broken."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _write(self, rel, content):
        p = Path(self.tmp) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        return p

    def test_image_link_to_directory_is_broken(self):
        # 'assets' is a real directory; the image link must be reported as
        # broken (directories are not valid image targets).
        os.makedirs(os.path.join(self.tmp, "assets"))
        self._write("index.md", "# I\n\n![pic](./assets)\n")
        result = run_cli(self.tmp, "-f", "json")
        self.assertEqual(result.returncode, 1)
        issues = json.loads(result.stdout)["issues"]
        self.assertEqual([i["type"] for i in issues], ["broken-link"])

    def test_ordinary_link_to_directory_accepted(self):
        # The same directory target is fine for an ordinary Markdown link.
        os.makedirs(os.path.join(self.tmp, "assets"))
        self._write("index.md", "# I\n\n[docs](./assets)\n")
        result = run_cli(self.tmp)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
