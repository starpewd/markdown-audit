# Programmatic API — Markdown Audit

Flat-layout public API, re-exported from `__init__.py` (`import markdown_audit`
is NOT a thing — this is a flat repo; import the modules at the top level with
the repository root on `sys.path`).

```python
import models, parser, scanner, paths, resolver, output_formatter
```

The version is declared exactly once, in `__init__.py` (`__version__`); the
CLI's `--version` imports it from there.

## models.py

Frozen dataclasses + enums:

| Name | Shape |
|------|-------|
| `Heading` | `text: str`, `level: int` (1–6), `anchors: list[str]`, `lines: list[int]`, `slug: str` (raw normalized slug, pre-dedup) |
| `Link` | `path: str`, `text: str = ""`, `image: bool = False`, `line_number: int = 0`, `ref_state: LinkRefState = LinkRefState.OK` |
| `Problem` | `problem_type: ProblemType`, `location: Location`, `message: str`, `expected: str \| None = None` |
| `Location` | `path: str`, `line: int` |
| `AuditResult` | `path: str`, `problems: list[Problem]`, `headings: dict[str, Heading]` |
| `ScanResult` | `path: str`, `results: dict[str, AuditResult]` |
| `ProblemType` | enum: `BROKEN_LINK`, `OUTSIDE_ROOT_LINK`, `MISSING_HEADING`, `MISSING_QUERY_FRAGMENT`, `CIRCULAR_LINK` |
| `Severity` | enum: `ERROR`, `WARNING` |
| `LinkRefState` | enum: `OK`, `UNDEFINED` (unresolved reference), `EMPTY` (empty inline destination) |

`Heading` has read-only `line_number` and `commonmark_id` properties
(first line / first anchor).

## parser.py

Pure parsing (no I/O except strings):

- `sanitize_heading_anchor(text) -> str` — CommonMark-style anchor: lowercase,
  whitespace → hyphens, drop non-alphanumerics (unicode word chars, `-`, `_`), collapse repeats, trim. Pure.
- `parse_links(markdown) -> list[Link]` — inline links/images
  (`![alt](url)`, `[text](url)`) and reference-style links (`[text][ref]`,
  `[text][]` collapsed); resolves `[label]: url` definitions
  (case-insensitive, whitespace-collapsed labels); skips fenced AND indented
  code blocks; masks inline code spans (exact-length delimiter matching,
  multiline spans supported) and escaped Markdown syntax so escaped
  brackets/parens never start or end links (the escaped characters are
  restored in `Link.text`/`Link.path` and in reference-definition labels and
  targets). Links with an undefined reference are returned with `path=""` and
  `ref_state=UNDEFINED`; `[text]()` yields `path=""` and `ref_state=EMPTY`.
- `parse_headings(markdown) -> list[Heading]` — ATX headings (`#`–`######`,
  up to 3 leading spaces, tab-aware), skips fenced and indented code blocks,
  deduplicates anchors globally per file (`heading`, `heading-2`, ... —
  numeric suffixes are skipped on natural-name collisions).
- `parse_markdown_content(markdown) -> dict` — returns `{headings, links, images}`.
- `get_anchor_counts(headings) -> dict[str, int]` — raw pre-dedup slug counts
  (e.g. `{"same": 2}`); duplicates only.

## scanner.py

- `discover_markdown_files(scan_root, extensions=None) -> ScanIndex` —
  recursive discovery (default `['.md', '.markdown']`, case-insensitive);
  follows symlinked dirs/files that stay inside the root (realpath containment,
  no string-prefix matching); skips symlinks that escape (never reported as
  valid); skips broken symlinks and non-regular files (FIFOs, sockets,
  devices); broken symlinks are skipped silently; other stat failures are
  recorded in `ScanIndex.errors`; dedupes visited directories by realpath;
  sorted case-insensitively.
- `validate_markdown_file(abs_path, root) -> (abs_path|None, error|None)` —
  same symlink/file policy for explicitly supplied files.
- `get_absolute_path(base_dir, rel_path) -> str | None`.
- `FileInfo(path, abs_path, is_dir, is_symlink_escape)`.

## paths.py

- `is_within_root(abs_path, root) -> bool` — realpath + `os.path.commonpath`
  containment (no string-prefix matching); root `/` works; escaping
  symlink targets are detected.
- `is_root_relative(path) -> bool` — `True` iff the path starts with `/`.
- `join_paths(*parts) -> str` — `os.path.normpath(os.path.join(...))`.
- `ResolvedHeading(anchor, heading_path, line_number, exists, is_outside_root=False)` —
  status: `"ok"` / `"missing"` / `"outside-root"` (outside-root wins).

## resolver.py

The single authoritative link-resolution implementation (used by the CLI and
the public API):

- `resolve_link(url, source_abs_path, scan_root, allow_markdown_fallback=True)
  -> ResolvedTarget` —
  `url` may be empty or anchor-only or external; otherwise resolved against
  the source file's directory (relative URLs) or the containing scan root
  (root-relative `/x`); percent-decoding happens in `normalize_link_path`;
  `is_outside_root` is set when realpath containment fails. Extensionless
  targets missing on disk fall back to `<path>.md` then `<path>.markdown`
  (Obsidian-style; exact target wins, suffixed targets are never extended,
  only regular files qualify as candidates). Pass
  `allow_markdown_fallback=False` for image links so a missing extensionless
  image stays broken even when a same-basename Markdown document exists.
- `ResolvedTarget(kind, resolved_rel, abs_path, fragment, query, is_outside_root)` —
  `kind` is `"anchor"` / `"external"` / `"file"`.
- `normalize_link_path(url) -> (local_path, fragment, query_string)` — percent-decoded.
- `is_external_url(url) -> bool` — `http://`, `https://`, `mailto:`, `tel:`,
  `ftp://`, and protocol-relative `//`; empty/anchor-only are NOT external.
- `url_unescape(url) -> str` — `urllib.parse.unquote` (errors='replace').

## output_formatter.py

- `format_issue(issue, explain=False) -> dict` — canonical shape:
  `{type, file, line, message, url, anchor}`; the optional `reason` key is
  included only when `explain=True` and the issue carries a reason.
- `format_results_json(issues, explain=False) -> str` — pretty JSON `{"issues": [...]}` (stdout stays valid JSON).
- `format_results_text(issues, explain=False) -> str` — human-readable lines.

## JSON Schema

The CLI JSON output shape is described by `schemas/issues.schema.json`
(draft 2020-12). Optional `reason` key appears under `--explain`.

## Example

```python
import os
import scanner, parser, resolver

root = os.path.abspath("docs")
index = scanner.discover_markdown_files(root)
for rel in index:
    abs_path = os.path.abspath(os.path.join(root, rel))
    with open(abs_path, encoding="utf-8") as f:
        content = f.read()
    for link in parser.parse_links(content):
        if link.image:
            continue
        resolved = resolver.resolve_link(link.path, abs_path, root)
        print(link.line_number, link.text, resolved.resolved_rel,
              resolved.is_outside_root)
```
