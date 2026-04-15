"""Regex-based Swift parser for function extraction and analysis."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, List, Tuple

from .base import FunctionInfo, LanguageParser, register_parser

if TYPE_CHECKING:
    from ..models import FileInfo

_FUNC_PATTERN = re.compile(
    r"^(\s*)"
    r"(///[^\n]*\n(?:\s*///[^\n]*\n)*)?"
    r"\s*(?:@\w+(?:\([^)]*\))?\s*)*"
    r"((?:public|open|internal|fileprivate|private)\s+)?"
    r"(?:(?:static|class|override|final|mutating)\s+)*"
    r"(?:func)\s+"
    r"(\w+)"
    r"\s*(?:<[^>]*>)?"
    r"\s*\(([^)]*)\)"
    r"(?:\s*(?:throws|rethrows|async))?"
    r"(?:\s*->\s*(\S[^\{]*))?",
    re.MULTILINE,
)

_INIT_PATTERN = re.compile(
    r"^(\s*)"
    r"(///[^\n]*\n(?:\s*///[^\n]*\n)*)?"
    r"\s*(?:@\w+(?:\([^)]*\))?\s*)*"
    r"((?:public|open|internal|fileprivate|private)\s+)?"
    r"(?:(?:required|convenience|override)\s+)*"
    r"init\??\s*\(([^)]*)\)",
    re.MULTILINE,
)

_TYPE_DECL_PATTERN = re.compile(
    r"^(\s*)"
    r"(///[^\n]*\n(?:\s*///[^\n]*\n)*)?"
    r"\s*((?:public|open)\s+)"
    r"(?:final\s+)?"
    r"(?:class|struct|enum|protocol|actor)\s+"
    r"(\w+)",
    re.MULTILINE,
)

_DOC_COMMENT = re.compile(r"///|/\*\*")

_FORCE_UNWRAP = re.compile(r"(?<!\?\?)\w+!")
_EMPTY_CATCH = re.compile(r"catch\s*(?:\w+\s*)?\{\s*\}", re.DOTALL)


def _count_parameters(params_str: str) -> int:
    params_str = params_str.strip()
    if not params_str:
        return 0
    depth = 0
    count = 1
    for ch in params_str:
        if ch in "(<[":
            depth += 1
        elif ch in ")>]":
            depth -= 1
        elif ch == "," and depth == 0:
            count += 1
    return count


def _find_matching_brace(content: str, start: int) -> int:
    """Find the closing brace matching the opening brace at `start`."""
    depth = 0
    i = start
    in_string = False
    escape_next = False
    while i < len(content):
        ch = content[i]
        if escape_next:
            escape_next = False
            i += 1
            continue
        if ch == "\\":
            escape_next = True
            i += 1
            continue
        if ch == '"' and not in_string:
            if content[i:i + 3] == '"""':
                end = content.find('"""', i + 3)
                i = end + 3 if end != -1 else len(content)
                continue
            in_string = True
        elif ch == '"' and in_string:
            in_string = False
        elif not in_string:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return len(content) - 1


def _compute_nesting_and_complexity(body: str) -> Tuple[int, int]:
    """Compute max nesting depth and cyclomatic complexity of a function body."""
    max_depth = 0
    current_depth = 0
    complexity = 1

    branch_pattern = re.compile(
        r"\b(if|else\s+if|guard|for|while|case|catch|switch)\b"
    )
    logical_pattern = re.compile(r"&&|\|\|")

    for line in body.split("\n"):
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue

        current_depth += stripped.count("{") - stripped.count("}")
        max_depth = max(max_depth, current_depth)

        complexity += len(branch_pattern.findall(stripped))
        complexity += len(logical_pattern.findall(stripped))

    return max_depth, complexity


class SwiftParser(LanguageParser):
    language = "swift"

    def extract_functions(self, file_info: "FileInfo") -> List[FunctionInfo]:
        content = file_info.content
        lines = content.split("\n")
        results: List[FunctionInfo] = []

        for match in _FUNC_PATTERN.finditer(content):
            doc_block = match.group(2)
            access = (match.group(3) or "").strip()
            name = match.group(4)
            params_str = match.group(5) or ""
            return_type = match.group(6)

            start_pos = match.start()
            start_line = content[:start_pos].count("\n") + 1

            brace_pos = content.find("{", match.end())
            if brace_pos == -1:
                continue
            end_pos = _find_matching_brace(content, brace_pos)
            end_line = content[:end_pos].count("\n") + 1
            line_count = end_line - start_line + 1

            body = content[brace_pos:end_pos + 1]
            max_nesting, complexity = _compute_nesting_and_complexity(body)

            is_public = access in ("public", "open")
            has_doc = doc_block is not None and len(doc_block.strip()) > 0
            has_return = (
                return_type is not None
                and return_type.strip() not in ("", "Void", "()")
            )

            results.append(FunctionInfo(
                name=name,
                start_line=start_line,
                end_line=end_line,
                line_count=line_count,
                parameter_count=_count_parameters(params_str),
                has_return_type=has_return,
                has_doc_comment=has_doc,
                is_public=is_public,
                max_nesting_depth=max_nesting,
                has_type_annotations=True,
                complexity=complexity,
            ))

        for match in _INIT_PATTERN.finditer(content):
            doc_block = match.group(2)
            access = (match.group(3) or "").strip()
            params_str = match.group(4) or ""

            start_pos = match.start()
            start_line = content[:start_pos].count("\n") + 1

            brace_pos = content.find("{", match.end())
            if brace_pos == -1:
                continue
            end_pos = _find_matching_brace(content, brace_pos)
            end_line = content[:end_pos].count("\n") + 1
            line_count = end_line - start_line + 1

            body = content[brace_pos:end_pos + 1]
            max_nesting, complexity = _compute_nesting_and_complexity(body)

            results.append(FunctionInfo(
                name="init",
                start_line=start_line,
                end_line=end_line,
                line_count=line_count,
                parameter_count=_count_parameters(params_str),
                has_return_type=True,
                has_doc_comment=doc_block is not None and len(doc_block.strip()) > 0,
                is_public=access in ("public", "open"),
                max_nesting_depth=max_nesting,
                has_type_annotations=True,
                complexity=complexity,
            ))

        return results

    def count_public_types_without_docs(self, file_info: "FileInfo") -> Tuple[int, int]:
        with_docs = 0
        total = 0
        for match in _TYPE_DECL_PATTERN.finditer(file_info.content):
            total += 1
            doc_block = match.group(2)
            if doc_block and doc_block.strip():
                with_docs += 1
        return with_docs, total

    def has_force_unwraps(self, file_info: "FileInfo") -> int:
        count = 0
        for line in file_info.content.split("\n"):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue
            if "IBOutlet" in line or "IBAction" in line:
                continue
            matches = _FORCE_UNWRAP.findall(stripped)
            for m in matches:
                if m in ("self!", "super!"):
                    continue
                count += 1
        return count

    def count_empty_catch_blocks(self, file_info: "FileInfo") -> int:
        return len(_EMPTY_CATCH.findall(file_info.content))


register_parser(SwiftParser())
