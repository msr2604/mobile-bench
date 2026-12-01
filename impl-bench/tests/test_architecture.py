"""Module boundaries. Each module may import only what ALLOWED lists, so parts can be reused or split out.

Modules talk through files (tasks, toolchains, checkouts, run cards), not through each other's code.
"""

import ast
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent / "impl_bench"

ALLOWED = {
    "core": set(),
    "workspace": {"core"},
    "agents": set(),
    "verify": {"core", "workspace"},
    "mine": set(),
    "report": {"core"},
    # runner: the only orchestration layer; nothing else imports it.
    "runner": {"core", "workspace", "agents"},
}
WIRING = {"cli.py", "__main__.py", "__init__.py"}


def imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


class Boundaries(unittest.TestCase):
    def test_every_module_is_listed(self):
        found = {p.name for p in PKG.iterdir() if p.is_dir() and (p / "__init__.py").exists()}
        self.assertEqual(found, set(ALLOWED), "add new modules to ALLOWED")
        self.assertFalse({p.name for p in PKG.glob("*.py")} - WIRING, "top-level files must live in a module")

    def test_imports_stay_inside_boundaries_and_use_only_the_standard_library(self):
        stdlib = set(sys.stdlib_module_names) | {"__future__"}
        for module, allowed in ALLOWED.items():
            for path in (PKG / module).rglob("*.py"):
                for name in imports(path):
                    top = name.split(".")[0]
                    if top == "impl_bench":
                        other = name.split(".")[1]
                        self.assertIn(other, allowed | {module}, f"{path.name} imports {name}")
                    else:
                        self.assertIn(top, stdlib, f"{path.name} imports third-party {name}")
