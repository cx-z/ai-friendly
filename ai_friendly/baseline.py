"""Baseline comparison and delta reporting."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from .models import CategoryScore, Delta


def load_baseline(path: str) -> Optional[Dict[str, Any]]:
    """Load a previous report JSON as baseline."""
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def compute_delta(
    current_overall: float,
    current_categories: Dict[str, CategoryScore],
    baseline: Optional[Dict[str, Any]],
) -> Optional[Delta]:
    """Compute the score delta between current run and baseline."""
    if baseline is None:
        return None

    scores = baseline.get("scores", {})
    baseline_overall = scores.get("overall", 0.0)
    baseline_cats = scores.get("categories", {})
    baseline_date = baseline.get("metadata", {}).get("timestamp", "unknown")

    cat_changes: Dict[str, float] = {}
    for cat_name, cat_score in current_categories.items():
        old = baseline_cats.get(cat_name, {}).get("score", 0.0)
        cat_changes[cat_name] = cat_score.score - old

    return Delta(
        baseline_date=baseline_date,
        overall_change=current_overall - baseline_overall,
        category_changes=cat_changes,
    )
