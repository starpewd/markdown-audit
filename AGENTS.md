# AGENTS.md — Markdown Audit

Guidance for AI agents (and contributors) working in this repository.

## What this project is

A stdlib-only, flat-layout Python CLI + library that audits Markdown files for
broken links, missing images, and (optionally) missing heading anchors.

- Python 3.11+ required (developed/verified on 3.13.5).
- No external dependencies. Do NOT add any.
- Flat layout: no `markdown_audit/` package. Modules are imported as top-level
  modules (`import parser`, `import scanner`, ...). Do not create a package.
- Current version: `1.0.0` (single declaration in `__init__.py`; `main.py`
  imports it for `--version`).

## Repository layout

| Path | Role |
|------|------|
| `main.py` | CLI entry point (`python3 main.py ...`) |
| `models.py` | Frozen dataclasses + enums (`Heading`, `Link`, `Problem`, `AuditResult`, `ScanResult`, `ProblemType`, `Severity`, `Location`) |
| `scanner.py` | Recursive Markdown discovery (`discover_markdown_files`, `ScanIndex`, `FileInfo`, `validate_markdown_file`, `get_absolute_path`) |
| `parser.py` | Markdown parsing (`parse_headings`, `parse_links`, `sanitize_heading_anchor`, `parse_markdown_content`, `get_anchor_counts`). `parse_links` handles inline (`[t](u)`) and reference-style (`[t][ref]`, `[t][]` collapsed) links; links with an undefined reference are returned with an empty `path` and `ref_state=UNDEFINED` |
| `paths.py` | Path containment + heading-resolution helpers (`is_within_root`, `is_root_relative`, `join_paths`, `ResolvedHeading`) |
| `resolver.py` | Link URL resolution (`resolve_link`, `ResolvedTarget`, `normalize_link_path`, `is_external_url`, `url_unescape`) |
| `output_formatter.py` | Report formatting (`format_issue`, `format_results_json`, `format_results_text`) |
| `__init__.py` | Re-exports the public API + `__version__` |
| `tests/` | All tests (unittest suites + `__init__.py`). This is the ONLY test directory. |
| `docs/` | Architecture, project-map, roadmap, and release docs |
| `CHANGELOG.md` | Version history (bump with releases) |
| `CONTRIBUTING.md` | How to contribute |
| `.github/workflows/ci.yml` | CI config |
| `README.md` | User documentation |
| `test_data/` | Data fixtures (NOT tests) — keep them untouched unless asked |

## Commands

```bash
# Run the full suite (from repo root)
python3 -m unittest discover -v

# Run the CLI
python3 main.py <path> [<path> ...] [-f text|json] [-a] [-q] [-V]
```

Exit codes: **0** clean · **1** issues found · **2** error.

## Conventions

- Tests live ONLY in `tests/`. Do not add test files anywhere else (root,
  fixtures, etc.). Test files must be `tests/test_*.py` and use unittest.
- Do not modify non-test project files for test-organization tasks.
- Diagnostics must never discard user changes.
- No commits unless the user explicitly asks. Nothing to push without review.
- Preserve existing behavior; make minimal, focused changes.
- Fixtures in `test_data/` are
  user data — do not delete or rewrite them.

## Known quirks / gotchas

- Canonical fields are `Link.path` and `Heading.anchors`; `Heading.commonmark_id`
  is the first anchor (convenience property).
- `is_external_url` treats anchor-only and empty URLs as NOT external.
- `sanitize_heading_anchor` is a pure function; anchor deduplication
  (`heading`, `heading-2`, ...) happens inside `parse_headings`, not the sanitizer.
- `parse_links`/`parse_headings` skip fenced code blocks AND indented code blocks (4+ leading columns, tab-aware); inline code spans are masked with an exact-length, newline-preserving scanner (multiline spans are supported), and escaped Markdown syntax (`\[`, `\]`, `\` escapes of punctuation) is masked so escaped brackets/parens never start or end links (escaped characters are restored in `Link.text`/`Link.path` and reference-definition labels/targets). Reference-definition lines (`[label]: url`) are masked out of the inline link matches so they are not treated as shortcut links.
- ATX heading indentation: up to 3 leading spaces are allowed (tab-aware); 4+ indented lines are code blocks, not headings.
- `LinkRefState`: inline links with an empty destination (`[t]()`) carry `ref_state=EMPTY`; reference links with an unresolved `[ref]` carry `ref_state=UNDEFINED`; resolved links carry `ref_state=OK`. `get_anchor_counts` counts raw (pre-dedup) slugs from `Heading.slug`.
- In JSON output mode, the human summary goes to **stderr** so stdout remains
  valid JSON. Do not print the summary to stdout in JSON mode.
