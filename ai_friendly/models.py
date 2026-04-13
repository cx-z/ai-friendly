"""Core data models for findings, scores, and reports."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class Severity(enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class Grade(enum.Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    F = "F"

    @classmethod
    def from_score(cls, score: float) -> "Grade":
        if score >= 90:
            return cls.A
        if score >= 75:
            return cls.B
        if score >= 60:
            return cls.C
        if score >= 40:
            return cls.D
        return cls.F

    @property
    def description(self) -> str:
        return {
            Grade.A: "Excellent -- AI can work effectively with minimal friction",
            Grade.B: "Good -- minor improvements would help AI performance",
            Grade.C: "Fair -- several areas need attention for reliable AI use",
            Grade.D: "Poor -- significant barriers to AI comprehension",
            Grade.F: "Critical -- AI will likely hallucinate or produce incorrect changes",
        }[self]


@dataclass
class Finding:
    """A single issue detected by an analyzer."""

    check_id: str
    severity: Severity
    file: Optional[str]
    line: Optional[int]
    value: Any
    threshold: Optional[float]
    message: str
    suggestion: str
    category: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.check_id,
            "severity": self.severity.value,
            "file": self.file,
            "line": self.line,
            "value": self.value,
            "threshold": self.threshold,
            "message": self.message,
            "suggestion": self.suggestion,
            "category": self.category,
        }


@dataclass
class CheckScore:
    """Score for a single check (0.0 to 1.0)."""

    check_id: str
    score: float
    category: str
    details: str = ""


@dataclass
class CategoryScore:
    """Aggregated score for one category."""

    name: str
    score: float
    weight: float
    check_scores: List[CheckScore] = field(default_factory=list)
    summary: str = ""


@dataclass
class Delta:
    """Score change relative to a baseline."""

    baseline_date: Optional[str]
    overall_change: float
    category_changes: Dict[str, float] = field(default_factory=dict)


@dataclass
class Report:
    """Complete analysis report."""

    tool_version: str
    timestamp: str
    target_path: str
    languages: Dict[str, float]
    file_count: int
    overall_score: float
    grade: Grade
    categories: Dict[str, CategoryScore]
    findings: List[Finding]
    delta: Optional[Delta] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "$schema": "ai-friendly-report/v1",
            "metadata": {
                "tool_version": self.tool_version,
                "timestamp": self.timestamp,
                "target_path": self.target_path,
                "languages": self.languages,
                "file_count": self.file_count,
            },
            "scores": {
                "overall": round(self.overall_score, 1),
                "grade": self.grade.value,
                "categories": {
                    name: {"score": round(cat.score, 1), "weight": cat.weight}
                    for name, cat in self.categories.items()
                },
            },
            "findings": [f.to_dict() for f in self.findings],
        }
        if self.delta:
            result["delta"] = {
                "baseline_date": self.delta.baseline_date,
                "overall_change": round(self.delta.overall_change, 1),
                "category_changes": {
                    k: round(v, 1) for k, v in self.delta.category_changes.items()
                },
            }
        return result


@dataclass
class FileInfo:
    """Metadata about a single source file."""

    path: str
    relative_path: str
    language: str
    line_count: int
    content: str


@dataclass
class ModuleMetadata:
    """Metadata about the scanned module/folder."""

    root_path: str
    has_claude_md: bool
    has_agents_md: bool
    has_readme: bool
    has_podspec: bool
    doc_quartet: Dict[str, bool]
    test_directories: List[str]
    languages: Dict[str, int]
