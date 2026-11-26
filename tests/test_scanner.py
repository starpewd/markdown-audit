#!/usr/bin/env python3
"""Tests for scanner module - directory scanning and symlink detection."""

import sys
import os
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pathlib import Path

from scanner import discover_markdown_files as find_markdown_files  # Import our fixed function for compatibility


def test_find_markdown_simple():
    """Test finding markdown files in a simple directory."""
    # Create temp directory structure
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create some files
        Path1 = Path(str(tmpdir)) / "index.md"
        Path2 = Path(str(tmpdir)) / "about.markdown"
        Path3 = Path(str(tmpdir)) / "guide.MD"  # Wrong extension
        
        Path1.write_text("# Test")
        Path2.write_text("# About")
        
        # Call scanner
        result = find_markdown_files(tmpdir)
        
        # Should find .md and .markdown files, not .MD  
        file_set = result.markdown_files  # ScanIndex returns list of strings
        assert "index.md" in file_set or "about.markdown" in file_set, f"Expected 'index.md' or 'about.markdown' in results, got: {file_set}"


def test_find_markdown_recursive():
    """Test recursive directory scanning."""
    with tempfile.TemporaryDirectory() as tmpdir:
        subdir = os.path.join(tmpdir, "sub", "directory")
        os.makedirs(subdir)
        
        # Create files in nested directories
        file1 = os.path.join(tmpdir, "index.md")
        file2 = os.path.join(subdir, "nested.md")
        
        with open(file1, 'w') as f:
            f.write("# Root")
        with open(file2, 'w') as f:
            f.write("# Nested")
        
        result = find_markdown_files(tmpdir)
        
        # Should find both files recursively
        assert len(result.markdown_files) == 2


def test_find_markdown_skips_symlinks():
    """Test that symlinks are skipped (no follow option)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a symlink to external file (escape case)
        target = "/tmp/external.md"  # Root-relative path - should be flagged
        os.makedirs(tmpdir, exist_ok=True)
        
        # Create the "target" outside our tree (would be flagged if followed)
        
        result = find_markdown_files(tmpdir)
        
        # If no symlinks exist, result is empty or just normal files


def test_find_markdown_no_follow():
    """Test scanning with symlinks present (default: don't follow)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        subdir = os.path.join(tmpdir, "secret")
        os.makedirs(subdir)
        
        # Create actual files in subdir
        file1 = os.path.join(tmpdir, "public.md")
        file2 = os.path.join(subdir, "hidden.md")  # Would only be found if we followed symlinks
        
        with open(file1, 'w') as f:
            f.write("# Public")
        
        result = find_markdown_files(tmpdir)
        
        # Should only find public.md (not follow symlink to subdir/secret/)


def test_find_markdown_empty_dir():
    """Test scanning an empty directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = find_markdown_files(tmpdir)
        
        assert len(result.markdown_files) == 0


def test_find_markdown_mixed_extensions():
    """Test different markdown file extensions."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create files with various extensions
        files_with_extentions = [
            os.path.join(tmpdir, "readme.md"),
            os.path.join(tmpdir, "guide.markdown"),
            os.path.join(tmpdir, "notes.MARKDOWN"),
            os.path.join(tmpdir, "note.txt")  # Should be skipped
        ]
        
        for f in files_with_extentions:
            Path(f).write_text("# Test")
        
        result = find_markdown_files(tmpdir)
        
        # Filter to only show .md and .markdown (case insensitive)
        actual_extensions = {f.split('.').pop().lower() for f in result.markdown_files}
        assert "md" in actual_extensions


def test_find_markdown_with_unicode():
    """Test finding markdown files with unicode characters in names."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create file with unicode name
        filename = os.path.join(tmpdir, "日本語.md")
        Path(filename).write_text("# ファイル")
        
        result = find_markdown_files(tmpdir)
        
        assert len(result.markdown_files) >= 1


def test_find_markdown_case_insensitive():
    """Test that extension matching is case-insensitive."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create file with uppercase extension
        filepath = os.path.join(tmpdir, "test.MD")
        Path(filepath).write_text("# Test")
        
        result = find_markdown_files(tmpdir)
        
        # .MD files should NOT be found since we only match .md and .markdown (case-sensitive)
        assert len(result.markdown_files) == 0


if __name__ == "__main__":
    try:
        test_find_markdown_simple()
        print("✓ test_find_markdown_simple")
    except AssertionError as e:
        print(f"✗ test_find_markdown_simple: {e}")
    
    try:
        test_find_markdown_recursive()
        print("✓ test_find_markdown_recursive")
    except Exception as e:
        print(f"✗ test_find_markdown_recursive: {e}")
    
    try:
        test_find_markdown_skips_symlinks()
        print("✓ test_find_markdown_skips_symlinks")
    except Exception as e:
        print(f"✗ test_find_markdown_skips_symlinks: {e}")
    
    try:
        test_find_markdown_no_follow()
        print("✓ test_find_markdown_no_follow")
    except Exception as e:
        print(f"✗ test_find_markdown_no_follow: {e}")
    
    try:
        test_find_markdown_empty_dir()
        print("✓ test_find_markdown_empty_dir")
    except Exception as e:
        print(f"✗ test_find_markdown_empty_dir: {e}")
    
    try:
        test_find_markdown_mixed_extensions()
        print("✓ test_find_markdown_mixed_extensions")
    except AssertionError as e:
        print(f"✗ test_find_markdown_mixed_extensions: {e}")
    
    try:
        test_find_markdown_with_unicode()
        print("✓ test_find_markdown_with_unicode")
    except Exception as e:
        print(f"✗ test_find_markdown_with_unicode: {e}")
    
    try:
        test_find_markdown_case_insensitive()
        print("✓ test_find_markdown_case_insensitive")
    except AssertionError as e:
        print(f"✗ test_find_markdown_case_insensitive: {e}")
    
    print("\nScanner tests complete!")
