#!/usr/bin/env python3
"""Markdown audit CLI tool."""

from __future__ import annotations

import argparse
import os
import stat
import sys
from typing import Any, Dict, List, Optional, Tuple

import scanner
import parser as md_parser
import resolver
from models import LinkRefState
from output_formatter import format_results_text, format_results_json

# Single source of truth for the version: the root ``__init__.py`` (flat
# layout — the script's directory is on sys.path when this runs, so the root
# ``__init__`` module is importable). Do not re-declare it here.
from __init__ import __version__


def create_argument_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser."""
    p = argparse.ArgumentParser(
        prog='markdown-audit',
        description='Audit Markdown files for broken links and missing anchors.',
    )
    p.add_argument(
        'paths',
        nargs='+',
        help='Markdown file(s) and/or directory(ies) to scan (directories are scanned recursively)'
    )
    p.add_argument(
        '-f', '--format',
        choices=['text', 'json'],
        default='text',
        help='Output format: text (default) or json'
    )
    p.add_argument(
        '-V', '--version',
        action='version',
        version=f'markdown-audit {__version__}'
    )
    p.add_argument(
        '-q', '--quiet',
        action='store_true',
        help='Suppress non-essential output'
    )
    p.add_argument(
        '-a', '--check-anchors',
        action='store_true',
        help='Also check for missing heading anchors'
    )
    p.add_argument(
        '--explain',
        action='store_true',
        help='Print why each issue was flagged (extra reason field/line)'
    )
    return p


def _longest_containing_root(abs_path: str, roots: List[str]) -> Optional[str]:
    """Return the scan root that contains abs_path, preferring the longest.

    Works regardless of argument order; used both for explicit-file args and
    discovered files. A relative path like '..draft.md' is NOT an escape.
    """
    best: Optional[str] = None
    best_len = -1
    for root in roots:
        abs_root = os.path.abspath(root)
        try:
            rel = os.path.relpath(abs_path, abs_root)
        except ValueError:
            continue
        if rel == '.':
            continue  # abs_path IS the root (not expected for files; keep first-wins)
        # Component-aware containment: a filename like "..draft.md" is a
        # legitimate relative name, not an escape.
        if not os.path.isabs(rel) and not any(p == '..' for p in rel.split(os.sep)):
            length = len(abs_root)
            if length > best_len:
                best = abs_root
                best_len = length
    return best


def _display_path(abs_path: str, roots: List[str]) -> str:
    """POSIX-style display path relative to the containing root."""
    root = _longest_containing_root(abs_path, roots)
    if root is None:
        return abs_path
    rel = os.path.relpath(abs_path, root)
    return rel.replace(os.sep, '/')


def _collect_inputs(argv_paths: List[str]) -> Tuple[List[Tuple[str, str]], List[str], List[str]]:
    """Resolve CLI path arguments to ([abs_path, root] pairs, errors, all_roots).

    Per-file scan-root context is assigned here so the result does not depend
    on argument order: each file keeps the longest containing root.
    """
    files: List[Tuple[str, str]] = []
    errors: List[str] = []
    roots: List[str] = []

    seen_files: set = set()

    for path_input in argv_paths:
        abs_path = os.path.abspath(path_input)
        # Classify via lstat (never following symlinks). os.path.isfile /
        # os.path.isdir silently swallow genuine stat failures (e.g. a
        # PermissionError on the symlink target), which would misreport a
        # real error as "Not found".
        try:
            st = os.lstat(abs_path)
        except FileNotFoundError:
            errors.append(f"Not found: {path_input}")
            continue
        except OSError as e:
            errors.append(f"cannot stat {path_input}: {e}")
            continue
        if stat.S_ISLNK(st.st_mode):
            # Resolve the target: a missing target is "not found", any other
            # stat failure is a real error and must be reported as such.
            try:
                st = os.stat(abs_path)
            except OSError as e:
                if scanner.is_broken_symlink_error(e):
                    errors.append(f"Not found: {path_input}")
                else:
                    errors.append(f"cannot stat symlink target {path_input}: {e}")
                continue
        if stat.S_ISDIR(st.st_mode):
            if abs_path not in roots:
                roots.append(abs_path)
            index = scanner.discover_markdown_files(abs_path, ['.md', '.markdown'])
            errors.extend(index.errors)
            for rel in index.markdown_files:
                fa = os.path.abspath(os.path.join(abs_path, rel))
                if fa not in seen_files:
                    seen_files.add(fa)
                    files.append((fa, abs_path))
        elif stat.S_ISREG(st.st_mode):
            if not abs_path.lower().endswith(('.md', '.markdown')):
                errors.append(f"Not a Markdown file: {path_input}")
                continue
            root = os.path.dirname(abs_path)
            validated, err = scanner.validate_markdown_file(abs_path, root)
            if err:
                errors.append(err)
                continue
            if validated not in seen_files:
                seen_files.add(validated)
                files.append((validated, root))
                roots.append(root)
        else:
            errors.append(f"Not found: {path_input}")

    return files, errors, roots


def _assign_display_paths(
    files: List[Tuple[str, str]], roots: List[str]
) -> Dict[str, str]:
    """Assign a display path to each file, disambiguating collisions.

    Primary display is the path relative to its containing scan root. If two
    different files would show the same display string (identical relative
    names under different roots), those files fall back to a CWD-relative
    (eventually absolute) display which is unique.
    """
    # First pass: rel-to-root
    rel_display: Dict[str, str] = {}
    for abs_path, _root in files:
        rel_display[abs_path] = _display_path(abs_path, roots)

    display_count: Dict[str, int] = {}
    for d in rel_display.values():
        display_count[d] = display_count.get(d, 0) + 1

    out: Dict[str, str] = {}
    cwd = os.getcwd()
    for abs_path, _root in files:
        d = rel_display[abs_path]
        if display_count[d] > 1:
            try:
                alt = os.path.relpath(abs_path, cwd)
                # Component-aware: "..draft.md" is a legit relative name,
                # only a leading ".." component is an escape.
                if not os.path.isabs(alt) and not any(p == '..' for p in alt.split(os.sep)):
                    d = alt.replace(os.sep, '/')
                else:
                    d = abs_path
            except ValueError:
                d = abs_path
        out[abs_path] = d
    return out


def _check_links_in_file(
    content: str,
    abs_path: str,
    root: str,
    display: str,
) -> List[Dict[str, Any]]:
    issues: List[Dict[str, Any]] = []

    for link in md_parser.parse_links(content):
        url = link.path
        if not url:
            if link.ref_state == LinkRefState.UNDEFINED:
                flat = ' '.join(link.text.split())
                if flat:
                    issues.append({
                        'type': 'broken-link',
                        'file': display,
                        'line': link.line_number,
                        'url': '',
                        'text': flat,
                        'message': f"Reference definition not found: [{flat}]",
                        'reason': 'reference definition not found',
                    })
            # EMPTY (valid empty destination like [text]()) — not an error
            continue

        # Images never use the Obsidian-style .md/.markdown fallback:
        # a missing extensionless image must stay broken even when a
        # same-basename Markdown document exists.
        target = resolver.resolve_link(url, abs_path, root,
                                       allow_markdown_fallback=not link.image)
        if target.kind in ("anchor", "external"):
            continue

        if target.is_outside_root:
            issues.append({
                'type': 'outside-root-link',
                'file': display,
                'line': link.line_number,
                'url': url,
                'text': link.text,
                'message': f"Target is outside the scan root: {target.resolved_rel}",
                'reason': 'target escapes the containing scan root',
            })
            continue

        # Image links accept only regular files; ordinary Markdown links
        # may legitimately point to directories as well.
        if not (os.path.isfile(target.abs_path)
                or (os.path.isdir(target.abs_path) and not link.image)):
            issues.append({
                'type': 'broken-link',
                'file': display,
                'line': link.line_number,
                'url': url,
                'text': link.text,
                'message': f"Target does not exist: {target.resolved_rel}",
                'reason': 'target file missing on disk',
            })
    return issues


def _check_anchors_in_file(
    content: str,
    abs_path: str,
    root: str,
    display: str,
    heading_map: Dict[str, set],
    content_cache: Dict[str, str],
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Check heading anchors for non-image links.

    Returns (issues, errors). Genuine read/parse failures are returned as
    errors for the caller to report (exit 2), never silently skipped.
    """
    issues: List[Dict[str, Any]] = []
    errors: List[str] = []

    for link in md_parser.parse_links(content):
        if link.image:
            continue
        url = link.path
        if not url or '#' not in url:
            continue

        target = resolver.resolve_link(url, abs_path, root)
        if target.kind in ("anchor", "external"):
            if target.kind == "anchor" and target.fragment:
                target_abs = abs_path
            elif target.kind == "anchor":
                continue
            else:
                continue
        else:
            if target.is_outside_root:
                continue  # already reported as outside-root link
            target_abs = target.abs_path
            if not (os.path.isfile(target_abs) and target_abs.lower().endswith(('.md', '.markdown'))):
                continue  # already reported as broken-link; not a markdown target

        fragment = target.fragment
        if not fragment:
            continue

        if target_abs not in content_cache:
            try:
                with open(target_abs, 'r', encoding='utf-8') as f:
                    content_cache[target_abs] = f.read()
            except (OSError, UnicodeDecodeError) as e:
                errors.append(f"{display}: cannot read anchor target {target_abs}: {e}")
                continue

        if target_abs not in heading_map:
            try:
                heading_map[target_abs] = {h.commonmark_id for h in md_parser.parse_headings(content_cache[target_abs]) if h.commonmark_id}
            except Exception as e:
                errors.append(f"{display}: cannot parse anchor target {target_abs}: {e}")
                heading_map[target_abs] = set()

        if fragment not in heading_map[target_abs]:
            issues.append({
                'type': 'missing-anchor',
                'file': display,
                'line': link.line_number,
                'url': url,
                'anchor': fragment,
                'text': link.text,
                'message': f"Anchor '{fragment}' not found in target",
                'reason': f"anchor '{fragment}' not found in target markdown file",
            })

    return issues, errors


def main() -> int:
    parser = create_argument_parser()
    args = parser.parse_args()

    files, collect_errors, roots = _collect_inputs(args.paths)

    if collect_errors:
        if not args.quiet:
            for e in collect_errors:
                print(f"Error: {e}", file=sys.stderr)
        return 2

    if not args.quiet and args.format != 'json':
        print(f"Scanning {len(files)} markdown file(s)")

    # Per-file scan-root context: longest containing root wins
    # Context is derived from the roots list at display/resolution time.
    display_map = _assign_display_paths(files, roots)

    # Build heading map / content cache keyed by ABSOLUTE path (display paths
    # can collide across scan roots, so they are never used as dict keys)
    file_contents: Dict[str, str] = {}
    heading_map: Dict[str, set] = {}
    content_errors: List[str] = []

    for abs_path, _root in files:
        try:
            with open(abs_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except (OSError, UnicodeDecodeError) as e:
            content_errors.append(f"{display_map[abs_path]}: {e}")
            continue
        file_contents[abs_path] = content
        root = _longest_containing_root(abs_path, roots)
        try:
            heading_map[abs_path] = {h.commonmark_id for h in md_parser.parse_headings(content) if h.commonmark_id}
        except Exception as e:
            content_errors.append(f"{display_map[abs_path]}: cannot parse headings: {e}")
            continue
    if content_errors:
        if not args.quiet:
            for e in content_errors:
                print(f"Error: {e}", file=sys.stderr)
        return 2

    # Check each file
    issues: List[Dict[str, Any]] = []
    validation_errors: List[str] = []
    anchor_content_cache: Dict[str, str] = {}

    for abs_path, _root in files:
        content = file_contents.get(abs_path)
        if content is None:
            continue
        root = _longest_containing_root(abs_path, roots)
        if root is None:
            validation_errors.append(f"{display_map[abs_path]}: no containing scan root")
            continue
        display = display_map[abs_path]
        issues.extend(_check_links_in_file(content, abs_path, root, display))
        if args.check_anchors:
            anchor_issues, anchor_errors = _check_anchors_in_file(
                content, abs_path, root, display, heading_map, anchor_content_cache
            )
            issues.extend(anchor_issues)
            validation_errors.extend(anchor_errors)

    if validation_errors:
        if not args.quiet:
            for e in validation_errors:
                print(f"Error: {e}", file=sys.stderr)
        return 2

    # Sort issues deterministically
    issues.sort(key=lambda i: (i['file'], i.get('line', 0), i.get('type', '')))

    # Summary
    broken_count = len([i for i in issues if i['type'] == 'broken-link'])
    anchor_count = len([i for i in issues if i['type'] == 'missing-anchor'])
    outside_count = len([i for i in issues if i['type'] == 'outside-root-link'])

    if not args.quiet:
        summary = f"Checked {len(file_contents)} file(s)\nBroken links: {broken_count}"
        if outside_count:
            summary += f"\nOutside-root links: {outside_count}"
        if args.check_anchors:
            summary += f"\nMissing anchors: {anchor_count}"
        if args.format == 'json':
            print(summary, file=sys.stderr)
        else:
            print()
            print(summary)

    # Output (quiet mode suppresses everything; exit code still signals result)
    if args.quiet:
        pass
    elif args.format == 'json':
        print(format_results_json(issues, explain=args.explain))
    else:
        text = format_results_text(issues, explain=args.explain)
        if issues:
            print(text)
        else:
            print("Markdown audit complete. No broken links found.")

    return 1 if issues else 0


if __name__ == '__main__':
    sys.exit(main())
