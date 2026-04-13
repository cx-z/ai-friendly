"""File tree walking, language detection, and metadata scanning."""

from __future__ import annotations

import fnmatch
import os
from typing import Dict, List, Optional, Tuple

from .config import Config
from .models import FileInfo, ModuleMetadata

LANGUAGE_EXTENSIONS: Dict[str, str] = {
    ".swift": "swift",
    ".m": "objc",
    ".mm": "objc",
    ".h": "objc",
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".jsx": "javascript",
    ".java": "java",
    ".kt": "kotlin",
    ".rb": "ruby",
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
}

DOC_QUARTET = ("interface.md", "workflow.md", "domain.md", "rule.md")

_TEST_DIR_NAMES = frozenset(("tests", "test", "specs", "spec", "unittests"))


def _should_exclude(rel_path: str, patterns: List[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(rel_path, pat):
            return True
    return False


def _detect_language(path: str) -> Optional[str]:
    _, ext = os.path.splitext(path)
    return LANGUAGE_EXTENSIONS.get(ext.lower())


def _scan_root_metadata(root: str) -> Tuple[bool, bool, bool, bool, Dict[str, bool]]:
    """Scan root directory for metadata files (no os.walk needed)."""
    entries: set = set()
    try:
        entries = {e.lower() for e in os.listdir(root)}
    except OSError:
        pass

    has_claude = "claude.md" in entries
    has_agents = "agents.md" in entries
    has_readme = "readme.md" in entries
    has_podspec = any(e.endswith(".podspec") for e in entries)

    quartet: Dict[str, bool] = {}
    docs_dir = os.path.join(root, "docs")
    docs_entries: set = set()
    if os.path.isdir(docs_dir):
        try:
            docs_entries = {e.lower() for e in os.listdir(docs_dir)}
        except OSError:
            pass
    for doc_name in DOC_QUARTET:
        quartet[doc_name] = doc_name.lower() in docs_entries

    return has_claude, has_agents, has_readme, has_podspec, quartet


def scan_directory(
    root: str,
    config: Config,
    languages: Optional[List[str]] = None,
) -> Tuple[ModuleMetadata, List[FileInfo], Dict[str, float]]:
    """Walk the directory tree once and return metadata, files, and language distribution.

    This replaces the previous separate scan_module_metadata + collect_files
    calls, avoiding redundant traversals of the same tree.
    """
    has_claude, has_agents, has_readme, has_podspec, quartet = _scan_root_metadata(root)

    test_dirs: List[str] = []
    files: List[FileInfo] = []
    lang_counts: Dict[str, int] = {}

    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        if _should_exclude(rel_dir, config.exclude):
            dirnames.clear()
            continue

        if os.path.basename(dirpath).lower() in _TEST_DIR_NAMES:
            test_dirs.append(rel_dir)

        for fname in filenames:
            full_path = os.path.join(dirpath, fname)
            rel_path = os.path.relpath(full_path, root)

            if _should_exclude(rel_path, config.exclude):
                continue

            lang = _detect_language(fname)
            if lang is None:
                continue

            lang_counts[lang] = lang_counts.get(lang, 0) + 1

            if languages and lang not in languages:
                continue

            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
            except OSError:
                continue

            line_count = content.count("\n") + (1 if content and not content.endswith("\n") else 0)
            files.append(FileInfo(
                path=full_path,
                relative_path=rel_path,
                language=lang,
                line_count=line_count,
                content=content,
            ))

    total = sum(lang_counts.values()) or 1
    lang_dist = {lang: count / total for lang, count in lang_counts.items()}

    metadata = ModuleMetadata(
        root_path=root,
        has_claude_md=has_claude,
        has_agents_md=has_agents,
        has_readme=has_readme,
        has_podspec=has_podspec,
        doc_quartet=quartet,
        test_directories=test_dirs,
        languages=lang_counts,
    )

    return metadata, files, lang_dist


def scan_module_metadata(root: str, config: Config) -> ModuleMetadata:
    """Scan the root directory for module-level metadata files.

    Kept for backward compatibility; prefer scan_directory() for new code.
    """
    metadata, _, _ = scan_directory(root, config)
    return metadata


def collect_files(
    root: str, config: Config, languages: Optional[List[str]] = None
) -> Tuple[List[FileInfo], Dict[str, float]]:
    """Walk the directory tree and collect source files with metadata.

    Kept for backward compatibility; prefer scan_directory() for new code.
    """
    _, files, lang_dist = scan_directory(root, config, languages)
    return files, lang_dist
