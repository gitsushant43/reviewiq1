"""
ast_parser.py
Parses changed files using tree-sitter to extract
function names, class names, and import dependencies.
This gives Claude structural understanding beyond raw text.
"""

import re
from dataclasses import dataclass, field


@dataclass
class FileStructure:
    file_path: str
    language: str
    functions: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    line_count: int = 0


LANGUAGE_MAP = {
    ".py":   "python",
    ".js":   "javascript",
    ".ts":   "typescript",
    ".jsx":  "javascript",
    ".tsx":  "typescript",
    ".java": "java",
    ".go":   "go",
    ".rb":   "ruby",
    ".rs":   "rust",
    ".cpp":  "cpp",
    ".c":    "c",
}

# Regex-based fallback parsers (tree-sitter requires compiled grammars)
PATTERNS = {
    "python": {
        "functions": r"^\s*(?:async\s+)?def\s+(\w+)\s*\(",
        "classes":   r"^\s*class\s+(\w+)\s*[:(]",
        "imports":   r"^\s*(?:import|from)\s+([\w.]+)",
    },
    "javascript": {
        "functions": r"(?:function\s+(\w+)|const\s+(\w+)\s*=\s*(?:async\s*)?\(|(\w+)\s*:\s*(?:async\s*)?\()",
        "classes":   r"^\s*class\s+(\w+)",
        "imports":   r"(?:import|require)\s*[({'\"]*([\w./]+)",
    },
    "typescript": {
        "functions": r"(?:function\s+(\w+)|const\s+(\w+)\s*=\s*(?:async\s*)?\(|(\w+)\s*:\s*(?:async\s*)?\()",
        "classes":   r"^\s*class\s+(\w+)",
        "imports":   r"(?:import|require)\s*[({'\"]*([\w./]+)",
    },
    "java": {
        "functions": r"(?:public|private|protected|static|\s)+[\w<>\[\]]+\s+(\w+)\s*\(",
        "classes":   r"(?:public|private)?\s*class\s+(\w+)",
        "imports":   r"^\s*import\s+([\w.]+)",
    },
    "go": {
        "functions": r"^\s*func\s+(?:\(\w+\s+\*?\w+\)\s+)?(\w+)\s*\(",
        "classes":   r"^\s*type\s+(\w+)\s+struct",
        "imports":   r'"([\w./]+)"',
    },
}


def detect_language(file_path: str) -> str:
    for ext, lang in LANGUAGE_MAP.items():
        if file_path.endswith(ext):
            return lang
    return "unknown"


def parse_file(file_path: str, content: str) -> FileStructure:
    """Extract structural info from a source file."""
    lang = detect_language(file_path)
    structure = FileStructure(
        file_path=file_path,
        language=lang,
        line_count=len(content.splitlines()),
    )

    patterns = PATTERNS.get(lang, {})

    if fn_pat := patterns.get("functions"):
        matches = re.findall(fn_pat, content, re.MULTILINE)
        # flatten tuples from groups
        for m in matches:
            name = next((g for g in (m if isinstance(m, tuple) else (m,)) if g), None)
            if name:
                structure.functions.append(name)

    if cls_pat := patterns.get("classes"):
        structure.classes = re.findall(cls_pat, content, re.MULTILINE)

    if imp_pat := patterns.get("imports"):
        structure.imports = re.findall(imp_pat, content, re.MULTILINE)

    # Deduplicate
    structure.functions = list(dict.fromkeys(structure.functions))
    structure.classes   = list(dict.fromkeys(structure.classes))
    structure.imports   = list(dict.fromkeys(structure.imports))

    return structure


def summarize_for_prompt(structures: list[FileStructure]) -> str:
    """Format parsed structures for the Claude prompt."""
    lines = []
    for s in structures:
        lines.append(f"File: {s.file_path} ({s.language}, {s.line_count} lines)")
        if s.classes:
            lines.append(f"  Classes: {', '.join(s.classes[:5])}")
        if s.functions:
            lines.append(f"  Functions: {', '.join(s.functions[:8])}")
        if s.imports:
            lines.append(f"  Imports: {', '.join(s.imports[:6])}")
    return "\n".join(lines) if lines else "No structural info extracted."
