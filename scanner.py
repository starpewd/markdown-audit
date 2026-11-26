"""Recursive directory scanner for Markdown files."""

from __future__ import annotations
import os
import stat
import traceback
from dataclasses import dataclass
from typing import List, Callable, Optional


@dataclass
class FileInfo:
    """Information about a discovered file."""
    path: str  # Relative path from scan root
    abs_path: str  # Absolute filesystem path
    is_dir: bool
    is_symlink_escape: bool = False  # True if we escaped via symlink to outside root


@dataclass  
class ScanIndex:
    """Index of discovered Markdown files."""
    markdown_files: List[str]  # List of relative paths
    total_files_discovered: int = 0
    
    def __iter__(self):
        return iter(self.markdown_files)


def discover_markdown_files(
    scan_root: str,
    extensions: List[str] = None
) -> ScanIndex:
    """
    Recursively scan for Markdown files.
    
    Args:
        scan_root: Root directory to scan from
        extensions: List of file extensions to match (e.g., ['.md', '.markdown'])
            If None, defaults to ['.md', '.markdown']
            
    Returns:
        ScanIndex with list of relative paths found
        
    Notes:
        - Symlink escapes are tracked but files accessed via escape don't appear in results
        - Only regular files (not directories/symlink escapes) are returned
    
    """
    if extensions is None:
        extensions = ['.md', '.markdown']
    
    markdown_files: List[str] = []
    visited_dirs: set = set()  # Track visited directories to avoid reprocessing via symlinks
    
    def scan_directory(dir_path: str, rel_dir_from_root: str):
        """Scan a directory and process its children."""
        try:
            entries = os.listdir(dir_path)
        except Exception as e:  # Broaden to catch all exceptions
            print(f"  EXCEPTION in scanning {dir_path}: {type(e).__name__}: {e}")
            traceback.print_exc()
            return
        
        for entry in sorted(entries):  # Sort for consistent ordering
            full_path = os.path.join(dir_path, entry)
            rel_path = os.path.normpath(os.path.join(rel_dir_from_root, entry)) if rel_dir_from_root else entry
            
            try:
                stat_info = os.lstat(full_path)
            except OSError:
                continue
                
            is_symlink = stat.S_ISLNK(stat_info.st_mode)
            
            # Check for symlink escapes (link to outside scan root)
            if is_symlink:
                link_target = os.readlink(full_path)
                try:
                    link_real = os.path.realpath(full_path)
                    # If realpath is outside the directory of scan_root, it's an escape
                    parent_dir = scan_root.rstrip(os.sep)
                    link_abs_parent = link_real.rstrip(os.sep).rsplit(os.sep, 1)[0]
                    
                    if not link_abs_parent.startswith(parent_dir):
                        print(f"  Skipping symlink: {full_path} -> {link_target}")
                        print(f"         (would escape via: {link_real})")
                        continue
                        
                except OSError:
                    pass
            
            # Update visited directories
            real_dir = dir_path if not is_symlink else os.path.realpath(dir_path)
            if rel_path and rel_path in visited_dirs:
                continue
            visited_dirs.add(real_dir)
            
            if stat.S_ISDIR(stat_info.st_mode) or \
               (is_symlink and 'dir' in str(stat_info.st_mode)):
                # It's a directory, recurse into it but track the real path
                scan_directory(full_path, rel_path)
                
            elif any(entry.endswith(ext) for ext in extensions):
                # It's a Markdown file
                markdown_files.append(rel_path)
                
    # Check if scan root is a valid directory (not fifo, symlink to file, etc)
    try:
        real_root = os.path.realpath(scan_root)
        
        stat_info = os.stat(real_root)
        
        if stat.S_ISFIFO(stat_info.st_mode):
            return ScanIndex(markdown_files=[])
            
        if stat.S_ISLNK(stat_info.st_mode) and 'dir' not in str(stat_info.st_mode):
            return ScanIndex(markdown_files=[])
                 
    except OSError:
        return ScanIndex(markdown_files=[])
    
    scan_directory(scan_root, "")
    print("scan_directory returned")
    
    # Sort by relative path for consistent ordering
    markdown_files.sort(key=lambda p: p.lower())
    
    return ScanIndex(
        markdown_files=markdown_files,
        total_files_discovered=len(markdown_files)
    )


def get_absolute_path(base_dir: str, rel_path: str) -> Optional[str]:
    """Get absolute filesystem path for a relative path found during scan."""
    base_abs = os.path.abspath(base_dir)
    
    # Handle both Windows and Unix paths (including drive letters)
    if rel_path.startswith(os.sep):
        # Path looks like it starts with /root; strip the root prefix
        parts = rel_path.lstrip('/').split('/')
        full_abs = base_abs
        for part in parts:
            full_abs = os.path.join(full_abs, part)
        return full_abs
        
    try:
        return os.path.normpath(os.path.join(base_abs, rel_path))
    except Exception:
        return None


if __name__ == '__main__':
    # Test scanner
    import sys
    
    if len(sys.argv) > 1:
        scan_dir = sys.argv[1]
        scan_result = discover_markdown_files(scan_dir)
        print(f"\nFound {scan_result.total_files_discovered} Markdown files(s):")
        for file_path in scan_result.markdown_files[:20]:  # Show first 20
            print(f"  {file_path}")
        if len(scan_result.markdown_files) > 20:
            print(f"  ... and {len(scan_result.markdown_files) - 20} more")
