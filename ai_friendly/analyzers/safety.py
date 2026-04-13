"""Safety Analyzer: secrets, PII, hardcoded credentials."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, List, Tuple

from ..models import CheckScore, Finding, Severity
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config
    from ..models import FileInfo, ModuleMetadata

_SECRET_PATTERNS = [
    (re.compile(r"""(?:api[_-]?key|apikey)\s*[:=]\s*["']([a-zA-Z0-9_\-]{16,})["']""", re.IGNORECASE), "API key"),
    (re.compile(r"""(?:secret|token|password|passwd|pwd)\s*[:=]\s*["']([^\s'"]{8,})["']""", re.IGNORECASE), "Secret/token"),
    (re.compile(r"""(?:private[_-]?key)\s*[:=]\s*["']([^\s'"]{16,})["']""", re.IGNORECASE), "Private key"),
    (re.compile(r"""sk_live_[a-zA-Z0-9]{20,}"""), "Stripe live key"),
    (re.compile(r"""sk_test_[a-zA-Z0-9]{20,}"""), "Stripe test key"),
    (re.compile(r"""-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"""), "PEM private key"),
    (re.compile(r"""ghp_[a-zA-Z0-9]{36,}"""), "GitHub personal access token"),
    (re.compile(r"""AKIA[0-9A-Z]{16}"""), "AWS access key"),
]

_PII_PATTERNS = [
    (re.compile(r"""(?<![.\w@])[\w.+-]+@[\w-]+\.[\w.-]+(?![.\w])"""), "Email address"),
    (re.compile(r"""\b\d{3}[-.]?\d{2}[-.]?\d{4}\b"""), "Possible SSN"),
]

_FALSE_POSITIVE_CONTEXTS = re.compile(
    r"(?:placeholder|example|test|mock|dummy|sample|template|format|regex|pattern|"
    r"kSecAttr|keychain|NSLocalizedString|localized|i18n|l10n|Regex|#selector|"
    r"@testable|XCTest|describe\(|it\(|expect\()",
    re.IGNORECASE,
)


def _mask_value(value: str) -> str:
    if len(value) <= 8:
        return value[:2] + "****"
    return value[:4] + "****" + value[-4:]


@register_analyzer
class SafetyAnalyzer(Analyzer):
    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        findings: List[Finding] = []
        secret_count = 0
        pii_count = 0

        for fi in files:
            for i, line in enumerate(fi.content.split("\n"), 1):
                stripped = line.strip()
                if stripped.startswith("//") or stripped.startswith("*") or stripped.startswith("///"):
                    continue
                if _FALSE_POSITIVE_CONTEXTS.search(stripped):
                    continue

                for pattern, label in _SECRET_PATTERNS:
                    if pattern.search(stripped):
                        secret_count += 1
                        findings.append(Finding(
                            check_id="safety.secrets",
                            severity=Severity.CRITICAL,
                            file=fi.relative_path,
                            line=i,
                            value=label,
                            threshold=0,
                            message=f"Potential {label} detected",
                            suggestion="Move to Keychain, environment variable, or secure config",
                            category="safety",
                        ))
                        break

                for pattern, label in _PII_PATTERNS:
                    if pattern.search(stripped):
                        pii_count += 1
                        findings.append(Finding(
                            check_id="safety.pii",
                            severity=Severity.WARNING,
                            file=fi.relative_path,
                            line=i,
                            value=label,
                            threshold=0,
                            message=f"Potential {label} in source code",
                            suggestion="Remove PII from source code; use anonymized test data",
                            category="safety",
                        ))
                        break

        secret_score = 1.0 if secret_count == 0 else 0.0
        pii_score = max(0.0, 1.0 - pii_count * 0.1)

        scores = [
            CheckScore("safety.secrets", secret_score, "safety",
                        f"{secret_count} potential secrets found"),
            CheckScore("safety.pii", pii_score, "safety",
                        f"{pii_count} potential PII instances found"),
        ]

        return findings, scores
