# Architecture — Markdown Audit

## Overview

Markdown Audit is a flat, stdlib-only Python CLI + library. It discovers Markdown
files, parses links and headings, resolves link targets, and reports broken
links (and optionally missing heading anchors).

Data flow (CLI):

```
CLI args (main.py)
   │
   ├─ _collect_inputs()
   │     ├─ file args    → extension check, scanner.validate_markdown_file()
   │     │                 (same symlink policy as discovery; escape → error)
   │     └─ directory    → scanner.discover_markdown_files() → rel paths
   │     files are keyed by ABSOLUTE path (identity, never display path)
   │
   ├─ _assign_display_paths() — posix display relative to the containing
   │     scan root (longest containing root wins, regardless of arg order);
   │     collisions across roots → fall back to a CWD-relative/absolute path
   │
   ├─ per file: read content (strict utf-8; decode failure → exit 2)
   │     └─ parser.parse_headings() → heading_map[abs_path] = {anchors}
   │        heading-parse failure → exit 2 (never an empty map)
   │
   ├─ per file: _check_links_in_file()
   │     └─ parser.parse_links() → Link objects
   │        ref_state=UNDEFINED (undefined reference) → broken-link issue
   │        ref_state=EMPTY (valid empty destination) → not an issue
   │        else → resolver.resolve_link() →
   │          kind anchor/external → skip
   │          is_outside_root → outside-root-link issue
   │          missing target → broken-link issue
   │
   ├─ (optional, -a) _check_anchors_in_file()
   │     └─ non-image links with fragments; resolve target abs path;
   │        target markdown read lazily (content_cache) and looked up in
   │        heading_map (abs-path keyed — display paths are never used as keys,
   │        they collide across scan roots); read/parse failure of a target
   │        → exit 2 (never silent success)
   │
   ├─ issues.sort(key=(file, line, type))
   │
   ├─ summary (stderr in JSON mode) + output
   │     ├─ text → output_formatter.format_results_text()
   │     └─ json → output_formatter.format_results_json()  (stdout is valid JSON)
   │
   └─ exit 0 (clean) / 1 (issues) / 2 (error)
```

## Modules (flat, top-level imports)

### models.py
Frozen dataclasses + enums shared across the project:
- `ProblemType` — `BROKEN_LINK`, `OUTSIDE_ROOT_LINK`, `MISSING_HEADING`,
  `MISSING_QUERY_FRAGMENT`, `CIRCULAR_LINK`
- `Severity` — `ERROR`, `WARNING`
- `Location(path, line)`
- `Heading(text, level, anchors, lines, slug)` — `line_number` and `commonmark_id`
  properties; `slug` = raw normalized slug (pre-dedup); `commonmark_id` =
  first anchor
- `Link(path, text, image, line_number, ref_state)` — `ref_state` is
  `LinkRefState.OK` / `UNDEFINED` / `EMPTY`
- `Problem(problem_type, location, message, expected)`
- `AuditResult(path, problems, headings)` — `add_problem`, `has_problems`
- `ScanResult(path, results)` — `get_result`, `find_problems`, `has_problems`

### scanner.py
Recursive Markdown discovery.
- `discover_markdown_files(scan_root, extensions=None)` → `ScanIndex`
  - case-insensitive extension match (`.md`, `.markdown`, any case)
  - follows symlinks that stay inside root (realpath containment); skips symlinks that escape
  - skips broken symlinks and non-regular files (FIFOs, sockets, devices)
  - dedupes visited directories by realpath (loop protection)
  - collects access errors (`lstat`/`stat` failures) into `ScanIndex.errors`
  - regular files only; returns relative paths sorted case-insensitively
  - `ScanIndex.markdown_files`, `ScanIndex.total_files_discovered`, `ScanIndex.errors`
- `FileInfo(path, abs_path, is_dir, is_symlink_escape)`
- `validate_markdown_file(abs_path, root)` — same policy for explicit file args
- `get_absolute_path(base_dir, rel_path)` — base + rel → absolute, `None` on failure

### parser.py
Pure parsing (no I/O except strings).
- `sanitize_heading_anchor(text)` → `str` — CommonMark-style anchor: strip
  ATX hashes, lowercase, whitespace → hyphens, drop non-alphanumerics (keeps
  unicode word chars, `-`, `_`), collapse repeats, trim. Pure/no state.
- `parse_headings(markdown)` → `List[Heading]` — ATX headings (`#`–`######`,
  up to 3 leading spaces, tab-aware), skips fenced and indented code blocks
  (4+ leading columns, tab-aware), deduplicates anchors stateful: first →
  `anchor`, second → `anchor-2`, ... (numeric suffixes skipped on
  natural-name collisions)
- `parse_links(markdown)` → `List[Link]` — inline links and images
  (`![alt](url)`, `[text](url)`) plus reference-style links
  (`[text][ref]`, `[text][]`); resolves `[label]: url`
  definitions; skips fenced and indented code blocks; masks inline code spans
  (multiline spans supported, newlines preserved) and escaped Markdown syntax so escaped brackets/
  parens never start or end links; reference-definition lines are masked out
  of the inline matches; links with an undefined reference are returned with
  an empty `path` and `ref_state=UNDEFINED`
- `parse_markdown_content(markdown)` → `{headings, links, images}`
- `get_anchor_counts(headings)` → `{base_anchor: count}` (raw pre-dedup slugs, duplicates only)

### paths.py
Path containment helpers.
- `is_within_root(abs_path, root)` → `bool` — realpath + `os.path.commonpath`
  containment (no string-prefix matching); root `/` works
- `is_root_relative(path)` → `bool` — starts with `/`
- `join_paths(*parts)` → `str` — normpath(join(...))
- `ResolvedHeading(anchor, heading_path, line_number, exists, is_outside_root=False)` — `status` property: `ok` / `missing` / `outside-root`

### resolver.py
Link URL resolution — the single authoritative implementation.
- `resolve_link(url, source_abs_path, scan_root, allow_markdown_fallback=True)` → `ResolvedTarget(kind, resolved_rel, abs_path, fragment, query, is_outside_root)`
  - `kind` is `"anchor"` / `"external"` / `"file"`
  - anchor-only/empty → `anchor` (fragment percent-decoded)
  - external → `external`
  - root-relative `/x` → resolved against the scan root containing the file
  - relative → resolved against the source file's directory
  - extensionless targets missing on disk fall back to `<path>.md` then
    `<path>.markdown` (only regular files qualify); image links pass
    `allow_markdown_fallback=False` to opt out
  - `resolved_rel` is the scan-root-relative POSIX path; `is_outside_root`
    is a realpath-containment verdict (a filename like `..draft.md` is NOT an escape)
- `ResolvedTarget` — NamedTuple
- `normalize_link_path(url)` → `(local_path, fragment, query_string)` (percent-decoded)
- `is_external_url(url)` — http/https/mailto/tel/ftp; anchor-only/empty are NOT external
- `url_unescape` — `urllib.parse.unquote` (errors='replace')

### output_formatter.py
- `format_issue(issue, explain=False)` → canonical dict `{type, file, line, message, url, anchor}` (+ `reason` when `explain=True`)
- `format_results_json(issues, explain=False)` → `{"issues": [...]}` JSON string
- `format_results_text(issues, explain=False)` → lines like `file:line: BROKEN LINK: [url] -> msg`
