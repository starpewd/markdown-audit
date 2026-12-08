# Roadmap — Markdown Audit

Prioritized plan of work to take the project from "working flat-layout CLI"
to a solid, maintainable tool. Items are ordered roughly by impact; each has a
"done when" check. Completed items are kept as a record of what shipped.

## 1. Real-world validation & fixtures (done)

The tool is exercised against real-world documents via `tests/test_real_world.py`.

- [x] Fetch a real, free-to-use Markdown document and run the CLI against it —
      `test_data/real-world-xarray-readme.md` (Apache-2.0),
      `real-world-flask-readme.md` (MIT), `real-world-werkzeug-readme.md` (MIT)
      all pass clean (0 issues).
- [x] Add real-world fixtures and keep a smoke test that runs the CLI against them —
      `tests/test_real_world.py` runs text + JSON + `-a` mode against every
      `real-world-*.md` fixture.
- [x] Capture the real-file verification as an executable test — see `tests/test_real_world.py`.

## 2. Correctness & edge cases (high priority)

- [x] **Reference-style link detection** — `parse_links` handles inline
      links and reference-style links (`[text][ref]`, `[text][]` collapsed);
      plain shortcut references like `[label]` are deliberately NOT parsed,
      resolving `[label]: url` definitions (case-insensitive, whitespace-collapsed).
      Undefined references are returned with an empty `path` and are flagged by the
      CLI as broken links.
- [x] **Inline vs. edge-case link parsing** — `parse_links` now supports
      one level of nested parentheses in inline URLs, `<url>`-wrapped targets,
      and `[text](url "title")` titles. Remaining edge cases (e.g. deeply nested
      brackets inside link text) still fall back gracefully.
- [x] **Root-relative vs. external resolution consistency** — root-relative
      links (`/foo.md`) are resolved against the containing scan root; explicit
      CLI tests cover containing-root resolution, cross-root behavior, and
      anchor checking (see `tests/test_main_cli.py`); semantics documented in
      `README.md` and `docs/architecture.md`.
- [x] **Anchor checking for images/other targets** — issue model unified:
      every issue type serializes to the same canonical shape
      (`{type, file, line, message, url, anchor}`) via `format_issue`; images
      and external targets are never anchor-checked. Canonical shape and
      image-fragment behavior covered by tests in `tests/test_main_cli.py`.
- [x] **Cross-platform path handling** — display and resolved paths are
      normalized to posix separators (`_display_path`, `_assign_display_paths`,
      `resolver.resolve_link`, `paths.is_within_root`); logic covered by
      `tests/test_posix_paths.py`. Actual Windows-OS verification is deferred
      to the CI-configuration item (#3), which should include a Windows runner.
- [x] **Parser & scanner correctness hardening** — parser link parsing
      (plain-bracket exclusion, reference-style only, nested parens/`<url>`/titles,
      fence and inline-code tracking), global anchor uniqueness, symlink/loop-safe
      scanning, realpath containment, abs-path identity, outside-root issue
      type, and quiet-mode silence.
- [x] **Unreadable/non-UTF8 files** — unreadable files exit 2 with an
      `Error:` on stderr (`tests/test_main_cli.py::test_unreadable_file_exits_2`);
      non-UTF8 content is now strictly decoded and exits 2 with `Error:`
      (`tests/test_main_cli.py::test_non_utf8_file_exits_2`).

## 3. Developer experience

- [x] **CI configuration** — `.github/workflows/ci.yml` runs the unittest
      suite on Python 3.11/3.12/3.13, plus `--help` and the real-world fixture
      smoke test. Windows-OS verification is still pending (add a Windows
      runner if this repo moves off a single platform).
- [x] **Packaging** — deferred by decision: flat layout (AGENTS.md) is kept;
      no `pyproject.toml` or console-script packaging. `docs/release.md`
      documents how to cut releases without installing.
- [x] **Architecture docs** — `docs/architecture.md` and
      `docs/project-map.md` are the canonical references; updated with every
      behavior change (CI, root-relative resolution, posix display paths,
      strict UTF-8, reference-style parsing, canonical issue shape).
- [x] **CONTRIBUTING.md** — added: setup, test commands, layout rules, style
      conventions, PR checklist.
- [x] **Release checklist** — `CHANGELOG.md` added; release procedure
      documented in `docs/release.md` (version bump in `__init__.py`,
      changelog entry, tag, GitHub release).

## 4. Feature ideas (medium priority)

- [ ] **Watch mode / repeated invocation** — re-scan and diff on file change
      (e.g. `markdown-audit --watch docs/`).
- [x] **Structured output for CI** — `schemas/issues.schema.json` ships the
      JSON Schema for the `{"issues": [...]}` shape; `tests/test_schema.py`
      structurally validates CLI JSON output against it.
- [ ] **Diff mode** — compare two scan results (baseline vs. current) so CI
      can fail only on new issues.
- [ ] **Markdown tables in text output** — optional tabular output for
      readability in CI logs.
- [x] **Quiet `-q` also in JSON mode** — confirmed: `-q` suppresses stdout
      and stderr in both text and JSON modes (exit code still signals);
      covered by `tests/test_main_cli.py::test_quiet_suppresses_json_output_too`
      and documented in README.

## 5. Robustness & testing

- [x] **Parser fuzz tests** — `tests/test_fuzz.py` runs seeded random
      fragments through `parse_headings`/`parse_links` and asserts no crashes
      (plus idempotence on empty/plain text).
- [x] **Performance check** — `tests/test_performance.py` bounds parse time
      of the large real-world fixture (generous 5s bound over 20 iterations)
      to catch accidental quadratic behavior.
- [x] **CLI tests on unreadable/odd-content files** — covered: empty files,
      heading-only files, symlinked files, unreadable files, non-UTF8 files
      (`tests/test_main_cli.py`).
- [x] **Property tests** — anchor dedup invariant (`same`, `same-2`, ...,
      including interleaved siblings) in `tests/test_parser.py`;
      issue ordering (`file`, `line`, `type`) in `tests/test_main_cli.py`.

## 6. Nice to haves

- [x] **JSON Schema export** — `schemas/issues.schema.json` ships with the
      repo and is validated by `tests/test_schema.py`.
- [ ] **`markdown-audit` as a proper CLI entry point** — deferred (packaging
      is intentionally not done; see section 3).
- [x] **Documentation for programmatic API users** — `docs/api.md` added
      (module-by-module signatures and examples).
- [x] **`--explain` mode** — `--explain` prints why each issue was flagged
      (`reason` field in JSON, `why:` suffix in text); reason included only
      when the flag is passed.

## Definition of done (overall)

- All items above either implemented or explicitly deferred with a reason.
- `python3 -m unittest discover` green on CI across supported Python versions.
- README, `docs/architecture.md`, `docs/project-map.md`, `AGENTS.md`, and
  this roadmap all agree with the actual code.
