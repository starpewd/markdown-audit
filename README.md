# Markdown Audit

A dependency-free Python CLI and library that recursively checks Markdown files for broken local links, missing images, and (optionally) missing heading anchors.

## Requirements

- Python 3.11+ (stdlib only — no external dependencies)

## Usage

```bash
python3 main.py <path> [<path> ...] [options]
```

- `<path>` — a Markdown file or directory. Multiple paths are accepted. Directories are scanned recursively for `.md` and `.markdown` files (case-insensitive).

### Options

| Option | Description |
|--------|-------------|
| `-f`, `--format {text,json}` | Output format (default: `text`) |
| `-V`, `--version` | Print version and exit |
| `-q`, `--quiet` | Suppress all output (stdout/stderr) — exit code still signals result |
| `-a`, `--check-anchors` | Also check that heading anchors referenced by links exist |
| `--explain` | Print why each issue was flagged (`reason` field in JSON / `why:` suffix in text) |
| `-h`, `--help` | Show help message |

### Examples

```bash
# Scan a directory recursively
python3 main.py docs/

# Scan multiple files and/or directories
python3 main.py docs/ reports/ notes/readme.md

# JSON output, check anchors too
python3 main.py docs/ --format json --check-anchors

# Quiet mode (exit code only)
python3 main.py docs/ --quiet
```

### Exit Codes

- **0** — all links and anchors valid
- **1** — broken links or missing anchors found
- **2** — error (missing/non-Markdown path, unreadable file, or non-UTF8 content)

## What it detects

- **Broken local relative links** — `./file.md`, `../parent/README.md` pointing to missing files
- **Missing images** — `![alt](url)` references to missing files
- **External URLs** — skipped entirely: never flagged, never logged
- **Links and images** — inline (`[text](url)`, `![alt](url)`) and reference-style (`[text][ref]`, `[text][]`) forms; reference definitions `[ref]: url` are resolved and validated
- **Missing heading anchors** — fragments (`#section`) in links pointing to nonexistent headings
- **Duplicate heading anchors** — unique ids assigned per file (`heading`, `heading-2`, ...)

## Output formats

### Text (default)

```console
$ python3 main.py test_data/broken-links-example.md
Scanning 1 markdown file(s)

Checked 1 file(s)
Broken links: 4
broken-links-example.md:7: BROKEN LINK: [./getting-started.md] -> Target does not exist: getting-started.md
broken-links-example.md:8: BROKEN LINK: [./advanced/subpage.md] -> Target does not exist: advanced/subpage.md
broken-links-example.md:9: BROKEN LINK: [./faq.md] -> Target does not exist: faq.md
broken-links-example.md:13: BROKEN LINK: [./missing-file.md] -> Target does not exist: missing-file.md
```

Exit code: **1** (issues found). A clean scan prints the summary followed by
`Markdown audit complete. No broken links found.` and exits **0**.

### JSON

In JSON mode stdout is pure JSON (the human summary goes to **stderr**), so
output pipes safely into other tools:

```console
$ python3 main.py test_data/reference-style-example.md -f json
{
  "issues": [
    {
      "type": "broken-link",
      "file": "reference-style-example.md",
      "line": 17,
      "message": "Target does not exist: some-local-file.md",
      "url": "./some-local-file.md",
      "anchor": ""
    }
  ]
}
```

The shape conforms to `schemas/issues.schema.json` (structural check:
`tests/test_schema.py`). `--explain` adds a `reason` key per issue.

## Programmatic API

All modules are flat imports (no package):

```python
import os
import scanner, parser, resolver

# Scan root, resolved to an absolute path
root = os.path.abspath("docs")

# Discover Markdown files recursively
index = scanner.discover_markdown_files(root, [".md"])

for rel in index.markdown_files:  # relative paths, sorted case-insensitively
    abs_path = os.path.abspath(os.path.join(root, rel))
    with open(abs_path, encoding="utf-8") as f:
        content = f.read()

    # Parse headings (CommonMark-style anchors, deduplicated)
    for heading in parser.parse_headings(content):
        print(f"{rel}:{heading.line_number}: #{heading.commonmark_id}")

    # Parse links (inline + reference-style, including images) and resolve
    # each one against the absolute source-file and scan-root paths;
    # image links opt out of the Markdown extension fallback
    for link in parser.parse_links(content):
        result = resolver.resolve_link(
            link.path, abs_path, root,
            allow_markdown_fallback=not link.image)
        print(f"{rel}:{link.line_number}: [{link.text}] -> "
              f"{result.kind} {result.resolved_rel}")
```

## File Structure

```
markdown-audit/
├── main.py               # CLI entry point (python3 main.py ...)
├── __init__.py           # Public API re-exports + single __version__ declaration
├── models.py             # Data models (Heading, Link, Problem, AuditResult, ...)
├── scanner.py            # Recursive file discovery
├── parser.py             # Link/heading parsing, anchor sanitization
├── paths.py              # Path containment helpers
├── resolver.py           # Link URL resolution and validation
├── output_formatter.py   # Text/JSON report formatting
├── tests/                # Test suite — the ONLY test directory (run: python3 -m unittest discover -v)
├── test_data/            # Fixture data (NOT tests) — includes real-world READMEs
├── docs/                 # architecture.md, project-map.md, api.md, roadmap.md, release.md
├── schemas/              # issues.schema.json — JSON Schema for CLI JSON output
├── .github/workflows/    # ci.yml — unittest + smoke tests on Python 3.11/3.12/3.13
├── CHANGELOG.md          # Version history
├── CONTRIBUTING.md       # Contributor guide
├── AGENTS.md             # Agent/contributor guidance
└── README.md             # This file
```

## Notes

- Leading `/` in a target URL is treated as root-relative (relative to the scan root that contains the file — not the first scan root).
- Extensionless targets (Obsidian-style): when the exact local target does not exist and its final component has no extension, `<target>.md` then `<target>.markdown` are tried. The exact target always wins; targets that already carry an extension (e.g. `image.png`) are never suffixed; only regular files qualify as candidates. Image links do not use the fallback — a missing extensionless image stays broken even when a same-basename Markdown document exists.
- Image links must resolve to regular files; ordinary Markdown links may legitimately point to directories as well.
- Symlinks escaping the scan root are skipped during scanning (via realpath containment, not string prefixes); symlinks that stay inside the root are followed. Broken symlinks and non-regular files (FIFOs, sockets, devices) are skipped silently.
- Anchor-only links (`#fragment`) are checked against the containing file's own headings (`-a`).
- Links pointing outside the scan root (`../outside.md`) are reported as `outside-root-link` issues, not broken links.
- All issue types serialize to the same canonical JSON shape (`{type, file, line, message, url, anchor}`); anchor checking applies to non-image Markdown targets only.
- External URLs are never checked or reported (you don't own those servers).
- **Heading anchors** — heading text is normalized with `sanitize_heading_anchor`: strip ATX hashes, lowercase, keep word characters / `-` / `_` (unicode word chars), replace each run of other characters with a single hyphen, collapse hyphens, trim. These are convenience anchors, NOT the official CommonMark `<a>` id rules. Duplicates are then deduplicated statefully (`heading`, `heading-2`, `heading-3`, ..., skipped on natural-name collisions).
- Undefined reference-style links are reported as broken links (`Reference definition not found: [label]`). An explicitly empty inline destination (`[text]()`) is a valid empty href and is not flagged.

See also `docs/api.md` for the programmatic API reference,
`docs/architecture.md` for the system design, and `docs/roadmap.md` for
status and plans.

## Contributing

See `CONTRIBUTING.md` for setup, tests, layout rules, and style. Release
procedure is in `docs/release.md`; history in `CHANGELOG.md`.

## License

Markdown Audit is licensed under the MIT License.

Third-party test fixtures in `test_data/` retain their
respective original licenses. See `test_data/README.md`
for details.
