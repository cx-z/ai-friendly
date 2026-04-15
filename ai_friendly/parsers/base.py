"""Language parser abstraction."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Dict, List, Optional

if TYPE_CHECKING:
    from ..models import FileInfo


@dataclass
class FunctionInfo:
    """Extracted metadata about a single function/method."""

    name: str
    start_line: int
    end_line: int
    line_count: int
    parameter_count: int
    has_return_type: bool
    has_doc_comment: bool
    is_public: bool
    max_nesting_depth: int = 0
    has_type_annotations: bool = True
    complexity: int = 1


_PARSERS: Dict[str, "LanguageParser"] = {}


class LanguageParser(ABC):
    """Base class for language-specific parsers."""

    language: str = ""

    @abstractmethod
    def extract_functions(self, file_info: "FileInfo") -> List[FunctionInfo]:
        ...

    @abstractmethod
    def count_public_types_without_docs(self, file_info: "FileInfo") -> tuple[int, int]:
        """Returns (types_with_docs, total_public_types)."""
        ...

    def has_force_unwraps(self, file_info: "FileInfo") -> int:
        return 0

    def count_empty_catch_blocks(self, file_info: "FileInfo") -> int:
        return 0


def register_parser(parser: LanguageParser) -> None:
    _PARSERS[parser.language] = parser


def get_parser(language: str) -> Optional[LanguageParser]:
    return _PARSERS.get(language)


def get_supported_languages() -> frozenset[str]:
    """Return the set of languages that have a registered parser."""
    return frozenset(_PARSERS.keys())
