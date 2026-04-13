"""Base analyzer interface."""

from __future__ import annotations

from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from ..config import Config
    from ..models import CheckScore, FileInfo, Finding, ModuleMetadata


class Analyzer:
    """Base class for all analyzers.

    Each analyzer produces findings (issues) and check scores (0.0-1.0)
    for its associated checks.
    """

    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> tuple[List["Finding"], List["CheckScore"]]:
        raise NotImplementedError
