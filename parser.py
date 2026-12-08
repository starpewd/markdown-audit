"""Markdown parsing for links and headings.

Supported subset (not full CommonMark):
- ATX headings (1-6 hashes, <=3 leading spaces)
- Inline links `[text](url)`, images `![alt](url)`
- Reference-style links `[text][ref]`, collapsed `[text][]`, full `[text][ref]`
- Reference definitions `[label]: url`
- Fenced code blocks (``` or ~~~, 3+ delimiters) and indented code blocks
  (4+ leading spaces / tabs) are excluded from parsing
- Inline code spans (backtick runs, may span multiple lines; the closing run
  must match the opening run exactly and not be part of a longer run) are
  excluded. Spans cannot open inside fenced code blocks and their closer
  search stops at fence boundaries; backslashes are literal inside code
  spans (escapes do not apply there)
- Escaped punctuation (`\\[`, `\\]`, `\\(`, `\\)`, etc.) is not treated as
  link syntax; escaped characters are restored in parsed Link text/paths
"""

from __future__ import annotations
import re
from typing import List, Dict, Optional

from models import Heading, Link, LinkRefState


def sanitize_heading_anchor(text: str) -> str:
    """
    Create a CommonMark-style heading anchor identifier from heading text.

    Steps:
      1. Strip leading ATX hashes (if any) and trailing hash/space markers
      2. Drop any trailing reference/code markup
      3. Lowercase
      4. Replace whitespace runs with hyphens and remove non-alphanumerics
    """
    if not text:
        return ""
    # Strip leading hashes (ATX marker)
    result = re.sub(r'^#+\s*', '', text.strip())
    # Strip trailing closing hashes
    result = re.sub(r'\s*#+\s*$', '', result)
    # Remove inline code backticks and other markup-ish characters
    result = result.replace('`', '')
    # Convert to lowercase
    result = result.lower()
    # Replace whitespace runs with hyphens
    result = re.sub(r'\s+', '-', result)
    # Keep only alphanumerics, hyphens and underscores (CommonMark keeps unicode alnum)
    result = re.sub(r'[^\w\-]', '', result, flags=re.UNICODE)
    # Collapse repeated hyphens and trim
    result = re.sub(r'-{2,}', '-', result).strip('-')
    return result


def _ref_label_key(label: str) -> str:
    """Normalize a reference label for lookup (case-insensitive, whitespace-collapsed)."""
    return re.sub(r'\s+', ' ', label.strip()).lower()


_FENCE_OPEN = re.compile(r'^ {0,3}(`{3,}|~{3,})')
# ASCII punctuation that can be escaped with a backslash (mirrors the
# CommonMark escapable set; kept in sync with the fused masking pass).
_ESCAPABLE = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_ATX_RE = re.compile(r'^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$')


def _expanded_indent(line: str) -> int:
    """Count leading indentation columns; tabs advance to the next multiple of 4."""
    cols = 0
    for ch in line:
        if ch == ' ':
            cols += 1
        elif ch == '\t':
            cols = (cols // 4 + 1) * 4
        else:
            break
    return cols


def _fence_lines(markdown: str) -> List[bool]:
    """Return per-line flags marking lines inside (or on) fenced code blocks.

    A closing fence matches the opening marker char, is at least as long, and
    is followed only by whitespace.
    """
    per_line: List[bool] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in markdown.split('\n'):
        match = _FENCE_OPEN.match(line)
        if in_fence:
            if match and match.group(1)[0] == fence_char and len(match.group(1)) >= fence_len:
                rest = line[match.end():].strip()
                if not rest:
                    in_fence = False
                    per_line.append(True)
                    continue
            per_line.append(True)
            continue
        if match:
            fence_char = match.group(1)[0]
            fence_len = len(match.group(1))
            in_fence = True
            per_line.append(True)
            continue
        per_line.append(False)

    return per_line


def _fence_char_flags(text: str) -> List[bool]:
    """Per-character fence flags aligned with ``text``.

    Every character of a fenced line is flagged, including that line's
    trailing newline (which inherits the line's flag). The empty trailing
    segment produced by ``split('\\n')`` contributes no characters, so
    ``len(_fence_char_flags(text)) == len(text)``.
    """
    segments = text.split('\n')
    fenced = _fence_lines(text)
    flags: List[bool] = []
    for idx, (line, is_fenced) in enumerate(zip(segments, fenced)):
        count = len(line) + (1 if idx < len(segments) - 1 else 0)
        flags.extend([is_fenced] * count)
    return flags


_MASK_PLACEHOLDER = '\x01\x02'


def _find_code_span_closer(
    text: str, fence_prefix: List[int], start: int, run_len: int
) -> int:
    """Find the start of a code-span closing run after an opening run.

    ``start`` is the position just past the opening backtick run. Jumps
    between backtick runs with ``str.find``; a run whose full length equals
    ``run_len`` is a valid closer, longer or shorter runs are skipped
    wholesale. Backslashes are literal here (escapes do not apply inside
    code spans). Returns -1 when no valid closer exists: the search stops
    at the first fence-flagged character (a span cannot close inside a
    fenced code block) or at the end of ``text``. ``fence_prefix`` is the
    prefix-count array of the per-character fence flags, i.e.
    ``fence_prefix[i]`` counts fence-flagged characters in ``text[:i]``.
    """
    n = len(text)
    fence_at_start = fence_prefix[start]
    i = start
    while True:
        pos = text.find('`', i)
        if pos == -1:
            return -1
        # Abort if any fence-flagged character precedes (or is) this run.
        if fence_prefix[pos + 1] > fence_at_start:
            return -1
        j = pos
        while j < n and text[j] == '`':
            j += 1
        if j - pos == run_len:
            return pos
        i = j


def _mask_code_spans_and_escapes(text: str):
    """Mask escaped punctuation and inline code spans in one left-to-right pass.

    Replaces ``\\X`` (X = ASCII punctuation) with a length-preserving
    placeholder (``\x01\x02``) so match positions still correspond to the
    original text, and replaces inline code spans with spaces
    (interior newlines preserved, so line numbers stay intact). Returns
    ``(masked, restores)`` where ``restores`` maps placeholder start
    positions (in the masked text) to the escaped character.

    Code spans may contain newlines; the closing run must match the opening
    run exactly and not be part of a longer run. Two properties differ from
    a two-step "mask escapes, then mask spans" pipeline:

    - Characters on fenced code-block lines never participate in code-span
      masking: a span cannot open inside a fence, and a closer search stops
      at the first fence-flagged character. (Escapes inside fenced lines are
      still masked, exactly as before.)
    - A backslash before a backtick does not suppress that backtick as a
      span closer: escapes do not apply inside code spans (CommonMark).
    """
    fence_flags = _fence_char_flags(text)
    n = len(text)
    fence_prefix = [0] * (n + 1)
    for idx, flagged in enumerate(fence_flags, start=1):
        fence_prefix[idx] = fence_prefix[idx - 1] + (1 if flagged else 0)

    out: List[str] = []
    restores: Dict[int, str] = {}
    i = 0
    while i < n:
        ch = text[i]
        if ch == '\\' and i + 1 < n and text[i + 1] in _ESCAPABLE:
            restores[i] = text[i + 1]
            out.append(_MASK_PLACEHOLDER)
            i += 2
            continue
        if ch == '`' and not fence_flags[i]:
            j = i
            while j < n and text[j] == '`':
                j += 1
            run_len = j - i
            closer = _find_code_span_closer(text, fence_prefix, j, run_len)
            if closer == -1:
                # No valid closing run: the opening run is plain text
                out.append(text[i:j])
                i = j
                continue
            out.append(''.join(
                '\n' if c == '\n' else ' ' for c in text[i:closer + run_len]
            ))
            i = closer + run_len
            continue
        out.append(ch)
        i += 1
    return ''.join(out), restores


def _restore_escapes(raw, abs_start, restores):
    """Unmask placeholders back to the original escaped characters."""
    out = []
    i = 0
    n = len(raw)
    while i < n:
        if raw[i] == '\x01' and i + 1 < n and raw[i + 1] == '\x02':
            X = restores.get(abs_start + i)
            out.append(X if X is not None else raw[i:i + 2])
            i += 2
        else:
            out.append(raw[i])
            i += 1
    return ''.join(out)


def _is_indented_code_line(line: str) -> bool:
    """A line is indented code if it has 4+ leading spaces or a leading tab."""
    return _expanded_indent(line) >= 4


def _split_inline_url(raw: str) -> str:
    """Extract the URL from an inline link target, stripping an optional title."""
    raw = raw.strip()
    if raw.startswith('<') and '>' in raw:
        return raw[1:raw.index('>')].strip()
    # Inside parens, a title ("..." or '...') follows the URL separated by whitespace
    return raw.split(' ', 1)[0].strip()


def _iter_reference_definitions(
    masked_lines: List[str],
    per_line_in_fence: List[bool],
    restores: Optional[Dict[int, str]] = None,
    line_offsets: Optional[List[int]] = None,
) -> Dict[str, str]:
    """Extract reference definitions ([label]: url) from non-fenced lines.

    ``restores``/``line_offsets``: when provided, escaped characters in the
    label and target are restored with the same position bookkeeping used by
    the inline-link path. ``line_offsets[i]`` is the absolute position of
    ``masked_lines[i]`` within the (escape-masked) full document.
    """
    defs: Dict[str, str] = {}
    for i, line in enumerate(masked_lines):
        if per_line_in_fence[i]:
            continue
        if _is_indented_code_line(line):
            continue
        m = re.match(r'^\s{0,3}\[([^\]]+)\]:\s*(\S+)', line)
        if not m:
            continue
        abs_start = line_offsets[i] if line_offsets else 0
        if restores is not None:
            label_raw = _restore_escapes(m.group(1), abs_start + m.start(1), restores)
            target_raw = _restore_escapes(m.group(2), abs_start + m.start(2), restores)
        else:
            label_raw = m.group(1)
            target_raw = m.group(2)
        label = _ref_label_key(label_raw)
        target = target_raw.strip()
        # Handle <url> wrapped targets
        if target.startswith('<') and '>' in target:
            target = target[1:target.index('>')].strip()
        if label and target and label not in defs:
            defs[label] = target
    return defs


def parse_links(markdown: str) -> List[Link]:
    """Parse Markdown content and extract inline links, reference links (incl. images).

    Args:
        markdown: The Markdown content to parse.

    Returns:
        A list of Link objects:
        - Links with an undefined reference definition are returned with an
          empty ``path`` and ``ref_state=UNDEFINED``.
        - Links with an explicitly empty inline destination (``[text]()``) are
          returned with an empty ``path`` and ``ref_state=EMPTY``.
        - All other links have ``ref_state=OK``.

    Notes:
        - Only explicit/collapsed reference links (``[text][ref]``/``[text][]``)
          and inline links (``[text](url)``) are recognized. Plain bracket groups
          like ``[TODO]`` or ``array[index]`` are NOT treated as links.
        - Fenced code blocks, indented code blocks and inline code spans are
          excluded from parsing.
        - Escaped punctuation (e.g. ``\\[not a link]``) is not treated as link
          syntax.
    """
    links: List[Link] = []
    if not markdown:
        return links

    lines = markdown.split('\n')
    per_line = _fence_lines(markdown)

    # Mask escaped punctuation and inline code spans in one fused pass
    # (length- and newline-preserving, so line numbers stay stable). Fence
    # boundaries stop code-span masking; see _mask_code_spans_and_escapes.
    masked, restores = _mask_code_spans_and_escapes(markdown)

    # Reference definitions come from the code-span-masked text (chars are
    # space-for-space otherwise); fences, indented blocks and inline code
    # spans are excluded.
    masked_lines = masked.split('\n')
    line_offsets: List[int] = []
    pos = 0
    for line in masked_lines:
        line_offsets.append(pos)
        pos += len(line) + 1  # +1 for the newline
    ref_defs = _iter_reference_definitions(masked_lines, per_line, restores, line_offsets)

    # Mask out reference-definition lines so they are not treated as shortcut links
    for i, line in enumerate(masked_lines):
        if per_line[i]:
            continue
        if _is_indented_code_line(line):
            continue
        if re.match(r'^\s{0,3}\[[^\]]+\]:\s*\S+', line):
            masked_lines[i] = ' ' * len(line)
    masked = '\n'.join(masked_lines)

    # Plain brackets with no trailing (...) or [...] are NOT links.
    # Text may contain one level of nested brackets (e.g. "[a [b] c]").
    pattern = re.compile(
        r'(!?)\[((?:[^\]\[]|\[[^\]\[]*\])*)\]'
        r'(?:\(((?:[^()]|\([^()]*\))*)\)|\[([^\]]*)\])'
    )

    for match in pattern.finditer(masked):
        line_no = masked.count('\n', 0, match.start()) + 1
        if line_no < 1 or line_no > len(per_line):
            continue
        if per_line[line_no - 1]:
            continue
        # Indentation is judged from the ORIGINAL line: masking preserves
        # length but replaces spans with spaces, which could otherwise
        # fabricate 4+ leading columns on a line that is not indented code.
        if _is_indented_code_line(lines[line_no - 1]):
            continue

        is_image = match.group(1) == '!'
        link_text = _restore_escapes(match.group(2), match.start(2), restores).strip()
        inline_url = match.group(3)
        ref_label = match.group(4)

        ref_state = LinkRefState.OK
        if inline_url is not None:
            raw_url = _restore_escapes(inline_url, match.start(3), restores)
            url = _split_inline_url(raw_url)
            if not url:
                ref_state = LinkRefState.EMPTY
        else:
            # Collapsed reference: [] is equivalent to [text][text].
            if ref_label:
                ref_label = _restore_escapes(ref_label, match.start(4), restores)
            key = _ref_label_key(ref_label.strip() if ref_label and ref_label.strip() else link_text)
            url = ref_defs.get(key, '')
            if not url:
                ref_state = LinkRefState.UNDEFINED

        links.append(Link(
            path=url,
            text=link_text,
            image=is_image,
            line_number=line_no,
            ref_state=ref_state,
        ))

    return links


def parse_headings(markdown: str) -> List[Heading]:
    """
    Parse all ATX headings from Markdown content.

    Anchors are globally unique within the document: the first occurrence
    keeps the base anchor, later duplicates get ``-2``, ``-3``, ... and any
    candidate already taken (e.g. a natural ``installation-99``) is avoided.

    Indented lines (4+ leading columns) are treated as code, not headings.

    Args:
        markdown: Raw Markdown string

    Returns:
        List of Heading objects, sorted by line number ascending.
    """
    per_line = _fence_lines(markdown)

    # Pass 1: collect heading entries and the set of natural slugs (slugs
    # the headings would get without any deduplication). Generated duplicate
    # IDs must never collide with a later heading's natural slug (e.g. two
    # "# Section" headings followed by a "# Section-2" heading must not both
    # produce "section-2").
    natural_slugs: set = set()
    entries = []

    for line_num, line in enumerate(markdown.split('\n'), start=1):
        if per_line[line_num - 1]:
            continue
        if _is_indented_code_line(line):
            continue

        match = _ATX_RE.match(line)
        if not match:
            continue

        level = len(match.group(1))
        text = match.group(2) or ""
        text = text.strip()

        # Strip trailing closing hashes (e.g. "## Title ##")
        text = re.sub(r'\s*#+\s*$', '', text).strip()

        raw_slug = sanitize_heading_anchor(text)
        if raw_slug:
            natural_slugs.add(raw_slug)
        entries.append((line_num, level, text, raw_slug))

    # Pass 2: deduplicate. First occurrences always keep their base anchor,
    # even when the base looks like a generated suffix. Later duplicates
    # generate "<base>-<n>" (n >= 2) candidates, skipping anchors already
    # used and natural slugs reserved by later headings.
    headings: List[Heading] = []
    used_anchors: set = set()

    for line_num, level, text, raw_slug in entries:
        anchor = ""
        if raw_slug:
            if raw_slug not in used_anchors:
                anchor = raw_slug
            else:
                counter = 1
                while True:
                    counter += 1
                    candidate = f"{raw_slug}-{counter}"
                    if (candidate not in used_anchors
                            and candidate not in natural_slugs):
                        anchor = candidate
                        break
            used_anchors.add(anchor)

        headings.append(Heading(
            text=text,
            level=level,
            anchors=[anchor] if anchor else [],
            lines=[line_num],
            slug=raw_slug,
        ))

    return sorted(headings, key=lambda h: h.line_number)


def parse_markdown_content(markdown: str) -> Dict:
    """Parse Markdown content into structured data.

    Returns:
        Dict with 'headings', 'links', 'images' keys.
    """
    headings = parse_headings(markdown)
    links = parse_links(markdown)
    images = [l for l in links if l.image]

    return {
        "headings": headings,
        "links": links,
        "images": images,
    }


def get_anchor_counts(headings: List[Heading]) -> Dict[str, int]:
    """Count each raw (pre-dedup) slug in `headings`. Returns only duplicates.

    Counts come from the original normalized slugs, not the final unique anchor
    ids, so repeated headings remain detectable.
    """
    counts: Dict[str, int] = {}
    for h in headings:
        slug = h.slug
        if not slug:
            continue
        counts[slug] = counts.get(slug, 0) + 1
    return {k: v for k, v in counts.items() if v > 1}
