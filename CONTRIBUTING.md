# Contributing

Thanks for helping! This project is a stdlib-only, flat-layout Python CLI + library.

## Development setup

- Python 3.11+ required (developed and verified on 3.13.5).
- No external dependencies. **Do not add any.**

## Running tests

From the repository root:

```bash
python3 -m unittest discover -v
```

Some tests shell out to the CLI (`subprocess`) and use a temp directory — nothing
here writes outside the temp dir.

## Project layout (must not change without a roadmap item)

- Flat layout: modules import as top-level (`import parser`, `import scanner`).
  **Do not** create a `markdown_audit/` package or other subpackages.
- Tests live ONLY in `tests/` (`tests/test_*.py`, unittest). Never add test
  files at the repo root or inside fixtures.
- `test_data/` is user fixture data — never modify, delete, or rewrite it.
  Contributor-owned fixtures may be added with descriptive names; real-world
  fixtures use `real-world-*.md` and must stay byte-identical to upstream.

## Style conventions

- `python3 main.py ...` is the CLI; `tests/test_*.py` is the suite.
- Keep modules single-purpose; one canonical API per concern.
- Diagnostics (`Error: ...`) go to stderr; JSON mode keeps stdout valid JSON
  (human summary goes to stderr).
- CLI exit codes: **0** clean · **1** issues · **2** error.
- Docs (`README.md`, `docs/architecture.md`, `docs/project-map.md`, `AGENTS.md`,
  `docs/roadmap.md`, `docs/api.md`, `docs/release.md`) are kept in sync with
  the code — update them in the same change whenever behavior changes.

## Pull request checklist

- [ ] `python3 -m unittest discover` is green
- [ ] Docs updated to match the change
- [ ] No new dependencies, no new packages, no test files outside `tests/`
