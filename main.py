#!/usr/bin/env python3
"""Markdown audit CLI tool entry point."""

from __future__ import annotations

import argparse
import os
import sys
import json
from typing import List, Dict, Any

# Direct imports (not relative)
import scanner
import paths
import parser

# Export models for test compatibility
from models import Header, Link


def create_argument_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser."""
    parser = argparse.ArgumentParser(
        prog='markdown-audit',
        description='Audit markdown files for broken links and missing anchors.',
        epilog='Use "-h, --help" to show this help message.'
    )
    
    parser.add_argument(
        'directory',
        help='Directory to scan recursively for Markdown files'
    )
    
    parser.add_argument(
        '-f', '--format',
        choices=['pretty', 'json'],
        default='pretty',
        help='Output format: pretty (default) or json'
    )
    
    parser.add_argument(
        '-V', '--version',
        action='store_true',
        help='Print version and exit'
    )
    
    parser.add_argument(
        '-q', '--quiet',
        action='store_true',
        help='Suppress output except for errors'
    )
    
    parser.add_argument(
        '-a', '--check-anchors',
        action='store_true',
        help='Also check for missing heading anchors'
    )
    
    return parser


def get_all_headings(content: str, relative_path: str) -> List[Dict[str, Any]]:
    """Get all headings in a markdown file.
    
    Args:
        content: Raw markdown string
        relative_path: Path within the project (for error reporting)
        
    Returns:
        List of {anchor, text, line} dicts
    """
    parsed = parser.parse_markdown_content_v2(content.rstrip('\n'), relative_path=relative_path)
    headings = parsed.get('headings', [])
    return sorted(headings, key=lambda h: h['line'])


def check_links_in_file(
    content: str,
    relative_path: str,
    scan_root: str
) -> List[Dict[str, Any]]:
    """Check all links in a markdown file for resolution status.
    
    Args:
        content: Raw markdown string
        relative_path: Path within the project (not absolute)
        scan_root: Absolute root directory being scanned
        
    Returns:
        List of issue dicts for broken/reserved links
    """
    issues = []
    
    # Parse content to get link info
    parsed = parser.parse_markdown_content_v2(content, relative_path=relative_path)
    
    for link in parsed.get('links', []):
        rel_url = link.url
        
        # Handle special cases - skip internal links and absolute URLs
        if not rel_url or rel_url.startswith('#') or rel_url.startswith('/') or '://' in rel_url:
            continue
        
        # Resolve the link
        resolved = paths.resolve_link(rel_url, scan_root, from_file=relative_path)
        
        # Track broken-only issues (external and reserved links are fine, missing files are problems)
        if not resolved.exists:
            line_num = getattr(link, 'line_number', getattr(link, 'pos', 1))
            issues.append({
                'type': 'broken-link',
                'file': relative_path,
                'text': link.text or '',
                'url': rel_url,
                'line': line_num
            })
    
    return issues


def check_anchors_in_file(
    content: str,
    relative_path: str,
    scan_root: str
) -> List[Dict[str, Any]]:
    """Check all headings in a markdown file for anchor validity.
    
    Args:
        content: Raw markdown string
        relative_path: Path within the project
        scan_root: Absolute root directory
        
    Returns:
        List of issue dicts for missing anchors
    """
    issues = []
    
    # Get all heading anchors in this file
    headings_list = get_all_headings(content, relative_path)
    if not headings_list:
        return issues
    
    # Build set of actual heading anchors in this file
    actual_anchors = {h['anchor'] for h in headings_list}
    
    # Check each heading's anchor is consistent (handles duplicate headings differently)
    seen_anchors = {}  # For tracking duplicates
    for heading in headings_list:
        base_anchor = sanitize_heading_anchor(heading['text'].strip()) if isinstance(heading, dict) else ""
        
        # Skip empty anchors
        if not base_anchor:
            continue
        
        # Check for anchor issues
        actual = actual_anchors.intersection({base_anchor})
        if actual and base_anchor not in actual:
            issues.append({
                'type': 'missing-anchor',
                'file': relative_path,
                'text': heading['text'] if isinstance(heading, dict) else str(heading),
                'anchor': base_anchor,
                'line': heading['line'] if isinstance(heading, dict) else 1
            })
    
    return issues


def format_results(issues: List[Dict[str, Any]], output_format: str) -> str:
    """Format issues for output."""
    if output_format == 'json':
        return json.dumps({
            'errors': sorted(issues, key=lambda x: (x['file'], x.get('line', 0), x.get('type', '')))
        }, indent=2)
    
    # Pretty format for text output
    lines = []
    for issue in sorted(issues, key=lambda i: (i['file'], i.get('line', 0), i.get('type', ''))):
        if issue.get('type') == 'broken-link':
            line_str = f"{issue['file']}:{issue['line']}: {issue['text']}\n  {issue['url']} -> [NOT FOUND]\n"
        else:
            line_str = f"{issue['file']}:{issue['line']}: heading \"{issue['text']}\" -> anchor \"{issue['anchor']}\" -> [MISSING ANCHOR]\n"
        
        lines.append(line_str)
    
    return ''.join(lines)


def main():
    """Main entry point for CLI."""
    parser = create_argument_parser()
    
    try:
        args = parser.parse_args()
    except SystemExit as e:
        return e.code if e.code is not None else 1
    
    # Handle --version
    if args.version:
        from . import __version__
        print(f'markdown-audit {__version__}')
        return 0
    
    # Validate directory exists
    scan_root = os.path.abspath(args.directory)
    
    try:
        if not os.path.isdir(scan_root):
            parser.error(f"Directory does not exist: {args.directory}")
    except Exception as e:
        print(f"Error accessing directory: {e}", file=sys.stderr)
        return 1
    
    # Find all markdown files
    if not args.quiet:
        print(f"Scanning directory: {scan_root}")
    
    try:
        scanner_result = discover_markdown_files(scan_root, ['.md', '.markdown'])
        
    except Exception as e:
        print(f"Error scanning directory: {e}", file=sys.stderr)
        return 1
    
    # Report initial scan results
    if not args.quiet and any(scanner_result.markdown_files):
        print(f"Found {scanner_result.total_files_discovered} markdown file(s)")
    
    print()  # Empty line separating from next section
    
    # Check each file for issues
    issues_found: List[Dict] = []
    total_checked: int = 0
    
    for relative_path in scanner_result.markdown_files:
        abs_file_path = os.path.join(scan_root, relative_path)
        
        try:
            with open(abs_file_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
                
        except Exception as e:
            if not args.quiet:
                print(f"  Skipped (error reading): {relative_path}", end='')
            continue
        
        total_checked += 1
        
        # Check links in this file
        link_issues = check_links_in_file(content, relative_path, scan_root)
        
        # Check anchors if --check-anchors is enabled
        if args.check_anchors:
            anchor_issues = check_anchors_in_file(content, relative_path, scan_root)
            issues_found.extend(anchor_issues)
        
        issues_found.extend(link_issues)
    
    # Report summary if not quiet
    if not args.quiet:
        print(f"Checked {total_checked} file(s)")
        
        broken_count = len([i for i in issues_found if i['type'] == 'broken-link'])
        missing_anchor_count = len([i for i in issues_found if i['type'] == 'missing-anchor'])
        
        print(f"Broken links: {broken_count}")
        if args.check_anchors:
            print(f"Missing heading anchors: {missing_anchor_count}")
    
    # Output results using formatter
    output_data = format_results(issues_found, args.format)
    
    if args.quiet:
        pass  # Quiet mode: no output except errors
    else:
        if issues_found and len(issues_found) > 256: 
            print(output_data)
        elif not issues_found:
            print("Markdown audit complete. No broken links found.", file=sys.stderr)
        else:
            print(output_data, end='')
        
    # Return error code for issues
    if issues_found:
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
