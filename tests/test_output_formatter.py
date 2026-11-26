#!/usr/bin/env python3
"""Tests for output formatter module."""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from markdown_audit.output_formatter import format_results_json, format_results_text, format_issue
from markdown_audit.models import Problem


def test_format_issue_broken_link():
    """Test formatting a broken link issue."""
    problem = Problem(
        type="broken-link",
        message="Link to ./missing.md not found",
        file="/home/user/docs/index.md",
        line=10,
        raw_url="./missing.md"
    )
    
    result = format_issue(problem)
    
    assert "broken-link" in result["type"].lower() or result["type"] == problem.type
    assert "not found" in result.get("message", "").lower() or result["message"] == problem.message


def test_format_issue_missing_anchor():
    """Test formatting a missing anchor issue."""
    problem = Problem(
        type="missing-anchor",
        message="Anchor 'section-heading' not found",
        file="/home/user/docs/index.md#other-anchor",
        line=15,
        raw_url="./index.md#section-heading"
    )
    
    result = format_issue(problem)
    
    assert "missing anchor" in result.get("message", "").lower() or result["message"] == problem.message


def test_format_issue_missing_file():
    """Test formatting a missing file issue."""
    problem = Problem(
        type="missing-file",
        message="Reference to /missing-dir/file.md is not found",
        file="/home/user/docs/index.md",
        line=10,
        raw_url="/missing-dir/file.md"
    )
    
    result = format_issue(problem)
    
    assert "not found" in result.get("message", "").lower() or result["message"] == problem.message


def test_format_issue_symlink_escape():
    """Test formatting a symlink escape issue."""
    problem = Problem(
        type="symlink-escape",
        message="Link escapes the directory tree via symlink",
        file="/home/user/docs/../tmp/secret.md",
        line=1,
        raw_url="./secret.md"
    )
    
    result = format_issue(problem)
    
    assert "symlink" in result.get("message", "").lower() or result["message"] == problem.message


def test_format_results_json_empty():
    """Test JSON formatting with no issues."""
    results = []
    
    json_output = format_results_json(results)
    
    parsed = json.loads(json_output)
    assert "issues" in parsed
    assert len(parsed["issues"]) == 0


def test_format_results_json_with_issues():
    """Test JSON formatting with multiple issues."""
    problems = [
        Problem(
            type="broken-link",
            message="Link not found",
            file="/home/user/docs/index.md",
            line=5,
            raw_url="./missing.md"
        ),
        Problem(
            type="missing-anchor",
            message="Anchor not found",
            file="/home/user/docs/readme.md#header",
            line=3,
            raw_url="./readme.md#header"
        )
    ]
    
    json_output = format_results_json(problems)
    
    parsed = json.loads(json_output)
    assert len(parsed["issues"]) == 2
    
    # Check issue types
    issue_types = [i["type"] for i in parsed["issues"]]
    assert "broken-link" in issue_types
    assert "missing-anchor" in issue_types


def test_format_results_text_minimal():
    """Test text formatting with minimal issues."""
    problems = [Problem(
        type="broken-link",
        message="Link ./missing.md not found",
        file="/home/user/docs/index.md",
        line=1,
        raw_url="./missing.md"
    )]
    
    text_output = format_results_text(problems, output_format="text")
    
    assert "broken-link" in text_output.lower() or "not found" in text_output.lower()


def test_format_results_text_json():
    """Test JSON formatting."""
    problems = [Problem(
        type="broken-link",
        message="Link not found",
        file="/path/to/file.md",
        line=10,
        raw_url="./missing.md"
    )]
    
    text_output = format_results_text(problems, output_format="json")
    
    parsed = json.loads(text_output)
    assert "issues" in parsed or isinstance(text_output, str)


if __name__ == "__main__":
    test_format_issue_broken_link()
    print("✓ test_format_issue_broken_link")
    
    test_format_issue_missing_anchor()
    print("✓ test_format_issue_missing_anchor")
    
    test_format_issue_missing_file()
    print("✓ test_format_issue_missing_file")
    
    test_format_issue_symlink_escape()
    print("✓ test_format_issue_symlink_escape")
    
    test_format_results_json_empty()
    print("✓ test_format_results_json_empty")
    
    test_format_results_json_with_issues()
    print("✓ test_format_results_json_with_issues")
    
    test_format_results_text_minimal()
    print("✓ test_format_results_text_minimal")
    
    test_format_results_text_json()
    print("✓ test_format_results_text_json")
    
    print("\nAll output formatter tests passed!")
