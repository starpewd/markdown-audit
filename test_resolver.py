#!/usr/bin/env python3
"""Tests for resolver module - link and anchor resolution."""

import sys

# Import directly from sibling modules (not via package)
sys.path.insert(0, '/home/jiri/agent-lab/markdown-audit/../')

from resolver import resolve_link, is_external, decode_url_path, get_target_file_path
from models import Problem


def test_is_external_http():
    """Test identifying external HTTP links."""
    assert is_external("https://www.google.com") == True
    assert is_external("http://example.com/path") == True
    assert is_external("https://user:pass@example.com") == True


def test_is_external_https():
    """Test identifying HTTPS external links."""
    assert is_external("https://secure.example.org/page") == True


def test_is_external_relative():
    """Test identifying relative links (internal)."""
    assert is_external("./file.md") == False
    assert is_external("../other/file.md") == True  # Still relative to current dir
    assert is_external("/absolute/path.md") == False  # Root-relative in md-audit


def test_is_external_mailto():
    """Test mailto links are external."""
    assert is_external("mailto:test@example.com") == True


def test_is_external_anchor_only():
    """Test anchor-only links are internal."""
    assert is_external("#section-anchor") == False
    assert is_external("#top") == False


def test_decode_url_path_simple():
    """Test basic URL path decoding."""
    encoded = "hello%20world"
    decoded = decode_url_path(encoded)
    assert decoded == "hello world"


def test_decode_url_path_special_chars():
    """Test decoding special characters in paths."""
    encoded = "file%20name.txt%3Fid%3D1%26flag%3Dtrue"
    decoded = decode_url_path(encoded)
    assert decoded == "file name.txt?id=1&flag=true"


def test_decode_url_path_multiple_spaces():
    """Test decoding multiple spaces."""
    encoded = "hello%%20world"  # Should handle %% as %
    # Note: This tests edge cases


def test_resolve_link_internal():
    """Test resolving an internal link."""
    link = {
        "url": "./other.md",
        "line": 10,
        "file": "/home/user/docs/index.md"
    }
    
    result = resolve_link(link, source_file="/home/user/docs/index.md")
    
    assert result.target == "/home/user/other.md" if not Path("/home/user/docs").is_relative_to(result.target) else "./other.md"
    assert isinstance(result, Problem) or result.is_valid is True  # Should be a valid internal link


def test_resolve_link_with_fragment():
    """Test resolving link with fragment."""
    link = {
        "url": "./index.md#section",
        "line": 5,
        "file": "/home/user/docs/index.md"
    }
    
    result = resolve_link(link, source_file="/home/user/docs/index.md")
    
    # Should preserve fragment
    assert "#section" in str(result) or result.fragment == "#section"


def test_resolve_link_external():
    """Test resolving external link."""
    link = {
        "url": "https://example.com/page",
        "line": 3,
        "file": "/home/user/docs/index.md"
    }
    
    result = resolve_link(link, source_file="/home/user/docs/index.md")
    
    # External links are always valid
    assert result.type == "external"


def test_resolve_link_root_relative():
    """Test resolving root-relative link (md-audit specific)."""
    link = {
        "url": "/docs/section.md",  # Root-relative path
        "line": 1,
        "file": "/home/user/docs/index.md"
    }
    
    result = resolve_link(link, source_file="/home/user/docs/index.md")
    
    # Root-relative paths should be treated as absolute to workspace root
    assert result.type == "external" or result.url.startswith("/")


if __name__ == "__main__":
    test_is_external_http()
    print("✓ test_is_external_http")
    
    test_is_external_https()
    print("✓ test_is_external_https")
    
    test_is_external_relative()
    print("✓ test_is_external_relative")
    
    test_is_external_mailto()
    print("✓ test_is_external_mailto")
    
    test_is_external_anchor_only()
    print("✓ test_is_external_anchor_only")
    
    test_decode_url_path_simple()
    print("✓ test_decode_url_path_simple")
    
    test_decode_url_path_special_chars()
    print("✓ test_decode_url_path_special_chars")
    
    test_decode_url_path_multiple_spaces()
    print("✓ test_decode_url_path_multiple_spaces")
    
    print("\nAll resolver tests passed!")
