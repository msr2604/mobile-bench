"""Module boundaries. Each module may import only what ALLOWED lists, so it can be split out later.

Modules talk through files (packs, tasks, run cards, lesson files, snapshots), not
through each other's code. To add a module: add a package and one line here.
"""

import ast
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent / "review_bench"

# module -> internal modules it may import
ALLOWED = {
    "core": set(),
    "runner": {"core"},
    "mine": {"core"},
    "learn": {"core"},
    "label": {"core"},
    "report": {"core"},
    "community": {"core"},
    # flows: the only orchestration layer (doctor, quickstart, the after-run loop, lesson trials).
    # Other modules never import it; it may combine any of them.
    "flows": {"core", "runner", "mine", "label", "learn", "product", "report", "community", "maintainer", "usage"},
    "product": {"core"},
    "maintainer": set(),
    "usage": set(),
}
# modules that may use a third-party package (always imported lazily inside functions, except runner)
THIRD_PARTY = {
    "runner": {"inspect_ai"},
    "learn": {"inspect_ai"},
    "label": {"inspect_ai"},
    "flows": {"inspect_ai"},
    "product": {"inspect_ai"},
}
OPTIONAL = {"certifi"}  # used only inside try/except ImportError
WIRING = {"cli.py", "__main__.py", "__init__.py"}  # top-level files that may import anything


def imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


class Boundaries(unittest.TestCase):
    def test_every_module_is_listed(self):
        found = {p.name for p in PKG.iterdir() if p.is_dir() and (p / "__init__.py").exists()}
        self.assertEqual(found, set(ALLOWED), "add new modules to ALLOWED")
        stray = {p.name for p in PKG.glob("*.py")} - WIRING
        self.assertFalse(stray, f"top-level files must live in a module: {stray}")

    def test_imports_stay_inside_boundaries(self):
        stdlib = set(sys.stdlib_module_names) | {"__future__"}
        for module, allowed in ALLOWED.items():
            for path in (PKG / module).rglob("*.py"):
                for name in imports(path):
                    top = name.split(".")[0]
                    if top == "review_bench":
                        parts = name.split(".")
                        target = parts[1] if len(parts) > 1 else ""
                        self.assertTrue(
                            target == module or target in allowed,
                            f"{path.relative_to(PKG)} imports {name}; {module} may import {sorted(allowed) or 'nothing'}",
                        )
                    else:
                        self.assertTrue(
                            top in stdlib or top in OPTIONAL or top in THIRD_PARTY.get(module, set()),
                            f"{path.relative_to(PKG)} imports third-party '{top}'",
                        )

    def test_core_and_validation_need_no_installs(self):
        # CI and `review-bench validate` must work with plain Python.
        for module in ("core", "maintainer", "usage", "mine"):
            self.assertNotIn(module, THIRD_PARTY)

    def test_packs_are_data_only(self):
        packs = PKG.parent / "packs"
        code = [p for p in packs.rglob("*") if p.suffix in {".py", ".sh", ".js"}]
        self.assertFalse(code, f"packs must hold data only: {code}")


if __name__ == "__main__":
    unittest.main()
