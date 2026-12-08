"""Output formatting for markdown audit reports."""

from __future__ import annotations
import json
from typing import Any, Dict, List


def format_issue(issue: Dict[str, Any], explain: bool = False) -> Dict[str, Any]:
    """Normalize a raw issue dict into the canonical JSON shape.

    When ``explain`` is True, the ``reason`` key is included when present.
    """
    out = {
        "type": str(issue.get("type", "unknown")),
        "file": str(issue.get("file", issue.get("path", ""))),
        "line": int(issue.get("line") or 0),
        "message": str(issue.get("message", "")),
        "url": str(issue.get("url", issue.get("raw", ""))),
        "anchor": str(issue.get("anchor", "")),
    }
    if explain and issue.get("reason"):
        out["reason"] = str(issue["reason"])
    return out


def format_results_json(issues: List[Dict[str, Any]], explain: bool = False) -> str:
    """Format a list of issues as JSON (schema: {"issues": [...]})."""
    clean = [format_issue(i, explain=explain) for i in (issues or [])]
    return json.dumps({"issues": clean}, indent=2)


def format_results_text(issues: List[Dict[str, Any]], explain: bool = False) -> str:
    """Format a list of issues as human-readable text."""
    if not issues:
        return ""
    lines: List[str] = []
    for raw in issues:
        issue = format_issue(raw, explain=explain)
        loc = f"{issue['file']}:{issue['line']}" if issue["line"] else issue["file"]
        reason = issue.get("reason")
        suffix = f" (why: {reason})" if reason else ""
        if issue["type"] == "broken-link":
            lines.append(f"{loc}: BROKEN LINK: [{issue['url']}] -> {issue['message']}{suffix}")
        elif issue["type"] == "outside-root-link":
            lines.append(f"{loc}: OUTSIDE ROOT: [{issue['url']}] -> {issue['message']}{suffix}")
        elif issue["type"] in ("missing-anchor", "missing-heading"):
            lines.append(f"{loc}: MISSING ANCHOR: anchor \"{issue['anchor']}\" -> {issue['message']}{suffix}")
        else:
            lines.append(f"{loc}: [{issue['type']}] {issue['message']}{suffix}")
    return "\n".join(lines)
