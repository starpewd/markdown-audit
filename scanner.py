"""Recursive directory scanner for Markdown files."""

from __future__ import annotations
import errno
import os
import stat
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from paths import is_within_root


def is_broken_symlink_error(e: OSError) -> bool:
    """True when *e* means the symlink target does not exist (ENOENT)."""
    return isinstance(e, FileNotFoundError) or e.errno == errno.ENOENT


@dataclass
class FileInfo:
    """Information about a discovered file."""
    path: str  # Relative path from scan root
    abs_path: str  # Absolute filesystem path
    is_dir: bool
    is_symlink_escape: bool = False


@dataclass
class ScanIndex:
    """Index of discovered Markdown files."""
    markdown_files: List[str] = field(default_factory=list)  # Relative paths
    total_files_discovered: int = 0
    errors: List[str] = field(default_factory=list)  # Access errors encountered

    def __iter__(self):
        return iter(self.markdown_files)

    def __len__(self):
        return len(self.markdown_files)

    def __bool__(self):
        return bool(self.markdown_files)


def _normalize_extensions(extensions: Optional[List[str]]) -> List[str]:
    if not extensions:
        return ['.md', '.markdown']
    return [e.lower() if e.startswith('.') else '.' + e.lower() for e in extensions]


def validate_markdown_file(abs_path: str, root: str) -> Tuple[Optional[str], Optional[str]]:
    """Apply the same symlink/file policy to an explicitly supplied file.

    Args:
        abs_path: Absolute path of the file to validate.
        root: Scan root containing the file.

    Returns:
        (abs_path, None) on success, or (None, error_message) on failure.
    """
    try:
        st = os.lstat(abs_path)
    except OSError as e:
        return None, f"{abs_path}: {e}"

    if stat.S_ISLNK(st.st_mode):
        try:
            target_st = os.stat(abs_path)
        except OSError as e:
            if is_broken_symlink_error(e):
                return None, f"{abs_path}: broken symlink ({e})"
            return None, f"{abs_path}: cannot stat symlink target ({e})"
        if not is_within_root(abs_path, root):
            return None, f"{abs_path}: symlink escapes scan root"
        if not stat.S_ISREG(target_st.st_mode):
            return None, f"{abs_path}: not a regular file"
    elif not stat.S_ISREG(st.st_mode):
        return None, f"{abs_path}: not a regular file"

    return abs_path, None


def discover_markdown_files(scan_root: str, extensions: Optional[List[str]] = None) -> ScanIndex:
    """
    Recursively scan for Markdown files.

    Args:
        scan_root: Root directory to scan from
        extensions: File extensions to match (case-insensitive, e.g. ['.md']).
                    If None, defaults to ['.md', '.markdown']

    Returns:
        ScanIndex with list of relative paths found and collected access errors

    Notes:
        - Symlinks that escape the scan root are skipped entirely
        - Broken symlinks are skipped (never fatal); other stat failures
      (e.g. permission errors) are recorded in ``errors``
        - Only regular files are returned (FIFOs, sockets, devices are skipped)
        - Access errors (lstat/stat failures) are collected in ``errors``
        - Directory loops are protected via a visited-directory set
    """
    exts = _normalize_extensions(extensions)
    markdown_files: List[str] = []
    errors: List[str] = []
    visited_dirs: set = set()
    root_real = os.path.realpath(scan_root)

    def scan_directory(dir_path: str, rel_dir: str):
        try:
            real_dir = os.path.realpath(dir_path)
        except OSError as e:
            errors.append(f"{dir_path}: {e}")
            return
        if real_dir in visited_dirs:
            return
        visited_dirs.add(real_dir)

        try:
            entries = sorted(os.listdir(dir_path))
        except OSError as e:
            errors.append(f"{dir_path}: {e}")
            return

        for entry in entries:
            full_path = os.path.join(dir_path, entry)
            rel_path = (os.path.normpath(os.path.join(rel_dir, entry))
                        if rel_dir else entry)

            try:
                st = os.lstat(full_path)
            except OSError as e:
                errors.append(f"{full_path}: {e}")
                continue

            is_symlink = stat.S_ISLNK(st.st_mode)

            if is_symlink:
                try:
                    target_st = os.stat(full_path)
                except OSError as e:
                    if is_broken_symlink_error(e):
                        continue  # broken symlink: not fatal, not reported as valid
                    errors.append(f"{full_path}: cannot stat symlink target ({e})")
                    continue
                if not is_within_root(full_path, root_real):
                    continue  # escapes the scan root: skip entirely
                if stat.S_ISDIR(target_st.st_mode):
                    scan_directory(full_path, rel_path)
                elif stat.S_ISREG(target_st.st_mode) and any(entry.lower().endswith(ext) for ext in exts):
                    markdown_files.append(rel_path)
                # Anything else (FIFO, socket, device, ...) is skipped
                continue

            if stat.S_ISDIR(st.st_mode):
                scan_directory(full_path, rel_path)
            elif stat.S_ISREG(st.st_mode) and any(entry.lower().endswith(ext) for ext in exts):
                markdown_files.append(rel_path)

    try:
        st = os.stat(root_real)
        if not stat.S_ISDIR(st.st_mode):
            return ScanIndex(markdown_files=[], total_files_discovered=0,
                             errors=[f"Not a directory: {scan_root}"])
    except OSError as e:
        return ScanIndex(markdown_files=[], total_files_discovered=0,
                         errors=[f"{scan_root}: {e}"])

    scan_directory(scan_root, "")

    markdown_files.sort(key=lambda p: p.lower())
    return ScanIndex(
        markdown_files=markdown_files,
        total_files_discovered=len(markdown_files),
        errors=errors,
    )


def get_absolute_path(base_dir: str, rel_path: str) -> Optional[str]:
    """Get absolute filesystem path for a relative path found during scan."""
    if rel_path is None:
        return None
    base_abs = os.path.abspath(base_dir)
    try:
        if rel_path.startswith(os.sep):
            # Root-ish path: strip leading separators, treat relative to base
            return os.path.normpath(os.path.join(base_abs, rel_path.lstrip(os.sep)))
        return os.path.normpath(os.path.join(base_abs, rel_path))
    except Exception:
        return None
