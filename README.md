# md-audit - Markdown Link Audit Tool

A recursive scanning tool that audits Markdown files for broken links, missing image files, and validates local references.

## Overview

This tool scans directories or multiple Markdown files to identify:
- Broken local relative links (images and internal links)
- Missing image files referenced by `![](url)` syntax
- External URL references (logged but not flagged as errors)
- Duplicate heading anchors

## Requirements

- Python 3.11+
- No external dependencies (standard library only)

## Installation

No installation required - run directly with Python:

```bash
python3 -m markdown_audit.main <path> [options]
```

Or add to your PATH:

```bash
# Make it executable
mkdir -p ~/.bin
ln -s /path/to/markdown-audit/markdown_audit/main.py ~/.bin/md-audit
chmod +x ~/.bin/md-audit
```

## Usage

```bash
md-audit <MARKDOWN_DIR_OR_FILE> [MARKDOWN_DIR_OR_FILE ...] [options]
```

### Examples

Scan current directory:
```bash
python3 -m markdown_audit.main . --format text
# or
python3 -m markdown_audit.main src/docs --format json
```

Multiple directories:
```bash
python3 -m markdown_audit.main docs/ reports/ notes/ --format text
```

## Options

- `--format {text,json}`     Output format (default: text)
- `--version`               Show version and exit
- `--help`                  Show help message

### Exit Codes

- **0** - All links valid, no missing anchors
- **1** - Broken or invalid local links found
- **2** - Errors (file not found, parse errors)

## Features

### What it detects

The tool parses Markdown files and identifies:

✅ **Local relative links** - Links like `./other.md`, `../parent/README.md` pointing to missing files  
✅ **Image files** - Missing images in `[![alt](url)]()` syntax  
✅ **External URLs** - Logged separately (not flagged as broken)  
✅ **Reference-style links** - Links using `[text][ref]` format  
✅ **Heading anchors** - Duplicate heading anchors detected  
✅ **Inline links** - Standard `[text](url)` format  

### Output formats

#### Text Format
```
Markdown Audit Report
============================================================

example.md
------------
  [!] images/logo.png
      Reason: missing
      Detail: Target does not exist: images/logo.png
  [!] /absolute/path/to/file.md
      Reason: broken
      Detail: Target does not exist: /absolute/path/to/file.md

============================================================
SUMMARY
============================================================
Files scanned:    1
Broken links:     2
Missing anchors:  0
```

#### JSON Format
```json
{
  "summary": {
    "files_scanned": 1,
    "all_good": false,
    "broken_links_count": 2,
    "missing_anchores_count": 0,
    "issues": [
      {
        "path": "example.md",
        "status": "ok",
        "issues": [
          {
            "type": "broken_link",
            "target": "images/logo.png",
            "reason": "missing"
          }
        ]
      }
    ]
  }
}
```

## Installation (Optional)

```bash
# Add to PATH
mkdir -p ~/.bin
ln -s /path/to/markdown-audit/markdown_audit/main.py ~/.bin/md-audit
chmod +x ~/.bin/md-audit

# Then use as:
md-audit docs/  # instead of python3 -m ...
```

## File Structure

```
markdown-audit/
├── markdown_audit/          # Package directory
│   ├── __init__.py
│   ├── main.py              # CLI entry point
│   └── paths.py             # Path helper utilities
├── parser/                  # Parsing modules
│   └── link_parser.py       # Markdown parsing logic
├── test_samples/            # Sample test files
├── README.md                # This file
└── main.py                  # (can be used as is or moved to package)
```

## Configuration

No configuration needed - the tool works out of the box.

## Notes

- Uses first directory in paths as root for resolving relative links
- Leading `/` in target URLs treated as absolute path resolution
- External URLs are logged but not flagged (you probably don't own those servers)
- Standard CommonMark heading anchor generation

## License

MIT License - feel free to use and modify.
