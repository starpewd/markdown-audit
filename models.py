"""Data models for Markdown audit results."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Literal


class ProblemType(Enum):
    """Types of problems detected in Markdown files."""
    BROKEN_LINK = "broken-link"
    OUTSIDE_ROOT_LINK = "outside-root-link"
    MISSING_HEADING = "missing-heading"
    MISSING_QUERY_FRAGMENT = "missing-query-fragment"
    CIRCULAR_LINK = "circular-link"


class Severity(Enum):
    """Severity levels for detected problems."""
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Location:
    """Represents a location in a Markdown file."""
    path: str
    line: int

    def __repr__(self) -> str:
        return f"Location(path={self.path!r}, line={self.line})"


@dataclass(frozen=True)
class Heading:
    """Represents an ATX heading in a Markdown file."""
    text: str
    anchors: list[str]
    lines: list[int]

    def __hash__(self) -> int:
        return hash((self.text, tuple(self.anchors)))


@dataclass(frozen=True)
class Link:
    """Represents a link found in Markdown content."""
    path: str  # Resolved path
    link_text: str | None
    image: bool
    line: int

    def __hash__(self) -> int:
        return hash((self.path, self.link_text, self.image, self.line))


@dataclass(frozen=True)
class Problem:
    """Represents a detected problem in a Markdown file."""
    problem_type: ProblemType
    location: Location
    message: str
    expected: str | None = None  # Expected value (file name, heading, fragment, etc.)

    def __hash__(self) -> int:
        return hash((self.problem_type, self.location))


@dataclass(frozen=True)
class AuditResult:
    """Complete audit result for a directory."""
    path: str
    problems: list[Problem] = field(default_factory=list)
    headings: dict[str, Heading] = field(default_factory=dict)

    def add_problem(self, problem: Problem) -> None:
        """Add a problem to this result."""
        self.problems.append(problem)

    def has_problems(self) -> bool:
        """Check if there are any problems."""
        return len(self.problems) > 0


@dataclass(frozen=True)
class ScanResult:
    """Complete scan result for all files."""
    path: str
    results: dict[str, AuditResult] = field(default_factory=dict)

    def get_result(self, rel_path: str) -> AuditResult | None:
        """Get audit result for a specific file by relative path."""
        return self.results.get(rel_path)

    def find_problems(self, problem_type: ProblemType) -> list[Problem]:
        """Find all problems of a specific type."""
        problems = []
        for result in self.results.values():
            problems.extend([p for p in result.problems if p.problem_type == problem_type])
        return problems

    def has_problems(self) -> bool:
        """Check if any problems exist."""
        return any(result.has_problems() for result in self.results.values())
