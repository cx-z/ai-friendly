"""Regex-based Objective-C parser for function extraction and analysis."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, List, Tuple

from .base import FunctionInfo, LanguageParser, register_parser

if TYPE_CHECKING:
    from ..models import FileInfo

_METHOD_PATTERN = re.compile(
    r"^(\s*)"
    r"(/\*\*[\s\S]*?\*/\s*|(?:///[^\n]*\n)+)?"
    r"\s*[+-]\s*\("
    r"([^)]*)"
    r"\)\s*"
    r"(\w+)"
    r"((?:\s*:\s*\([^)]*\)\s*\w+\s*(?:\w+\s*:\s*\([^)]*\)\s*\w+\s*)*)?)"
    r"\s*\{",
    re.MULTILINE,
)

_C_FUNC_PATTERN = re.compile(
    r"^(\s*)"
    r"(/\*\*[\s\S]*?\*/\s*|(?:///[^\n]*\n)+)?"
    r"\s*(?:static\s+|inline\s+|extern\s+|NS_INLINE\s+)*"
    r"(\w[\w\s*]*?)\s+"
    r"(\w+)\s*\("
    r"([^)]*)\)\s*\{",
    re.MULTILINE,
)

_INTERFACE_PATTERN = re.compile(
    r"(/\*\*[\s\S]*?\*/\s*|(?:///[^\n]*\n)+)?"
    r"\s*@interface\s+(\w+)",
    re.MULTILINE,
)

_PROTOCOL_PATTERN = re.compile(
    r"(/\*\*[\s\S]*?\*/\s*|(?:///[^\n]*\n)+)?"
    r"\s*@protocol\s+(\w+)",
    re.MULTILINE,
)

_NULLABILITY_KEYWORDS = {"nullable", "nonnull", "_Nullable", "_Nonnull",
                         "__nullable", "__nonnull", "NS_ASSUME_NONNULL_BEGIN"}


def _count_objc_params(selector_part: str) -> int:
    if not selector_part or not selector_part.strip():
        return 0
    return selector_part.count(":")


def _find_matching_brace_objc(content: str, start: int) -> int:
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


def _compute_objc_complexity(body: str) -> Tuple[int, int]:
    max_depth = 0
    current_depth = 0
    complexity = 1

    branch_pattern = re.compile(
        r"\b(if|else\s+if|for|while|case|catch|switch|@catch)\b"
    )
    logical_pattern = re.compile(r"&&|\|\|")

    for line in body.split("\n"):
        stripped = line.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("*"):
            continue
        current_depth += stripped.count("{") - stripped.count("}")
        max_depth = max(max_depth, current_depth)
        complexity += len(branch_pattern.findall(stripped))
        complexity += len(logical_pattern.findall(stripped))

    return max_depth, complexity


class ObjCParser(LanguageParser):
    language = "objc"

    def extract_functions(self, file_info: "FileInfo") -> List[FunctionInfo]:
        content = file_info.content
        results: List[FunctionInfo] = []

        for match in _METHOD_PATTERN.finditer(content):
            doc_block = match.group(2)
            return_type = match.group(3).strip()
            name = match.group(4)
            params_part = match.group(5) or ""

            start_pos = match.start()
            start_line = content[:start_pos].count("\n") + 1

            brace_pos = match.end() - 1
            end_pos = _find_matching_brace_objc(content, brace_pos)
            end_line = content[:end_pos].count("\n") + 1
            line_count = end_line - start_line + 1

            body = content[brace_pos:end_pos + 1]
            max_nesting, complexity = _compute_objc_complexity(body)

            param_count = _count_objc_params(params_part)
            has_nullability = any(kw in content[:match.end()] for kw in _NULLABILITY_KEYWORDS)

            results.append(FunctionInfo(
                name=name,
                start_line=start_line,
                end_line=end_line,
                line_count=line_count,
                parameter_count=param_count,
                has_return_type=return_type not in ("void", "IBAction"),
                has_doc_comment=doc_block is not None and len(doc_block.strip()) > 0,
                is_public=True,
                max_nesting_depth=max_nesting,
                has_type_annotations=has_nullability,
                complexity=complexity,
            ))

        for match in _C_FUNC_PATTERN.finditer(content):
            doc_block = match.group(2)
            return_type = match.group(3).strip()
            name = match.group(4)
            params_str = match.group(5) or ""

            if return_type.startswith("@") or name.startswith("@"):
                continue

            start_pos = match.start()
            start_line = content[:start_pos].count("\n") + 1

            brace_pos = match.end() - 1
            end_pos = _find_matching_brace_objc(content, brace_pos)
            end_line = content[:end_pos].count("\n") + 1
            line_count = end_line - start_line + 1

            body = content[brace_pos:end_pos + 1]
            max_nesting, complexity = _compute_objc_complexity(body)

            param_count = 0
            if params_str.strip() and params_str.strip() != "void":
                param_count = params_str.count(",") + 1

            results.append(FunctionInfo(
                name=name,
                start_line=start_line,
                end_line=end_line,
                line_count=line_count,
                parameter_count=param_count,
                has_return_type=return_type != "void",
                has_doc_comment=doc_block is not None and len(doc_block.strip()) > 0,
                is_public=not return_type.startswith("static"),
                max_nesting_depth=max_nesting,
                has_type_annotations=True,
                complexity=complexity,
            ))

        return results

    def count_public_types_without_docs(self, file_info: "FileInfo") -> Tuple[int, int]:
        with_docs = 0
        total = 0
        for match in _INTERFACE_PATTERN.finditer(file_info.content):
            total += 1
            if match.group(1) and match.group(1).strip():
                with_docs += 1
        for match in _PROTOCOL_PATTERN.finditer(file_info.content):
            total += 1
            if match.group(1) and match.group(1).strip():
                with_docs += 1
        return with_docs, total

    def count_empty_catch_blocks(self, file_info: "FileInfo") -> int:
        return len(re.findall(r"@catch\s*\([^)]*\)\s*\{\s*\}", file_info.content))


register_parser(ObjCParser())
