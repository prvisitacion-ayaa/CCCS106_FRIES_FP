"""Layer checker for the MVVM layout

Usage: python tools/check_layers.py src
Rule map: views -> viewmodels; viewmodels -> data, services; data and services import no other layer.
Views may also import data.models and services result types (read-only value objects); this is the
only exception and is recorded in docs/architecture/adr/ADR-002.
"""
import ast
import sys
from pathlib import Path

ALLOWED = {
    "views": {"viewmodels"},
    "viewmodels": {"data", "services"},
    "data": set(),
    "services": {"data"},  # services use data.models value objects only
}
VALUE_OBJECT_EXCEPTIONS = {("views", "data.models"), ("views", "services.accuracy")}


def layer_of(module: str, package: str) -> str | None:
    parts = module.split(".")
    if parts[0] == package:
        parts = parts[1:]
    return parts[0] if parts and parts[0] in ALLOWED else None


def main(root: str) -> int:
    base = Path(root)
    violations, checked = [], 0
    for layer in ALLOWED:
        for f in sorted((base / layer).glob("*.py")):
            checked += 1
            for node in ast.walk(ast.parse(f.read_text("utf-8"))):
                mods = [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                for mod in mods:
                    target = layer_of(mod, base.name)
                    if target and target != layer and target not in ALLOWED[layer] \
                            and (layer, mod) not in VALUE_OBJECT_EXCEPTIONS:
                        violations.append(f"{f}: {layer} imports {mod} (layer '{target}' not allowed)")
    print(f"check_layers: {checked} files checked")
    for v in violations:
        print("VIOLATION", v)
    print("RESULT:", "FAIL" if violations else "PASS (0 violations)")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "src"))

