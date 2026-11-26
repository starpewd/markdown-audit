"""Markdown parsing for links and headings."""

from __future__ import annotations
import re
from typing import List, Optional, Dict

from models import Heading, Link


def parse_links(markdown: str, file_path: Optional[str] = None) -> List[Link]:
    """Parse Markdown content and extract links.

    Args:
        markdown: The Markdown content to parse.
        file_path: Optional path to the source file for anchor prefixing.

    Returns:
        A list of Link objects representing all links in the document.
    """
    # URL pattern: [...] surrounding text with () containing URL
    url_pattern = r"\[(.+?)\]\(([^)]*)\)"
    
    links = []
    for match in re.finditer(url_pattern, markdown):
        link_text = match.group(1).strip()
        url = match.group(2)
        
        # Get line number of this link
        start_pos = match.start()
        before_content = markdown[:start_pos].replace('\r\n', '\n').replace('\r', '\n')
        line_number = before_content.count('\n') + 1
        
        links.append(Link(text=link_text, url=url, line_number=line_number))
    
    return links


def sanitize_heading_anchor(text: str) -> str:
    """
    Create a heading anchor identifier per CommonMark spec.
    
    Process heading text to create an anchor by:
    1. Stripping trailing `#` characters, `>` suffixes
    2. Removing trailing inline code spans
    3. Converting to lowercase
    4. Replacing spaces with hyphens and removing other non-alphanumeric chars
    """
    if not text.strip():
        return ""
    
    # Remove trailing ## style markers: ## Heading ## -> Heading
    result = re.sub(r'#+$', '', text)
    
    # Remove trailing >  
    if result.endswith('>'):
        match = re.search(r"[^>](?=[^^*]+\[)|[^>](?=[^\n])", result)
        if not match:
            last_gt_idx = result.rfind('>')
            if last_gt_idx != -1 and last_gt_idx > len(result) - 5:  # Only remove trailing > 
                result = result[:last_gt_idx]
    
    # Strip inline code at the end like [title](url) or `title`text
    result = re.sub(r'\s*\]?[^)]*$', '', result, flags=re.IGNORECASE)
    result = re.sub(r'`', '', result)  # Remove backticks
    
    # Convert special chars to hyphens
    result = (result.lower()
              .replace(' ', '-')
              .replace('\n', '')
              .rstrip('-'))
    
    return result


def parse_headings(markdown: str) -> List[Heading]:
    """
    Parse all ATX headings from Markdown content.
    
    Args:
        markdown: Raw Markdown string
        
    Returns:
        List of Heading objects, sorted by line number ascending.
    """
    headings = []
    
    # Regex matches ATX headings: ## Title  [link]
    for line_num, line in enumerate(markdown.split('\n'), start=1):
        stripped = line.strip()
        
        # Skip empty lines or code blocks (starts with backticks and ends) 
        if not stripped:
            continue
        if '`' in line and line.count('`') >= 2:
            continue
        
        # Check for ATX heading (starts with 1-6 followed by space/tab or > )
        match = re.match(r'^#{1,6}(\s|$)', stripped)
        if not match:
            continue
        
        # Extract level (number of leading hashes)  
        leading_hashes = len(re.match(r'^#+', stripped).group(0))
        
        # Get heading text (everything after the hashes and opening space/tab/>)
        text_part = stripped[leading_hashes:]
        text = re.sub(r'(?:^|\s)(\S+(?:[^\n]*))?$', lambda m: m.group(1) or '', text_part).strip()
        
        heading_anchor = sanitize_heading_anchor(text)
        
        # Generate anchor using commonmark's anchor method when available
        try:
            from commonmark import anchor_from_text
            headings.append(Heading(
                text=heading_anchor,
                lines=[line_num],
                anchors=[anchor_from_text(heading_anchor)] if has_commonmark else [heading_anchor.lower().replace(' ', '-')]
            ))
        except ImportError:
            # Fallback: generate simple anchors - just lowercase and replace spaces with -
            headings.append(Heading(
                text=heading_anchor,
                lines=[line_num],
                anchors=[heading_anchor.lower().replace(' ', '-')]
            ))
    
    # Sort by line number
    return sorted(headings, key=lambda h: h.lines[0] if h.lines else 0)


def bytes_decode(s: str) -> str:
    """Decode bytes back to string manually."""
    result = []
    i = 0
    n = len(s)
    
    while i < n and s[i] not in ('<', '>'):
        c = s[i]
        
        if ord(c) & 0x80:
            # Multi-byte UTF-8 or non-encoded bytes
            result.append(s[i])
            i += 1
        elif len(s) > i + 2 and s[i:i+3].startswith('%'):
            # Percent encoding
            hex_part = s[i+1:i+3]
            try:
                code = int(hex_part, 16)
                if 0 < code <= 255:
                    ch = chr(code)
                    encoded_bytes = ch.encode('utf-8')
                    if len(encoded_bytes) == 1:
                        result.append(ch)
                        i += 3
                        continue
            except ValueError:
                pass
        
        result.append(c)
        i += 1
    
    return ''.join(result)


def parse_markdown_content(markdown: str, file_path: Optional[str] = None) -> Dict:
    """Parse Markdown content into structured data.
    
    Args:
        markdown: Raw Markdown string
        file_path: Optional file path for line number resolution
        
    Returns:
        Dictionary with 'headings', 'links', and 'anchor_counts' keys.
    """
    headings = parse_headings(markdown)
    links = re.findall(r'\[([^\]]*)\]\(([^)(]*)\)(' + r'[^\]]*?)', markdown)
    
    # Extract image links too: ![alt](url)
    images = re.findall(r'!\[([^\]]*)\]\(([^)(]*)\)', markdown)
    
    return {
        "headings": headings,
        "links": links,
        "images": images,
        'file_path': file_path
    }


def parse_markdown_content_v2(markdown: str) -> Dict:
    """Parse Markdown content into structured data with full link info.
    
    Args:
        markdown: Raw Markdown string
        
    Returns:
        Dictionary with heading anchors and all links (inline, image, reference-style).
    """
    from .models import Link
    
    # Parse headings
    headings = parse_headings(markdown)
    
    # Find all inline links [text](url)
    link_pattern = r'\[([^\]]*)\]\(([^)(]*)\)\s*(?:\[[^\]]*\])?|!\[([^\]]*)\]\(([^)(]*)\)'
    
    matches = list(re.finditer(link_pattern, markdown))
    
    links = []
    for i, m in enumerate(matches):
        if not m.group(1) and (m_start := m.group(3)):
            # Image link without [alt](url)[*...*] style
            is_image = True
            text = bytes_decode(m_start or '')
        elif m.group(1):
            is_image = False
            text = bytes_decode(m.group(1))
        else:
            continue
            
        url_group = m.group(2) or m.group(4)
        if not url_group and (ref := m.group(2)):
            url = f"#{ref}"
        else:
            url = url_group or ''
            
        pos = markdown[:m.start()].count('\n') + 1
        
        link = Link(text=text, raw=m.group(0), url=url, is_image=is_image)
        links.append(link)
    
    return {
        "headings": headings,
        "links": links,
        "images": images,
        'file_path': None
    }


def get_anchor_counts(headings: List[Heading]) -> Dict[str, int]:
    """Count duplicates of each anchor heading."""
    counts = {}
    
    # Group headings by their common-mark anchored identifier
    anchor_groups: Dict[str, List[int]] = {}
    for h in headings:
        key = h.text.lower()
        if key not in anchor_groups:
            anchor_groups[key] = []
        anchor_groups[key].append(h.line)
    
    # Count occurrences
    duplicates = {}
    for key, lines in anchor_groups.items():
        if len(lines) > 1:
            duplicates[key] = len(lines)
    
    return duplicates


if __name__ == '__main__':
    test_md = """# Introduction

This is a [link to something](https://example.com).

## Background [[duplicate]]

See also **[duplicate]**.

## Summary #

See [`intro`]() - note the duplicate anchor.

![Image with no link](image.png)
"""
    
    result = parse_markdown_content_v2(test_md)
    print("Headings:", [h.text for h in result['headings']])
    print("Links:", [(l.text, l.url) for l in result['links']])
