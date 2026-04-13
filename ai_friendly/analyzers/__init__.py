from .base import Analyzer, get_all_analyzers, register_analyzer

# Import all analyzer modules to trigger @register_analyzer decorators.
from . import (  # noqa: F401
    ab_config,
    ab_test,
    complexity,
    dependency,
    documentation,
    naming,
    safety,
    structure,
    test_presence,
    type_clarity,
)

ALL_ANALYZERS = get_all_analyzers()

__all__ = [
    "Analyzer",
    "register_analyzer",
    "get_all_analyzers",
    "ALL_ANALYZERS",
]
