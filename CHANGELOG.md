# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] — 2026-12-08

Initial public release: a stdlib-only, flat-layout Python CLI + library that
audits Markdown files for broken links, missing images, and missing heading
anchors.

### Added

- **CLI** (`python3 main.py <path> ...`): recursive discovery of `.md` /
  `.markdown` files (case-insensitive); `-a/--check-anchors` heading-anchor
  checks; `-f/--format text|json`; `-q/--quiet` (suppresses all output — the
  exit code still signals the result); `--explain` (adds a `reason` field to
  JSON issues / a `why:` suffix to text lines); `-V/--version`.
- **Exit codes**: 0 — clean · 1 — issues found · 2 — error (missing or
  non-Markdown path, unreadable file, non-UTF8 content).
- **JSON output** conforms to `schemas/issues.schema.json` (draft 2020-12);
  in JSON mode the human summary goes to stderr so stdout stays valid JSON.
- **Link parsing**: inline links/images (`[text](url)`, `![alt](url)`) and
  reference-style links (`[text][ref]`, `[text][]`) with resolved reference
  definitions (case-insensitive, whitespace-collapsed labels), `<url>`-wrapped
  targets, one level of nested parentheses, and titles. Fenced and indented
  code blocks, inline code spans (including multiline spans), and escaped
  punctuation are excluded from link detection; reference-definition lines
  are not treated as shortcut links.
- **Heading anchors**: CommonMark-style normalization with per-file
  deduplication (`heading`, `heading-2`, ... — numeric suffixes are skipped
  on natural-name collisions); `get_anchor_counts()` reports raw pre-dedup
  slug duplicates.
- **Link resolution** (`resolver.resolve_link`, the single authoritative
  implementation): relative targets resolve against the source file's
  directory, root-relative targets (`/x`) against the containing scan root;
  fragments are percent-decoded; anchor-only and external URLs
  (http/https/mailto/tel/ftp/protocol-relative) are never treated as local
  files; Obsidian-style extensionless fallback (`<target>.md`, then
  `<target>.markdown` — the exact target wins, targets that already carry an
  extension are never suffixed, only regular files qualify as candidates,
  and image links opt out). Image links must target regular files; ordinary
  links may also target directories.
- **Scanning**: symlink-aware discovery with realpath containment — symlinks
  escaping the scan root are skipped, internal symlinks are followed; broken
  symlinks and non-regular files (FIFOs, sockets, devices) are skipped;
  visited-directory loop protection; directory access errors are collected
  (`ScanIndex.errors`) and reported, never silently treated as success.
- **Issue reporting**: `broken-link`, `outside-root-link`, and
  `missing-anchor` issues with a canonical shape
  (`{type, file, line, message, url, anchor}`); undefined reference
  definitions are reported as broken links; empty inline destinations
  (`[text]()`) are valid and not flagged (`Link.ref_state` distinguishes
  `OK` / `UNDEFINED` / `EMPTY`).
- **Public API**: `__init__.py` re-exports the public API and holds the
  single `__version__` declaration (the CLI's `--version` imports it from
  there); modules import as flat top-level modules with the repository root
  on `sys.path`.
- **Test suite** (`tests/`, unittest): unit tests for parser, scanner,
  resolver, paths, and formatter; CLI subprocess integration tests; seeded
  fuzz tests; performance sanity check; JSON-schema structural check;
  posix-path tests; and real-world fixture smoke tests
  (`test_data/real-world-*.md`).
- **Docs & CI**: README, `docs/architecture.md`, `docs/project-map.md`,
  `docs/api.md`, `docs/roadmap.md`, `docs/release.md`, `CONTRIBUTING.md`;
  GitHub Actions CI runs the suite on Python 3.11/3.12/3.13 plus CLI and
  real-world-fixture smoke tests.
