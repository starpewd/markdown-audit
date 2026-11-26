"""Path resolution helpers for markdown links and file scanning."""

import os
from typing import NamedTuple, Literal


class ResolvedLink(NamedTuple):
    """Result of resolving a relative Markdown link."""
    target_path: str          # Absolute path within root (or "") if external
    is_outside_root: bool     # True if outside scan root (symlink escape)
    exists: bool              # True if file actually exists


class ResolvedHeading(NamedTuple):
    """Result of heading anchor resolution."""
    anchor: str
    heading_path: str
    line_number: int
    exists: bool

    @property
    def status(self) -> Literal["ok", "broken", "missing"]:
        if self.is_outside_root:
            return "outside-root"
        if not self.exists:
            return "missing"
        return "ok"


class ResolvedFile(NamedTuple):
    """Result of resolving a markdown file path during scan."""
    full_path: str            # Absolute path within root
    is_inside_root: bool
    symlink_dest: str | None  # Target or None
    status: Literal["file", "symlink"]


def join_paths(*parts: str) -> str:
    """Join path parts, returning a clean absolute path."""
    return os.path.normpath(os.path.join(*parts))


def is_symlink_escape(current_dir: str, target_path: str, root: str) -> bool:
    """
    Detect if following a symlink would escape the scan root.
    
    Args:
        current_dir: Current working directory within root
        target_path: Target path of the link/folder
        root: The scan root directory
        
    Returns:
        True if following this path would escape the root via symlinks
    """
    # Get the absolute path of the parent directory containing the file/link
    try:
        # Normalize current_dir path relative to root
        current_abs = os.path.normpath(os.path.join(root, current_dir))
        
        # Resolve all real paths (following symlinks) for the current location
        current_real = os.path.realpath(current_abs)
        
        # Construct the target full path
        target_full = os.path.join(current_abs, target_path)
        target_real = os.path.normpath(target_full) if not target_path.startswith('/') else target_full
        
        # Check if resolved target is outside root's real directory tree
        try:
            # Get the real root path (following any symlinks in root itself)
            root_real = os.path.realpath(root)
            
            # Normalize both paths for comparison
            target_normalized = os.path.normpath(target_real)
            
            # Check if target is within root's real tree or outside
            try:
                resolved = os.path.realpath(target_normalized)
                # If it resolves to something outside root - escape attempt!
                return not (resolved.startswith(root_real + os.sep) or 
                           resolved == root_real or
                           (root.endswith('/') and resolved.startswith(root[:-1])))
            except (OSError, ValueError):
                # Can't resolve (broken symlink), consider safe for now
                pass
                
        except (OSError, ValueError):
            pass
            
    except (OSError, ValueError):
        pass
    
    return False


def normalize_path(path: str, root: str) -> ResolvedLink:
    """
    Normalize a Markdown link path and check if it exists.
    
    Args:
        path: The link target from Markdown (can be relative or absolute)
        root: The scan root directory
        
    Returns:
        ResolvedLink with resolution info
    """
    # Handle paths starting with / as relative to root
    if path.startswith('/'):
        try_rel_path = '/' + path[1:]  # Keep leading slash for root-relative
    else:
        try_rel_path = path
    
    # Join with root directory
    try:
        normalized = os.path.normpath(os.path.join(root, try_rel_path))
        exists = os.path.isfile(normalized) or os.path.isdir(normalized)
    except (OSError, ValueError):
        # If joining fails, use the literal path
        normalized = path
        exists = False
    
    return ResolvedLink(target_path=normalized, is_outside_root=False, exists=exists)


def resolve_link(path: str, root: str, from_file: str | None = None) -> ResolvedLink:
    """
    Resolve a markdown link to an absolute path.
    
    Args:
        path: Link target (relative or absolute within root)
        root: Scan root directory  
        from_file: Optional source file path for relative resolution context
        
    Returns:
        ResolvedLink with target, existence status, and outside-root detection
    """
    try:
        # If path is absolute (starts with /), interpret as relative to root
        if path.startswith('/'):
            normalized = os.path.normpath(os.path.join(root, '/'.join(path.lstrip('/').split('/')[:1])))
        elif from_file:
            # Resolve relative to the source file's directory
            source_dir = os.path.dirname(from_file)
            normalized = os.path.normpath(os.path.join(source_dir, path))
        else:
            # Default: treat as file in root
            normalized = path
            
    except (OSError, ValueError):
        # If joining fails for some reason, return the literal path
        normalized = path
        
    # Check if outside root (shouldn't happen in normal cases but be safe)
    is_outside_root = False
    try:    
        resolved_real = os.path.realpath(normalized)
        root_real = os.path.realpath(root)
        # If real path goes outside root's tree, mark as escape
        if not (resolved_real.startswith(root_real + os.sep) or 
                resolved_real == root_real):
            is_outside_root = True
    except (OSError, ValueError):
        pass
        
    exists = os.path.isfile(normalized) or os.path.isdir(normalized)
    
    return ResolvedLink(target_path=normalized, is_outside_root=is_outside_root, exists=exists)
