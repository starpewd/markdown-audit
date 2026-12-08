# Project Map — Markdown Audit

A complete inventory of the repository, what lives where, and what to do with it.

## Repository root

```
markdown-audit/
├── .git/                    # Git repository
├── .gitignore               # Standard ignores (__pycache__, etc.)
├── AGENTS.md                # Agent/contributor guidance
├── README.md                # User-facing documentation
├── __init__.py              # Public API re-exports + __version__ (single source of truth)
├── main.py                  # CLI entry point (`python3 main.py ...`)
├── models.py                # Frozen dataclasses + enums
├── scanner.py               # Recursive Markdown discovery
├── parser.py                # Markdown parsing (links, headings, anchors)
├── paths.py                 # Path resolution helpers
├── resolver.py              # Link URL resolution and validation
├── output_formatter.py      # Text/JSON report formatting
├── tests/                   # THE test suite (unittest) — see below
├── docs/                    # Project documentation (see below)
└── test_data/               # Fixture data (not tests)
```

Additional root files:

| Path | Role |
|------|------|
| `CONTRIBUTING.md` | Contribution guide (setup, tests, layout rules, style) |
| `CHANGELOG.md` | Version history |
| `schemas/issues.schema.json` | JSON Schema for the `{"issues": [...]}` CLI output |
| `docs/release.md` | Release checklist |
| `docs/api.md` | Programmatic API reference |
| `.github/workflows/ci.yml` | CI: unittest suite (3.11/3.12/3.13) + CLI and real-world-fixture smoke tests |

## Where to find things

| You want to… | Look at |
|--------------|---------|
| Add a new CLI option | `main.py` — `create_argument_parser()`, then the `main()` pipeline |
| Change how files are discovered | `scanner.py` — `discover_markdown_files()`, `_normalize_extensions()` |
| Change how headings/anchors are parsed | `parser.py` — `parse_headings()`, `sanitize_heading_anchor()`, `get_anchor_counts()` |
| Change how links are parsed | `parser.py` — `parse_links()` (inline + reference-style links; fenced-code + inline-code handling) |
| Change link target resolution | `resolver.py` — `resolve_link()`, `ResolvedTarget`; `paths.py` — `is_within_root()` |
| Change external-URL detection | `resolver.py` — `is_external_url()`, `_EXTERNAL_PREFIXES` |
| Change report format | `output_formatter.py` — `format_issue()`, `format_results_json()`, `format_results_text()` |
| Change data structures | `models.py` — dataclasses/enums; keep them frozen |
| Add/change public exports | `__init__.py` |
| Add tests | `tests/test_<area>.py` — unittest TestCase, root-relative imports via `tests.` |

## Test suite (`tests/`)

| File | Covers |
|------|--------|
| `tests/__init__.py` | Package marker — no logic |
| `tests/test_parser.py` | `parse_headings`, `parse_links`, `sanitize_heading_anchor`, `parse_markdown_content`, `get_anchor_counts` |
| `tests/test_parser_remediation.py` | Regression tests: plain-bracket exclusion, nested-paren/`<url>`/title inline links, reference-style parsing, fence/inline-code tracking, global anchor uniqueness |
| `tests/test_scanner.py` | `discover_markdown_files` recursion, case-insensitivity, symlink escapes, FIFO/broken-symlink skip, loop protection, `get_absolute_path` |
| `tests/test_paths.py` | `is_within_root` (containment, root `/`, symlink escapes), `is_root_relative`, `join_paths`, `ResolvedHeading` status |
| `tests/test_resolver.py` | `resolve_link`, `normalize_link_path`, `is_external_url`, `url_unescape` (relative, root-relative, escapes, symlinks, percent-encoding, anchor/external kinds) |
| `tests/test_output_formatter.py` | `format_issue`, `format_results_json`, `format_results_text` |
| `tests/test_integration.py` | End-to-end scan + parse pipeline (multi-root identity, deduped anchors, symlink skip, outside-root escapes, root-relative resolution) |
| `tests/test_main_cli.py` | CLI behavior (exit codes, JSON/quiet output, anchor checks, dedupe, symlink/outside-root, non-UTF8) |
| `tests/test_posix_paths.py` | posix-style display paths + longest-containing-root context (`_display_path`, `_longest_containing_root`, `_assign_display_paths`) |
| `tests/test_real_world.py` | CLI smoke tests against real-world fixtures (see `test_data/`) |
| `tests/test_schema.py` | Structural check of `schemas/issues.schema.json` against CLI JSON output |
| `tests/test_fuzz.py` | Seeded fuzz over parser/scanner edge cases |
| `tests/test_performance.py` | Perf sanity check (file-count scaling) |

Run: `python3 -m unittest discover -v` from the repo root.

## Docs (`docs/`)

| File | Contents |
|------|----------|
| `docs/architecture.md` | System architecture, data flow, module-by-module reference |
| `docs/project-map.md` | This file — complete inventory |
| `docs/roadmap.md` | Prioritized forward plan (see roadmap for current status) |

## Fixtures (do not treat as tests)

| Directory | Contents |
|-----------|----------|
| `test_data/` | `internal-links-page.md`, `broken-links-example.md`, `linked-subpage.md`, `minimal-heading-page.md`, `self-referencing-link.md`, `external-links-example.md`, `reference-style-example.md`, `real-world-xarray-readme.md` (Apache-2.0), `real-world-flask-readme.md` (MIT), `real-world-werkzeug-readme.md` (MIT) |

## CI / environment

- CI is defined in `.github/workflows/ci.yml`: `python3 -m unittest discover -v`
  on Python 3.11/3.12/3.13, a `python3 main.py --help` smoke test, and the
  real-world fixture smoke test (`tests/test_real_world.py`).
- No external runtime dependencies; stdlib only.
- No build system, no package metadata, no `pyproject.toml` (flat layout is
  intentional — see AGENTS.md).
