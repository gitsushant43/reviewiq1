"""
blast_radius.py
Builds a directed import graph of the entire repo using networkx.
When a file changes, we traverse the graph to find all modules
that depend on it — the "blast radius" of the change.
"""

import re
import networkx as nx
from pathlib import Path


class BlastRadiusEngine:
    def __init__(self):
        self.graph = nx.DiGraph()

    def build_from_repo_files(self, file_map: dict[str, str]):
        """
        file_map: { "path/to/file.py": "file content string" }
        Call this once after fetching all repo files.
        """
        self.graph.clear()

        for file_path, content in file_map.items():
            self.graph.add_node(file_path)
            imports = self._extract_imports(file_path, content)
            for imp in imports:
                resolved = self._resolve_import(imp, file_path, file_map)
                if resolved:
                    # edge: file_path depends on resolved
                    self.graph.add_edge(file_path, resolved)

    def get_impact(self, changed_files: list[str]) -> dict:
        """
        Returns all files that import (directly or transitively)
        any of the changed files.
        """
        affected = set()
        for changed in changed_files:
            # reverse graph: who depends on `changed`?
            if changed in self.graph:
                dependents = nx.ancestors(self.graph.reverse(), changed)
                affected.update(dependents)

        # Remove the changed files themselves
        affected -= set(changed_files)

        risk = "low"
        if len(affected) > 10:
            risk = "critical"
        elif len(affected) > 5:
            risk = "high"
        elif len(affected) > 2:
            risk = "medium"

        return {
            "affected_modules": sorted(affected),
            "count": len(affected),
            "risk_level": risk,
        }

    def _extract_imports(self, file_path: str, content: str) -> list[str]:
        imports = []
        if file_path.endswith(".py"):
            for match in re.finditer(
                r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))",
                content, re.MULTILINE
            ):
                imp = match.group(1) or match.group(2)
                if imp:
                    imports.append(imp.replace(".", "/"))
        elif file_path.endswith((".js", ".ts", ".jsx", ".tsx")):
            for match in re.finditer(
                r"""(?:import|require)\s*[({]?\s*['"]([^'"]+)['"]""",
                content
            ):
                imports.append(match.group(1))
        return imports

    def _resolve_import(
        self, imp: str, from_file: str, file_map: dict
    ) -> str | None:
        """Try to match an import string to an actual file in the repo."""
        base_dir = str(Path(from_file).parent)
        candidates = [
            f"{imp}.py",
            f"{imp}/__init__.py",
            f"{base_dir}/{imp}.py",
            f"{base_dir}/{imp}.ts",
            f"{base_dir}/{imp}.js",
            f"{base_dir}/{imp}/index.ts",
            f"{base_dir}/{imp}/index.js",
        ]
        for candidate in candidates:
            # normalize slashes
            norm = candidate.replace("\\", "/").lstrip("./")
            for key in file_map:
                if key.replace("\\", "/").endswith(norm):
                    return key
        return None
