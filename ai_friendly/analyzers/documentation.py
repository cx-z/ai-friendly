"""Documentation Analyzer: CLAUDE.md, quartet, docstrings, README."""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Tuple

from ..models import CheckScore, Finding, Severity
from ..parsers import get_parser
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config
    from ..models import FileInfo, ModuleMetadata


@register_analyzer
class DocumentationAnalyzer(Analyzer):
    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        findings: List[Finding] = []

        # Check 1.1: CLAUDE.md presence
        claude_score = 1.0 if metadata.has_claude_md else 0.0
        if not metadata.has_claude_md:
            findings.append(Finding(
                check_id="discoverability.claude_md",
                severity=Severity.CRITICAL,
                file=None,
                line=None,
                value=False,
                threshold=None,
                message="No CLAUDE.md found at module root",
                suggestion="Create CLAUDE.md with module overview, key classes, and conventions",
                category="discoverability",
            ))

        # Check 1.2: AGENTS.md presence (scored independently)
        agents_score = 1.0 if metadata.has_agents_md else (0.5 if not metadata.has_claude_md else 0.0)
        if not metadata.has_agents_md and metadata.has_claude_md:
            findings.append(Finding(
                check_id="discoverability.agents_md",
                severity=Severity.WARNING,
                file=None,
                line=None,
                value=False,
                threshold=None,
                message="CLAUDE.md exists but AGENTS.md symlink is missing",
                suggestion="Create symlink: ln -s CLAUDE.md AGENTS.md",
                category="discoverability",
            ))

        # Check 2.1: Documentation quartet
        present = sum(1 for v in metadata.doc_quartet.values() if v)
        total_quartet = len(metadata.doc_quartet)
        quartet_score = present / total_quartet if total_quartet > 0 else 0.0
        missing = [k for k, v in metadata.doc_quartet.items() if not v]
        if missing:
            findings.append(Finding(
                check_id="discoverability.doc_quartet",
                severity=Severity.WARNING if len(missing) <= 2 else Severity.CRITICAL,
                file=None,
                line=None,
                value=present,
                threshold=total_quartet,
                message=f"Documentation quartet incomplete: missing {', '.join(missing)}",
                suggestion=f"Create docs/ directory with {', '.join(missing)}",
                category="discoverability",
            ))

        # Check 3.4: README presence
        readme_score = 1.0 if metadata.has_readme else 0.0
        if not metadata.has_readme:
            findings.append(Finding(
                check_id="discoverability.readme",
                severity=Severity.WARNING,
                file=None,
                line=None,
                value=False,
                threshold=None,
                message="No README.md found at module root",
                suggestion="Create README.md with module purpose, setup, and usage",
                category="discoverability",
            ))

        # Check 2.2: Docstring coverage
        funcs_with_docs = 0
        total_public_funcs = 0
        types_with_docs = 0
        total_public_types = 0

        for fi in files:
            parser = get_parser(fi.language)
            if not parser:
                continue
            functions = parser.extract_functions(fi)
            for fn in functions:
                if fn.is_public:
                    total_public_funcs += 1
                    if fn.has_doc_comment:
                        funcs_with_docs += 1

            tw, tt = parser.count_public_types_without_docs(fi)
            types_with_docs += tw
            total_public_types += tt

        total_documented = funcs_with_docs + types_with_docs
        total_public = total_public_funcs + total_public_types
        doc_coverage = total_documented / total_public if total_public > 0 else 1.0

        if doc_coverage < 0.5:
            findings.append(Finding(
                check_id="documentation.docstring_coverage",
                severity=Severity.CRITICAL,
                file=None,
                line=None,
                value=f"{doc_coverage:.0%}",
                threshold=0.5,
                message=f"Docstring coverage is {doc_coverage:.0%} ({total_documented}/{total_public} public APIs documented)",
                suggestion="Add /// documentation to public functions and types",
                category="documentation",
            ))
        elif doc_coverage < 0.8:
            findings.append(Finding(
                check_id="documentation.docstring_coverage",
                severity=Severity.WARNING,
                file=None,
                line=None,
                value=f"{doc_coverage:.0%}",
                threshold=0.8,
                message=f"Docstring coverage is {doc_coverage:.0%} ({total_documented}/{total_public} public APIs documented)",
                suggestion="Improve documentation coverage for public APIs",
                category="documentation",
            ))

        scores = [
            CheckScore("discoverability.claude_md", claude_score, "discoverability",
                        "CLAUDE.md " + ("present" if metadata.has_claude_md else "missing")),
            CheckScore("discoverability.agents_md", agents_score, "discoverability",
                        "AGENTS.md " + ("present" if metadata.has_agents_md else "missing")),
            CheckScore("discoverability.doc_quartet", quartet_score, "discoverability",
                        f"{present}/{total_quartet} documentation files present"),
            CheckScore("discoverability.readme", readme_score, "discoverability",
                        "README.md " + ("present" if metadata.has_readme else "missing")),
            CheckScore("documentation.docstring_coverage", doc_coverage, "documentation",
                        f"{total_documented}/{total_public} public APIs documented ({doc_coverage:.0%})"),
        ]

        return findings, scores
