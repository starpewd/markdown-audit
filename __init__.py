"""Markdown Audit public API.

Import model: the repository uses a flat layout. Modules are imported as
top-level modules (``import parser``, ``import resolver``, ...) with the
repository root on ``sys.path``. This ``__init__.py`` re-exports the public
API from those top-level modules for convenience. It is not a package-style
import; the repo root must be on ``sys.path`` (the CLI does this already).

If a sub-module fails to import, that error propagates — the import model
above is the single documented model and it is not an ImportError fallback.
"""

from models import (
    Heading, Link, LinkRefState, Problem, AuditResult, ScanResult,
    ProblemType, Severity, Location,
)
from parser import (
    parse_headings, parse_links, sanitize_heading_anchor,
    parse_markdown_content, get_anchor_counts,
)
from scanner import discover_markdown_files, get_absolute_path, validate_markdown_file, ScanIndex, FileInfo
from paths import (
    is_within_root, is_root_relative, join_paths, ResolvedHeading,
)
from resolver import (
    resolve_link, url_unescape, is_external_url, normalize_link_path,
    ResolvedTarget,
)
from output_formatter import (
    format_issue, format_results_json, format_results_text,
)

__version__ = "1.0.0"

__all__ = [
    "Heading",
    "Link",
    "LinkRefState",
    "Problem",
    "AuditResult",
    "ScanResult",
    "ProblemType",
    "Severity",
    "Location",
    "parse_headings",
    "parse_links",
    "sanitize_heading_anchor",
    "parse_markdown_content",
    "get_anchor_counts",
    "discover_markdown_files",
    "get_absolute_path",
    "validate_markdown_file",
    "ScanIndex",
    "FileInfo",
    "is_within_root",
    "is_root_relative",
    "join_paths",
    "ResolvedHeading",
    "resolve_link",
    "ResolvedTarget",
    "url_unescape",
    "is_external_url",
    "normalize_link_path",
    "format_issue",
    "format_results_json",
    "format_results_text",
    "__version__",
]
