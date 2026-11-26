"""Output formatting for markdown audit reports."""

import json
from typing import List, Dict, Any


def format_text_report(file_results: Dict[str, Any]) -> str:
    """Format a single file's audit results as text."""
    lines = []
    
    source_path = file_results.get('_source_path', 'unknown')
    problems = file_results.get('problems', [])
    
    lines.append(f"\n{source_path}")
    lines.append("-" * 60)
    
    if not problems:
        lines.append("✓ No problems found")
        return "\n".join(lines)
    
    # Group by type
    broken_links = [p for p in problems if p.get('type') == 'broken-link']
    outside_root = [p for p in problems if p.get('type') == 'outside-root-link']
    missing_headings = [p for p in problems if p.get('type') == 'missing-heading']
    
    # External URLs (info only)
    external_urls = file_results.get('external_urls', [])
    
    lines.append(f"\n  Broken links: {len(broken_links)}")
    for pl in broken_links[:10]:  # Show first 10, truncate rest
        target = pl.get('raw', '')
        text = pl.get('text', '')
        lines.append(f"    - [{text}]({target}) -> FILE NOT FOUND")
    
    if len(broken_links) > 10:
        lines.append(f"    ... and {len(broken_links) - 10} more broken links")
        
    lines.append(f"\n  Outside-root links: {len(outside_root)}")
    for pl in outside_root[:10]:
        target = pl.get('raw', '')
        text = pl.get('text', '')
        resolved = pl.get('resolved', '')
        lines.append(f"    - [{text}]({target}) -> ESCAPS ROOT: {resolved}")
    
    if len(outside_root) > 10:
        lines.append(f"    ... and {len(outside_root) - 10} more outside-root links")
        
    lines.append(f"\n  Missing headings: {len(missing_headings)}")
    for mh in missing_headings[:10]:
        text = mh.get('text', '')
        raw = mh.get('raw', '')
        lines.append(f"    - Heading '{text or raw}' anchor is missing")
    
    if len(missing_headings) > 10:
        lines.append(f"    ... and {len(missing_headings) - 10} more missing headings")
        
    # External URLs info
    external_list = [u for u in external_urls if u and u.startswith('http')][:5]
    if external_list:
        lines.append(f"\n  External URLs found ({len(external_list)}):")
        for url in external_list:
            lines.append(f"    - {url}")
        if len(external_urls) > 5:
            lines.append(f"    ... and {len(external_urls) - 5} more URLs (external links are OK)")
    
    return "\n".join(lines)


def format_text_report_all(file_results_list: List[Dict[str, Any]]) -> str:
    """Format audit results for multiple files as text."""
    if not file_results_list:
        return "No Markdown files found to scan.\n"
        
    lines = ["Markdown Audit Report"]
    lines.append("=" * 60)
    
    # Summary
    broken_count = sum(len(r.get('problems', [])) for r in file_results_list 
                       if 'broken-link' in str(r.get('problems', [])))
    missing_count = sum(1 for r in file_results_list 
                        for p in r.get('problems', []) if p.get('type') == 'missing-heading')
    outside_count = sum(1 for r in file_results_list 
                        for p in r.get('problems', []) if p.get('type') == 'outside-root-link')
    
    lines.append(f"\nSummary:")
    lines.append(f"  Files scanned: {len(file_results_list)}")
    lines.append(f"  Total broken links: {broken_count}")
    lines.append(f"  Missing heading anchors: {missing_count}")
    lines.append(f"  Outside-root links: {outside_count}")
    issues = broken_count + missing_count + outside_count
    if issues:
        lines.append(f"  Total issues: {issues}")
    
    # Each file report
    for results in file_results_list:
        text_report = format_text_report(results)
        lines.append(text_report)
    
    return "\n".join(lines)


def format_json_report(file_results: Dict[str, Any]) -> str:
    """Format audit results as JSON."""
    clean_results = dict(file_results)
    # Remove internal tracking fields
    for key in ['_source_path']:
        clean_results.pop(key, None)
        
    clean_results['problems'] = file_results.get('problems', [])
    clean_results['external_urls'] = file_results.get('external_urls', [])
    
    return json.dumps(clean_results, indent=2, default=str)


def format_json_report_all(file_results_list: List[Dict[str, Any]]) -> str:
    """Format all audit results as JSON."""
    output = {
        'files': []
    }
    
    for idx, results in enumerate(file_results_list, start=1):
        cleaned = dict(results)
        cleaned.pop('_source_path', None)
        cleaned['results'] = {
            'broken_links': [p for p in results.get('problems', []) if p.get('type') == 'broken-link'],
            'missing_headings': [p for p in results.get('problems', []) if p.get('type') == 'missing-heading'],
            'outside_root_links': [p for p in results.get('problems', []) if p.get('type') == 'outside-root-link']
        }
        cleaned['external_urls'] = results.get('external_urls', [])
        output['files'].append(cleaned)
        
    return json.dumps(output, indent=2, default=str)
