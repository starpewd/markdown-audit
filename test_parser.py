#!/usr/bin/env python3
"""Comprehensive tests for parser module."""

import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, '/home/jiri/agent-lab/markdown-audit/../')

# Import directly from sibling modules (not via package)
from parser import parse_markdown_content_v2, sanitize_heading_anchor
from models import Heading, Link


def test_parse_headings_simple():
    """Test parsing a simple markdown file with headings."""
    content = """# Main Title

## Section 1

### Subsection A

Some text here.

## Section 2

- List item
"""
    
    headings = parse_headings(content)
    
    assert len(headings) == 4
    assert isinstance(headings[0], Heading)
    assert headings[0].text == "# Main Title"
    assert headings[0].line_number == 1
    assert headings[0].commonmark_id == "main-title"


def test_parse_headings_with_special_chars():
    """Test parsing headings with special characters."""
    content = """# Hello World! @ #

## Section <with> "quotes" & {braces} [brackets] (parens) -- dashes—dash

### Test_underscore and spaces   here
"""
    
    headings = parse_headings(content)
    
    assert len(headings) == 3
    # Check that commonmark_id is sanitized
    assert headings[0].commonmark_id.lower() == "hello-world"
    assert "_" in headings[2].commonmark_id


def test_parse_headings_multiple_same_level():
    """Test parsing multiple headings at the same level."""
    content = """## First Second Level Heading

Some text.

## Another Second Level Heading

More text.
"""
    
    headings = parse_headings(content)
    
    assert len(headings) == 2
    assert all(h.level == 2 for h in headings)


def test_parse_links_simple():
    """Test parsing a simple markdown file with links."""
    content = """[Google](https://www.google.com)

[GitHub Local Link](./some-file.md#section)

[Relative Link](../other.md)

[Anchor Only](#top-anchor)

![Image Link](./images/logo.png)

[Email Link](mailto:test@example.com)
"""
    
    links = parse_links(content)
    
    assert len(links) == 6
    assert isinstance(links[0], Link)
    assert links[0].text == "Google"
    assert links[0].url == "https://www.google.com"
    assert links[0].line_number == 1


def test_parse_links_no_text_links():
    """Test parsing brackets without text (URL only)."""
    content = """[](https://example.com)

[Text](./file.md)
"""
    
    links = parse_links(content)
    
    assert len(links) == 2
    assert links[0].text == ""
    assert links[1].text == "Text"


def test_parse_links_same_line_multiple():
    """Test multiple links on same line."""
    content = """[Link A](url1) and [Link B](url2) together.
"""
    
    links = parse_links(content)
    
    assert len(links) == 2
    assert links[0].line_number == 1
    assert links[1].line_number == 1


def test_sanitize_heading_anchor_basic():
    """Test basic anchor sanitization."""
    result = sanitize_heading_anchor("# Hello World")
    assert result.text == "# Hello World"
    assert result.commonmark_id == "hello-world"


def test_sanitize_heading_anchor_special_chars():
    """Test anchor sanitization with special characters."""
    result = sanitize_heading_anchor("# Foo @ Bar & Baz")
    assert result.text == "# Foo @ Bar & Baz"
    assert result.commonmark_id == "foo-bar-baz"


def test_sanitize_heading_anchor_duplicates():
    """Test duplicate heading detection."""
    result1 = sanitize_heading_anchor("# Same Title")
    result2 = sanitize_heading_anchor("# SAME TITLE")
    
    # Should return same ID for duplicates
    assert result1.commonmark_id == "same-title"
    assert result2.commonmark_id == "same-title-2"


def test_sanitize_heading_anchor_unicode():
    """Test anchor sanitization with unicode characters."""
    result = sanitize_heading_anchor("# 你好世界")
    assert result.text == "# 你好世界"
    # Unicode is preserved but transliterated to ASCII
    assert len(result.commonmark_id) > 0


def test_sanitize_heading_anchor_empty():
    """Test anchor sanitization of empty heading."""
    content = "# \n"
    result = sanitize_heading_anchor(content)
    
    assert result.text.strip() == ""
    # Empty heading should not generate an ID or handle gracefully


if __name__ == "__main__":
    test_parse_headings_simple()
    print("✓ test_parse_headings_simple")
    
    test_parse_headings_with_special_chars()
    print("✓ test_parse_headings_with_special_chars")
    
    test_parse_headings_multiple_same_level()
    print("✓ test_parse_headings_multiple_same_level")
    
    test_parse_links_simple()
    print("✓ test_parse_links_simple")
    
    test_parse_links_no_text_links()
    print("✓ test_parse_links_no_text_links")
    
    test_parse_links_same_line_multiple()
    print("✓ test_parse_links_same_line_multiple")
    
    test_sanitize_heading_anchor_basic()
    print("✓ test_sanitize_heading_anchor_basic")
    
    test_sanitize_heading_anchor_special_chars()
    print("✓ test_sanitize_heading_anchor_special_chars")
    
    test_sanitize_heading_anchor_duplicates()
    print("✓ test_sanitize_heading_anchor_duplicates")
    
    test_sanitize_heading_anchor_unicode()
    print("✓ test_sanitize_heading_anchor_unicode")
    
    test_sanitize_heading_anchor_empty()
    print("✓ test_sanitize_heading_anchor_empty")
    
    print("\nAll parser tests passed!")
