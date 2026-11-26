"""Markdown Audit Package - Version 1.0.0"""

from markdown_audit.models import (
    Heading,
    Link,
    Problem,
    AuditResult,
    ScanResult,
)
from markdown_audit.parser import (
    parse_headings,
    parse_links,
    sanitize_heading_anchor,
)
from markdown_audit.scanner import (
    scan_directory,
    find_md_files,
)
from markdown_audit.paths import (
    resolve_path,
    is_root_relative,
)

__version__ = "1.0.0"
__all__ = [
    "Heading",
    "Link",
    "Problem",
    "AuditResult",
    "ScanResult",
    "parse_headings",
    "parse_links",
    "sanitize_heading_anchor",
    "scan_directory",
    "find_md_files",
    "resolve_path",
    "is_root_relative",
]
