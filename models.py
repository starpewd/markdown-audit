"""Data models for Markdown audit results."""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum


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


class LinkRefState(Enum):
    """Reference-resolution state of a Link.

    Distinguishes the different Markdown states that can produce an empty
    URL:

    - ``OK`` — resolved (or no reference involved).
    - ``UNDEFINED`` — reference-style link whose definition cannot be found.
    - ``EMPTY`` — explicitly defined inline destination that is empty
      (``[text]()``), which is a valid empty href, not a missing reference.
    """
    OK = "ok"
    UNDEFINED = "undefined"
    EMPTY = "empty"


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
    text: str = ""
    level: int = 0
    anchors: list[str] = field(default_factory=list)   # CommonMark anchor ids (unique)
    lines: list[int] = field(default_factory=list)     # Source line numbers
    slug: str = ""                                     # Raw normalized slug (pre-dedup)

    @property
    def line_number(self) -> int:
        """First source line of the heading."""
        return self.lines[0] if self.lines else 0

    @property
    def commonmark_id(self) -> str:
        """First anchor (the canonical CommonMark-style id)."""
        return self.anchors[0] if self.anchors else ""

    def __hash__(self) -> int:
        return hash((self.text, tuple(self.anchors), self.level, self.slug))


@dataclass(frozen=True)
class Link:
    """Represents a link found in Markdown content."""
    path: str = ""                                      # Raw URL/target
    text: str = ""                                      # Inline text of the link
    image: bool = False                                  # True if ![image]
    line_number: int = 0
    ref_state: LinkRefState = LinkRefState.OK

    def __hash__(self) -> int:
        return hash((self.path, self.text, self.image, self.line_number, self.ref_state))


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
