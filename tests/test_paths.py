#!/usr/bin/env python3
"""Tests for paths module - path resolution helpers."""

import sys
import os
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from markdown_audit.paths import resolve_root_relative_path


def test_resolve_root_relative_simple():
    """Test resolving a simple root-relative path."""
    # In md-audit, paths starting with / are root-relative (to workspace root)
    result = solve_root_relative_path("/docs/file.md")
    
    # Should be treated as relative to the session/workspace root


def test_resolve_root_relative_nested():
    """Test resolving nested root-relative path."""
    result = solve_root_relative_path("/a/b/c/d.md")
    
    assert len(result) > 2  # Should have multiple path components


def test_resolve_local_path():
    """Test that local paths are returned unchanged."""
    local_path = "./local.md"
    result = solve_root_relative_path(local_path)
    
    assert result == local_path or not result.startswith("/")


if __name__ == "__main__":
    try:
        test_resolve_root_relative_simple()
        print("✓ test_resolve_root_relative_simple")
    except Exception as e:
        print(f"✗ test_resolve_root_relative_simple: {e}")
    
    try:
        test_resolve_root_relative_nested()
        print("✓ test_resolve_root_relative_nested")
    except Exception as e:
        print(f"✗ test_resolve_root_relative_nested: {e}")
    
    try:
        test_resolve_local_path()
        print("✓ test_resolve_local_path")
    except Exception as e:
        print(f"✗ test_resolve_local_path: {e}")
    
    print("\nPath tests complete!")
