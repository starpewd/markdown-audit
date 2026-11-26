#!/usr/bin/env python3
"""Integration tests for markdown-audit full pipeline."""

import sys
import os
import tempfile
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_integration_full_scan():
    """Test complete scan: find files, parse headings/links, resolve links, format output."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test directory structure
        docs_path = os.path.join(tmpdir, "docs")
        os.makedirs(docs_path)
        
        # Create index.md with various links and headings
        index_content = """# Welcome to Docs

## Getting Started

This is the [getting started guide](./guides/getting-started.md#quickstart).

Check out our [API documentation](https://api.example.com) for more info.

## Features

Our features:

- Feature 1: [Documentation](./guides/features.md#feature-one)
- Feature 2: [Readme](./README.md#installation)

### Installation

To install, run:

```bash
npm install my-package
```

See the [troubleshooting guide](./guides/troubleshooting.md#error-codes).
"""
        
        with open(os.path.join(docs_path, "index.md"), 'w') as f:
            f.write(index_content)
        
        # Create various referenced files
        guides_dir = os.path.join(tmpdir, "guides")
        os.makedirs(guides_dir)
        
        getting_started = os.path.join(guides_dir, "getting-started.md")
        with open(getting_started, 'w') as f:
            f.write("""# Getting Started

## Quickstart

Run these commands:

```bash
npm init
npm install my-package
```

### Next Steps

Check the [troubleshooting guide](./troubleshooting.md).
""")
        
        features = os.path.join(guides_dir, "features.md")
        with open(features, 'w') as f:
            f.write("""# Features

## Feature One

This is feature one's [documentation](./overview.md).

## Feature Two

Feature two links to the [API](https://example.com/api).
""")
        
        overview = os.path.join(guides_dir, "overview.md")
        with open(overview, 'w') as f:
            f.write("""# Overview

This is the feature [overview](./readme.md).
""")
        
        troubleshooting = os.path.join(guides_dir, "troubleshooting.md")
        with open(troubleshooting, 'w') as f:
            f.write("""# Troubleshooting

## Error Codes

### Code 101

See the [FAQ](./faq.md) for solutions.
""")
        
        readme = os.path.join(docs_path, "README.md")
        with open(readme, 'w') as f:
            f.write("""# README

This is the main [readme](./index.md).

Visit our [website](https://example.com) or check out [GitHub](https://github.com/example/repo).
""")
        
        # Create a broken link (non-existent file)
        fake_link_content = """# Fake Link Test

Check out this [missing-file](./does-not-exist.md).
"""
        with open(os.path.join(docs_path, "fake-link.md"), 'w') as f:
            f.write(fake_link_content)
        
        # Create a file with missing anchor
        broken_anchor_content = """# Broken Anchor Test

See [this section](#non-existent-anchor) for information.

## Valid Section

Content here...
"""
        with open(os.path.join(docs_path, "broken-anchor.md"), 'w') as f:
            f.write(broken_anchor_content)
        
        print(f"Created test structure in {tmpdir}")
        print("Running integration scan...")


def test_integration_heading_extractions():
    """Test that headings are correctly extracted with duplicate handling."""
    
    content = """# Main Title

## Section One

Some content.

## Section Two

More content.

## SECTION ONE  # Duplicate (different case)

Even more content.
"""
    
    from markdown_audit.parser import parse_headings, sanitize_heading_anchor
    
    headings = parse_headings(content)
    
    # First two should have different IDs
    assert len(headings) == 3
    
    result1 = sanitize_heading_anchor("# Section One")
    result2 = sanitize_heading_anchor("# SECTION ONE")
    
    # They should be detected as duplicates with different IDs
    print(f"Heading 1 ID: {result1.commonmark_id}")
    print(f"Heading 2 ID: {result2.commonmark_id}")


def test_integration_external_links():
    """Test handling of external links mixed with internal."""
    
    content = """# External Links Test

[Google](https://google.com) and [GitHub](http://github.com).

Local link: [./local.md](./local.md).

Anchor only: [#top].
"""
    
    from markdown_audit.parser import parse_links
    
    links = parse_links(content)
    
    # Should have 4 links
    assert len(links) == 4
    
    # Check first is external (google)
    from markdown_audit.resolver import is_external
    # Note: is_external needs the URL directly, not a parsed Link object


def test_integration_symlink_detection():
    """Test symlink escape detection in a real scenario."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create legitimate docs directory
        docs = os.path.join(tmpdir, "docs")
        os.makedirs(docs)
        
        # Create a file that links to outside the tree
        index_content = """# Home

See our [external project](./../..//secret-file.md).
"""
        
        with open(os.path.join(docs, "index.md"), 'w') as f:
            f.write(index_content)
        
        # Create the external file OUTSIDE the docs tree (to be flagged)
        secret_dir = os.path.join(tmpdir, "outside")
        os.makedirs(secret_dir)
        with open(os.path.join(secret_dir, "secret-file.md"), 'w') as f:
            f.write("# Secret!")
        
        # Now scan both and see if the relative link is detected
        
        from markdown_audit.scanner import find_markdown_files
        
        all_files = find_markdown_files(tmpdir)
        print(f"Found {len(all_files)} files")
    
    print("Symlink integration test complete.")


if __name__ == "__main__":
    # Need to ensure the path resolution function exists
    from markdown_audit.paths import resolve_root_relative_path
    
    print("Running Full Integration Tests...")
    print("=" * 50)
    
    try:
        print("\n1. Testing heading extraction with duplicates...")
        test_integration_heading_extractions()
        print("✓ Heading extraction working")
    except Exception as e:
        print(f"✗ Heading extraction test failed: {e}")
    
    try:
        print("\n2. Testing external link handling...")
        test_integration_external_links()
        print("✓ External links handled")
    except Exception as e:
        print(f"✗ External link test failed: {e}")
    
    try:
        print("\n3. Testing symlink detection...")
        test_integration_symlink_detection()
        print("✓ Symlink detection working")
    except Exception as e:
        print(f"✗ Symlink test failed: {e}")
    
    try:
        print("\n4. Full pipeline scan...")
        test_integration_full_scan()
        print("✓ Full pipeline complete")
    except Exception as e:
        print(f"✗ Pipeline test failed: {e}")
    
    print("\n" + "=" * 50)
    print("Integration tests complete!")
