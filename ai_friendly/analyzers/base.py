"""Base analyzer interface with auto-registration."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, List, Type

if TYPE_CHECKING:
    from ..config import Config
    from ..models import CheckScore, FileInfo, Finding, ModuleMetadata

_ANALYZER_REGISTRY: List[Type["Analyzer"]] = []


class Analyzer(ABC):
    """Base class for all analyzers.

    Each analyzer produces findings (issues) and check scores (0.0-1.0)
    for its associated checks.
    """

    @abstractmethod
    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> tuple[List["Finding"], List["CheckScore"]]:
        ...


def register_analyzer(cls: Type[Analyzer]) -> Type[Analyzer]:
    """Class decorator that auto-registers an analyzer."""
    _ANALYZER_REGISTRY.append(cls)
    return cls


def get_all_analyzers() -> List[Type[Analyzer]]:
    """Return all registered analyzer classes."""
    return list(_ANALYZER_REGISTRY)
