"""Path containment and symlink helpers for Markdown links and scanning.

This module is intentionally small and does NOT own link resolution: the
authoritative link resolver lives in ``resolver.py``.
"""

from __future__ import annotations

import os
from typing import Literal, NamedTuple


class ResolvedHeading(NamedTuple):
    """Result of heading anchor resolution.

    ``status`` reports one of three outcomes:

    - ``"ok"`` — the anchor exists inside the scan root
    - ``"missing"`` — the anchor does not exist (or target is unreadable)
    - ``"outside-root"`` — the target escapes the scan root
    """
    anchor: str
    heading_path: str
    line_number: int
    exists: bool
    is_outside_root: bool = False

    @property
    def status(self) -> Literal["ok", "missing", "outside-root"]:
        if self.is_outside_root:
            return "outside-root"
        return "ok" if self.exists else "missing"


def join_paths(*parts: str) -> str:
    """Join path parts, returning a clean absolute path."""
    return os.path.normpath(os.path.join(*parts))


def is_within_root(candidate: str, root: str) -> bool:
    """True if candidate (realpathed) is the same file or inside root (realpathed).

    Containment uses ``os.path.commonpath`` on real paths; a string-prefix
    check is not trusted.
    """
    try:
        root_real = os.path.realpath(root)
        candidate_real = os.path.realpath(candidate)
    except (OSError, ValueError):
        return False
    try:
        return os.path.commonpath([root_real, candidate_real]) == root_real
    except ValueError:
        # Different drives/roots — not a containment relationship
        return False


def is_root_relative(path: str) -> bool:
    """Check if a path is root-relative (starts with /)."""
    return bool(path) and path.startswith('/')
