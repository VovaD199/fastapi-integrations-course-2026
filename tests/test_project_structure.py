"""Step 1 smoke tests: the package layout and the module boundary rule."""

import ast
import importlib
from pathlib import Path

import pytest

import integration_platform

MODULES = ["core", "connectors", "ingestion", "documents", "agent", "contracts", "analytics"]
PACKAGE_DIR = Path(integration_platform.__file__).parent


def test_package_has_version() -> None:
    assert integration_platform.__version__ == "0.1.0"


@pytest.mark.parametrize("module", MODULES)
def test_module_is_importable(module: str) -> None:
    imported = importlib.import_module(f"integration_platform.{module}")
    assert hasattr(imported, "__all__"), f"{module} must declare its public interface in __all__"


def _imported_names(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.append(node.module)
    return names


@pytest.mark.parametrize("module", MODULES)
def test_modules_use_only_public_interfaces(module: str) -> None:
    """A module may import another module's package, never its internal submodules.

    Allowed:   from integration_platform.contracts import Invoice
    Forbidden: from integration_platform.contracts.models import Invoice
    """
    violations = []
    for path in (PACKAGE_DIR / module).rglob("*.py"):
        for name in _imported_names(path):
            parts = name.split(".")
            is_platform = parts[0] == "integration_platform"
            is_other_module = is_platform and len(parts) >= 2 and parts[1] != module
            if is_other_module and len(parts) > 2:
                violations.append(f"{path.relative_to(PACKAGE_DIR)} imports {name}")
    assert not violations, "Use the public interface instead:\n" + "\n".join(violations)
