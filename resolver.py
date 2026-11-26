"""Path resolution logic for Markdown links."""

from __future__ import annotations
import os
import posixpath
from pathlib import Path
from typing import NamedTuple, Optional, Tuple

from models import Problem, ProblemType


# Public API exports
__all__ = [
    'LinkResult',
    'resolve_link_from_file',  # Main function (alias: resolve_link)
    'resolve_link',
    'url_unescape',
    'is_external_url',  # Main function (alias: is_external)
    'is_external',
    'normalize_link_path',
    'get_target_file_path',
    'normalize_target_path',
]


class LinkResult(NamedTuple):
    """Result of resolving a link path."""
    resolved: str  # Resolved relative path (without root prefix)
    abs_path: Optional[str]  # Absolute filesystem path
    is_outside_root: bool = False


def url_unescape(url: str) -> str:
    """Manually URL-decode a string without external dependencies."""
    result = []
    i = 0
    n = len(url)
    
    while i < n:
        if url[i] == "%":
            if i + 2 < n:
                hex_chars = url[i + 1:i + 3]
                try:
                    decoded_char = chr(int(hex_chars, 16))
                    # Only valid single-byte UTF-8 sequences
                    if decoded_char and \
                       (decoded_char.isascii() or 
                        (len(decoded_char.encode('utf-8')) == 2)):
                        result.append(decoded_char)
                        i += 3
                        continue
                except ValueError:
                    pass
        elif url[i] == "+":
            result.append(" ")
        result.append(url[i])
        i += 1
    
    return "".join(result)


# Backward compatibility alias
decode_url_path = url_unescape


def is_external_url(url: str) -> bool:
    """Check if a URL is external (http, https, mailto, tel, ftp)."""
    url_lower = url.lstrip().lower()
    return url_lower in ("#", "") or \
           url_lower.startswith(("http://", "https://", "mailto:", "tel:", "ftp://"))


# Backward compatibility alias
is_external = is_external_url


def normalize_link_path(url: str) -> str:
    """
    Parse and normalize a link URL, extracting components.
    
    Returns:
        Tuple of (local_path, fragment, query_string).
    """
    local_path = url.lstrip()  # Remove leading/trailing whitespace
    
    # Remove fragment
    fragment = ""
    if "#" in local_path:
        parts = local_path.split("#", 1)
        local_path = parts[0]
        fragment = parts[1] if len(parts) > 1 else ""
    
    # Remove query string
    query_string = ""
    if "?" in local_path:
        parts = local_path.split("?", 1)
        local_path = parts[0]
        query_string = parts[1] if len(parts) > 1 else ""
    
    # URL decode the path
    try:
        local_path = url_unescape(local_path)
    except Exception:
        pass
    
    return local_path, fragment, query_string


def resolve_link_from_file(
    source_rel_path: str,
    link_url: str,
    scan_root: Path,
    source_abs_path: Optional[Path] = None
) -> Tuple[Optional[str], bool, Optional[str]]:
    """
    Resolve a link URL from a Markdown file.
    
    Args:
        source_rel_path: Relative path of the source file (from scan root).
        link_url: The raw URL/anchor from the Markdown document.
        scan_root: Path to the scan root directory.
        source_abs_path: Absolute filesystem path to the source file.
    
    Returns:
        Tuple of (resolvable_target, is_outside_root, error_message).
    """
    # Handle anchor-only links - these reference headings within same file
    if link_url.startswith("#") or not link_url.strip():
        return "#", False, None
    
    # Remove leading fragment and query from consideration for path resolution
    clean_url = link_url.split("#")[0].split("?")[0]
    
    # Check for absolute paths (leading /) - relative to scan root
    if clean_url.startswith("/"):
        # Absolute path from scan root
        return clean_url[1:], False, None
    
    # Check for external URLs
    if is_external_url(link_url):
        return None, True, "external"
    
    # Relative link resolution
    source_parts = list(source_rel_path or ".").split("/") if "/" in source_rel_path else [source_rel_path]
    
    # Compute destination relative path
    dest_path = posixpath.normpath(posixpath.join(
        "".join(source_parts[:-1]),  # Get directory of source
        clean_url
    ))
    
    return dest_path, False, None


# Backward compatibility alias
resolve_link = resolve_link_from_file


def get_target_file_path(
    scan_root: Path,
    target_rel_path: str,
    check_exists: bool = True
) -> Optional[Tuple[Path, Optional[str]]]:
    """
    Get the full filesystem path to a target file.
    
    Args:
        scan_root: Scan root directory.
        target_rel_path: Relative path of target file (may start with /).
        check_exists: Whether to check if file exists.
    
    Returns:
        Tuple of (path, possible_error) or (None, error_message).
    """
    try:
        # Remove leading slash for relative resolution
        path_str = target_rel_path.lstrip("/")
        
        # Build full path
        full_path = scan_root / path_str
        
        if check_exists:
            full_path = full_path.resolve(strict=False)  # Don't fail on non-existent
            return (full_path, None if full_path.exists() else "file-not-found")
        
        return (full_path, None)
    except ValueError as e:
        return (None, str(e))


def normalize_target_path(
    target_rel_path: str,
    scan_root: Path,
    existing_files: set[str]
) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Determine the status of a target path.
    
    Returns:
        Tuple of (is_anchor_link, resolved_rel_path, problem_type_or_none).
    """
    if not target_rel_path or target_rel_path == "#":
        return True, "", None  # Pure anchor
    
    if target_rel_path.startswith("/"):
        # Absolute from scan root
        path = target_rel_path[1:].lstrip("/")
    
    elif ".." in target_rel_path:
        # Go up - try to resolve
        parts = target_rel_path.split("/")
        
        # Simplify paths with ..
        simplified_parts = []
        depth = 0
        
        for part in parts:
            if part == ".":
                continue
            elif part == "..":
                depth += 1
            else:
                while depth > 0:
                    simplified_parts.pop()
                    depth -= 1
                simplified_parts.append(part)
        
        path = "/".join(simplified_parts) or "."
    
    else:
        # Simple relative path
        path = target_rel_path.lstrip(".")
    
    # Check against existing files
    rel_exists = path in existing_files or (path + ".md") in existing_files or \
                (path + ".markdown") in existing_files
    
    if path.startswith("/"):
        return False, path[1:], "outside-root" if not rel_exists else None
    
    # Return relative exists status, normalized path, and problem type
    return not rel_exists, path if not target_rel_path.startswith("/") else target_rel_path, \
           "missing-file" if not rel_exists else None
