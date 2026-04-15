"""Configuration loader for .ai-friendly.yml."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import yaml

VALID_CATEGORIES = frozenset({
    "discoverability", "readability", "type_safety",
    "documentation", "testability", "safety",
})

VALID_SEVERITIES = frozenset({
    "info", "warning", "medium", "critical", "high",
})


@dataclass
class ABTestConfig:
    """Configuration for the AB Test / feature flag analyzer."""

    enabled: bool = True
    extra_patterns: List[str] = field(default_factory=list)


@dataclass
class CustomCheck:
    id: str
    pattern: str
    require_doc_comment: bool = False
    severity: str = "medium"
    message: str = ""
    category: str = "discoverability"


@dataclass
class Config:
    """Parsed tool configuration."""

    weights: Dict[str, float] = field(default_factory=lambda: {
        "discoverability": 0.25,
        "readability": 0.25,
        "type_safety": 0.20,
        "documentation": 0.15,
        "testability": 0.10,
        "safety": 0.05,
    })
    thresholds: Dict[str, int] = field(default_factory=lambda: {
        "file_lines_warning": 400,
        "file_lines_critical": 800,
        "function_lines_warning": 50,
        "function_lines_critical": 100,
        "complexity_warning": 10,
        "complexity_critical": 20,
        "parameter_count_warning": 5,
        "parameter_count_critical": 8,
        "nesting_depth_warning": 4,
        "nesting_depth_critical": 6,
    })
    exclude: List[str] = field(default_factory=lambda: [
        "Vendors/**",
        "**/*Generated*",
        "**/Pods/**",
    ])
    ab_test: ABTestConfig = field(default_factory=ABTestConfig)
    custom_checks: List[CustomCheck] = field(default_factory=list)


def load_config(config_path: Optional[str] = None) -> Config:
    """Load configuration from YAML file, falling back to defaults."""
    config = Config()
    if config_path is None or not os.path.isfile(config_path):
        return config

    with open(config_path, "r", encoding="utf-8") as f:
        raw: Dict[str, Any] = yaml.safe_load(f) or {}

    if "weights" in raw and isinstance(raw["weights"], dict):
        for key, val in raw["weights"].items():
            if key in config.weights and isinstance(val, (int, float)):
                config.weights[key] = float(val)

    if "thresholds" in raw and isinstance(raw["thresholds"], dict):
        for key, val in raw["thresholds"].items():
            if key in config.thresholds and isinstance(val, (int, float)):
                config.thresholds[key] = int(val)

    if "exclude" in raw and isinstance(raw["exclude"], list):
        config.exclude = [str(e) for e in raw["exclude"]]

    if "ab_test" in raw and isinstance(raw["ab_test"], dict):
        ab_raw = raw["ab_test"]
        if "enabled" in ab_raw:
            config.ab_test.enabled = bool(ab_raw["enabled"])
        if "extra_patterns" in ab_raw and isinstance(ab_raw["extra_patterns"], list):
            config.ab_test.extra_patterns = [str(p) for p in ab_raw["extra_patterns"]]

    if "custom_checks" in raw and isinstance(raw["custom_checks"], list):
        for cc in raw["custom_checks"]:
            if isinstance(cc, dict) and "id" in cc and "pattern" in cc:
                severity = cc.get("severity", "medium")
                category = cc.get("category", "discoverability")

                if severity not in VALID_SEVERITIES:
                    print(
                        f"Warning: custom_checks '{cc['id']}' has unknown "
                        f"severity '{severity}', expected one of "
                        f"{sorted(VALID_SEVERITIES)}. Defaulting to 'medium'.",
                        file=sys.stderr,
                    )
                    severity = "medium"

                if category not in VALID_CATEGORIES:
                    print(
                        f"Warning: custom_checks '{cc['id']}' has unknown "
                        f"category '{category}', expected one of "
                        f"{sorted(VALID_CATEGORIES)}. Defaulting to 'discoverability'.",
                        file=sys.stderr,
                    )
                    category = "discoverability"

                config.custom_checks.append(CustomCheck(
                    id=cc["id"],
                    pattern=cc["pattern"],
                    require_doc_comment=cc.get("require_doc_comment", False),
                    severity=severity,
                    message=cc.get("message", ""),
                    category=category,
                ))

    return config
