"""Score aggregation: per-check -> per-category -> overall, with grade mapping."""

from __future__ import annotations

from typing import Dict, List

from .config import Config
from .models import CategoryScore, CheckScore, Grade

CATEGORY_CHECK_MAP: Dict[str, List[str]] = {
    "discoverability": [
        "discoverability.claude_md",
        "discoverability.agents_md",
        "discoverability.doc_quartet",
        "discoverability.readme",
        "discoverability.ab_test_docs",
    ],
    "readability": [
        "readability.file_size",
        "readability.function_length",
        "readability.complexity",
        "readability.parameter_count",
        "readability.nesting_depth",
        "readability.dead_code",
    ],
    "type_safety": [
        "type_safety.type_annotations",
        "type_safety.magic_values",
        "type_safety.error_handling",
        "type_safety.naming_descriptiveness",
        "type_safety.naming_convention",
        "type_safety.short_names",
        "type_safety.force_unwrap",
        "type_safety.empty_catch",
    ],
    "documentation": [
        "documentation.docstring_coverage",
    ],
    "testability": [
        "testability.test_presence",
    ],
    "safety": [
        "safety.secrets",
        "safety.pii",
        "safety.dependency_pinning",
        "safety.import_clarity",
    ],
}


def aggregate_scores(
    check_scores: List[CheckScore], config: Config
) -> tuple[Dict[str, CategoryScore], float, Grade]:
    """Aggregate check scores into category scores and an overall score.

    Returns (categories, overall_score, grade).
    """
    score_map: Dict[str, CheckScore] = {}
    for cs in check_scores:
        score_map[cs.check_id] = cs

    custom_by_category: Dict[str, List[str]] = {}
    for cs in check_scores:
        if cs.check_id not in {cid for ids in CATEGORY_CHECK_MAP.values() for cid in ids}:
            custom_by_category.setdefault(cs.category, []).append(cs.check_id)

    categories: Dict[str, CategoryScore] = {}

    for cat_name, check_ids in CATEGORY_CHECK_MAP.items():
        weight = config.weights.get(cat_name, 0.0)
        all_ids = list(check_ids) + custom_by_category.pop(cat_name, [])
        relevant = [score_map[cid] for cid in all_ids if cid in score_map]

        if relevant:
            avg = sum(cs.score for cs in relevant) / len(relevant)
        else:
            avg = 1.0

        cat_score = min(max(avg * 100, 0.0), 100.0)

        summaries = [cs.details for cs in relevant if cs.details]
        summary = "; ".join(summaries[:3])

        categories[cat_name] = CategoryScore(
            name=cat_name,
            score=cat_score,
            weight=weight,
            check_scores=relevant,
            summary=summary,
        )

    overall = sum(
        cat.score * cat.weight for cat in categories.values()
    )
    overall = min(max(overall, 0.0), 100.0)

    grade = Grade.from_score(overall)

    return categories, overall, grade
