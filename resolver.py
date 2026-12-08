"""Authoritative link resolution for Markdown targets.

This is the single implementation used by the CLI, the public package API,
and the tests. Containment uses realpath + os.path.commonpath (no string
prefix matching), so targets like ``../outside.md`` (escape) and ``..draft.md``
(legitimate filename) are distinguished correctly.
"""

from __future__ import annotations
import os
from typing import NamedTuple, Optional, Tuple
from urllib.parse import unquote

from paths import is_within_root


__all__ = [
    'ResolvedTarget',
    'resolve_link',
    'url_unescape',
    'is_external_url',
    'normalize_link_path',
]


class ResolvedTarget(NamedTuple):
    """Result of resolving a Markdown link URL against a scan root.

    ``kind`` is one of:
      - ``"anchor"``   — anchor-only / empty link (same-file fragment)
      - ``"external"`` — external URL (http/https/mailto/tel/ftp); not local
      - ``"file"``     — resolvable local target (``abs_path`` is set)

    ``resolved_rel`` is the scan-root-relative POSIX path (no fragment/query).
    It may start with ``..`` when the target escapes the scan root;
    ``is_outside_root`` is then True. ``fragment`` excludes the leading
    ``#`` and ``query`` excludes the leading ``?``; both are
    percent-decoded.
    """
    kind: str
    resolved_rel: str
    abs_path: Optional[str]
    fragment: str
    query: str
    is_outside_root: bool


_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:", "ftp://")

# Obsidian-style extensions tried (in order) when an extensionless link
# target does not exist on disk.
_MARKDOWN_EXTENSIONS = ('.md', '.markdown')


def _has_file_extension(path: str) -> bool:
    """Whether the FINAL path component already carries an extension.

    Only the basename is inspected, so dots in parent directory names
    (e.g. ``v1.2/notes``) are not mistaken for a file extension.
    ``os.path.splitext`` treats leading-dot names (``.gitignore``) as
    extension-less.
    """
    _, ext = os.path.splitext(os.path.basename(path))
    return bool(ext)


def _apply_markdown_extension_fallback(abs_path: str) -> str:
    """Resolve an extensionless target to an existing ``.md``/``.markdown`` file.

    Obsidian-compatible behavior: a link to ``note`` may target the file
    ``note.md``. Precedence: the exact path always wins when it exists;
    otherwise ``<abs_path>.md`` then ``<abs_path>.markdown`` are tried.
    Targets whose final component already has an extension (``image.png``,
    ``archive.tar.gz``, ...) are never suffixed.

    Only the exact-existence gate uses ``lexists`` (a dangling symlink
    counts as present, preserving current symlink behavior); candidates must
    be existing REGULAR files (``isfile``: symlinks to regular files count,
    directories and special filesystem objects do not). Containment is
    re-evaluated by the caller on the returned path, so the fallback cannot
    bypass outside-root detection.
    """
    if os.path.lexists(abs_path) or _has_file_extension(abs_path):
        return abs_path
    for ext in _MARKDOWN_EXTENSIONS:
        candidate = abs_path + ext
        if os.path.isfile(candidate):
            return candidate
    return abs_path


def url_unescape(url: str) -> str:
    """URL-decode a string."""
    return unquote(url, encoding='utf-8', errors='replace')


def is_external_url(url: str) -> bool:
    """Check if a URL is external (http, https, mailto, tel, ftp, protocol-relative "//").

    Anchor-only ('#') and empty URLs are NOT external.
    """
    if not url or not url.strip():
        return False
    url_lower = url.lstrip().lower()
    if url_lower.startswith('#'):
        return False
    if url_lower.startswith('//'):
        # Protocol-relative URL (e.g. "//example.com/docs")
        return True
    return url_lower.startswith(_EXTERNAL_PREFIXES)


def normalize_link_path(url: str) -> Tuple[str, str, str]:
    """
    Parse and normalize a link URL, extracting components.

    Returns:
        Tuple of (local_path, fragment, query_string), percent-decoded.
    """
    local_path = url.lstrip()

    fragment = ""
    if "#" in local_path:
        local_path, _, fragment = local_path.partition("#")

    query_string = ""
    if "?" in local_path:
        local_path, _, query_string = local_path.partition("?")

    try:
        local_path = url_unescape(local_path)
        fragment = url_unescape(fragment)
        query_string = url_unescape(query_string)
    except Exception:
        pass

    return local_path, fragment, query_string


def resolve_link(url: str, source_abs_path: str, scan_root: str,
                 allow_markdown_fallback: bool = True) -> ResolvedTarget:
    """Resolve a link URL against the scan root containing ``source_abs_path``.

    Args:
        url: The raw URL from the Markdown document (may be empty).
        source_abs_path: Absolute path of the source file the link lives in.
        scan_root: Absolute path of the scan root containing the source file.
        allow_markdown_fallback: Whether the Obsidian-style extension
            fallback may apply (image links should pass ``False``).

    Returns:
        ResolvedTarget. ``kind`` is ``"anchor"`` for anchor-only/empty links,
        ``"external"`` for external URLs, otherwise ``"file"``.

        Obsidian-style fallback (when ``allow_markdown_fallback``): when the
        exact local target does not exist and its final path component has no
        extension, ``<path>.md`` then ``<path>.markdown`` are tried (exact
        target always wins; targets that already carry an extension are never
        suffixed; only regular files qualify as candidates).
    """
    # Anchor-only and empty links reference this same file
    if not url or not url.strip():
        return ResolvedTarget("anchor", "", None, "", "", False)
    if url.strip().startswith('#'):
        fragment = url.strip()[1:]
        try:
            fragment = url_unescape(fragment)
        except Exception:
            pass
        return ResolvedTarget("anchor", "", None, fragment, "", False)

    if is_external_url(url):
        return ResolvedTarget("external", "", None, "", "", False)

    clean_path, fragment, query = normalize_link_path(url)

    if not clean_path:
        return ResolvedTarget("anchor", "", None, fragment, query, False)

    source_abs = os.path.abspath(source_abs_path)
    root_abs = os.path.abspath(scan_root)

    if clean_path.startswith('/'):
        # Root-relative URL: resolves against the scan root
        abs_path = os.path.normpath(os.path.join(root_abs, clean_path.lstrip('/')))
    else:
        source_dir = os.path.dirname(source_abs)
        abs_path = os.path.normpath(os.path.join(source_dir, clean_path))

    # Obsidian-style fallback: an extensionless target may name an existing
    # .md/.markdown file. Operates on the decoded local path (abs_path);
    # containment below is evaluated on the final path.
    if allow_markdown_fallback:
        abs_path = _apply_markdown_extension_fallback(abs_path)

    rel = os.path.relpath(abs_path, root_abs)
    # rel may legitimately contain ".." only when escaping the root; a
    # filename like "..draft.md" does not (normpath keeps it as one component)
    is_outside = not is_within_root(abs_path, root_abs)

    return ResolvedTarget(
        "file",
        rel.replace(os.sep, '/'),
        abs_path,
        fragment,
        query,
        is_outside,
    )
