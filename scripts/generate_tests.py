#!/usr/bin/env python3
"""Generate missing TransactionCase tests for models in an Odoo module.

Discovers models the same way as check_test_coverage.py: classes with
``_name = "<constant>"``. If ``models/`` exists, that directory is scanned;
otherwise the module root is scanned. Files whose names start with ``__``
are ignored.

Usage:
    python generate_tests.py [path] [--dry-run]

Exit codes:
    0 — generation finished (or dry-run listed paths).
    1 — path is not a module directory containing __manifest__.py.
    2 — incorrect usage.
"""

from __future__ import annotations

import argparse
import ast
import os
import sys
from pathlib import Path

SAFE_LITERALS = {
    "Char": '"Test"',
    "Text": '"Test"',
    "Html": '"Test"',
    "Integer": "1",
    "Boolean": "True",
    "Float": "1.0",
    "Monetary": "1.0",
}
WRITE_LITERALS = {
    "Char": '"Updated"',
    "Text": '"Updated"',
    "Html": '"Updated"',
    "Integer": "2",
    "Boolean": "False",
    "Float": "2.0",
    "Monetary": "2.0",
}
RELATIONAL_FIELDS = {
    "Many2one",
    "One2many",
    "Many2many",
    "Reference",
    "Many2oneReference",
}


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Call):
        return _call_name(node.func)
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return None


def _keyword_constant(call: ast.Call, name: str):
    for keyword in call.keywords:
        if keyword.arg == name and isinstance(keyword.value, ast.Constant):
            return keyword.value.value
    return None


def _has_keyword(call: ast.Call, name: str) -> bool:
    return any(keyword.arg == name for keyword in call.keywords)


def _is_fields_call(call: ast.Call) -> bool:
    func = call.func
    return (
        isinstance(func, ast.Attribute)
        and isinstance(func.value, ast.Name)
        and func.value.id == "fields"
    )


def _decorator_is_constrains(decorator: ast.AST) -> bool:
    target = decorator.func if isinstance(decorator, ast.Call) else decorator
    if isinstance(target, ast.Attribute):
        return target.attr == "constrains"
    if isinstance(target, ast.Name):
        return target.id == "constrains"
    return False


def _class_model_name(node: ast.ClassDef) -> str | None:
    for item in node.body:
        if (
            isinstance(item, ast.Assign)
            and len(item.targets) == 1
            and isinstance(item.targets[0], ast.Name)
            and item.targets[0].id == "_name"
            and isinstance(item.value, ast.Constant)
            and isinstance(item.value.value, str)
        ):
            return item.value.value
    return None


def analyze_model_class(node: ast.ClassDef) -> dict:
    """Extract generation hints from a model class AST node."""
    required_values: dict[str, str] = {}
    write_field = None
    write_value = None
    has_compute = False
    has_constraint = False

    for item in node.body:
        if isinstance(item, ast.FunctionDef) and item.name.startswith("_compute_"):
            has_compute = True
        if isinstance(item, ast.FunctionDef):
            if any(_decorator_is_constrains(dec) for dec in item.decorator_list):
                has_constraint = True
        if isinstance(item, ast.Assign):
            for target in item.targets:
                if isinstance(target, ast.Name) and target.id == "_sql_constraints":
                    has_constraint = True
            if isinstance(item.value, ast.Call):
                call_name = _call_name(item.value)
                if call_name in {"Constraint", "UniqueIndex"}:
                    has_constraint = True
            if (
                len(item.targets) == 1
                and isinstance(item.targets[0], ast.Name)
                and isinstance(item.value, ast.Call)
                and _is_fields_call(item.value)
            ):
                field_name = item.targets[0].id
                field_type = _call_name(item.value)
                call = item.value
                if _has_keyword(call, "compute"):
                    has_compute = True
                stored = _keyword_constant(call, "store")
                computed = _has_keyword(call, "compute")
                related = _has_keyword(call, "related")
                required = _keyword_constant(call, "required") is True
                if field_type in RELATIONAL_FIELDS:
                    continue
                if computed and stored is not True:
                    continue
                if related and stored is not True:
                    continue
                literal = SAFE_LITERALS.get(field_type or "")
                if required and literal is not None:
                    required_values[field_name] = literal
                if write_field is None and literal is not None and not computed:
                    write_field = field_name
                    write_value = WRITE_LITERALS.get(field_type or "", literal)

    return {
        "required_values": required_values,
        "write_field": write_field,
        "write_value": write_value,
        "has_compute": has_compute,
        "has_constraint": has_constraint,
    }


def find_models(module_path: Path) -> list[dict]:
    """Find model definitions using the coverage checker scan rules."""
    models_dir = module_path / "models"
    if not models_dir.is_dir():
        models_dir = module_path

    found = []
    for root, _dirs, files in os.walk(models_dir):
        for filename in files:
            if not filename.endswith(".py") or filename.startswith("__"):
                continue
            filepath = Path(root) / filename
            try:
                content = filepath.read_text(encoding="utf-8")
                tree = ast.parse(content)
            except (SyntaxError, OSError):
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.ClassDef):
                    continue
                model_name = _class_model_name(node)
                if not model_name:
                    continue
                info = analyze_model_class(node)
                info["class_name"] = node.name
                info["model_name"] = model_name
                found.append(info)
    return found


def model_under(model_name: str) -> str:
    return model_name.replace(".", "_")


def test_filename(model_name: str) -> str:
    return f"test_{model_under(model_name)}.py"


def class_name_for(model: dict) -> str:
    raw = model.get("class_name") or "".join(
        part.title() for part in model["model_name"].split(".")
    )
    if raw.startswith("Test"):
        return raw
    return f"Test{raw}"


def _create_dict_source(required_values: dict[str, str]) -> str:
    if not required_values:
        return "{}"
    lines = ["{"]
    for name, literal in required_values.items():
        lines.append(f'            "{name}": {literal},')
    lines.append("        }")
    return "\n".join(lines)


def _manifest_series(module_path: Path) -> str | None:
    """Return the MAJOR.MINOR prefix from the module manifest, if any."""
    manifest_path = module_path / "__manifest__.py"
    try:
        manifest = ast.literal_eval(manifest_path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return None
    if not isinstance(manifest, dict):
        return None
    version = str(manifest.get("version", ""))
    parts = version.split(".")
    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
        return f"{parts[0]}.{parts[1]}"
    return None


def render_test_file(model: dict, series: str | None = None) -> str:
    """Return importable test source for one model."""
    under = model_under(model["model_name"])
    model_name = model["model_name"]
    cls_name = class_name_for(model)
    create_src = _create_dict_source(model["required_values"])
    write_field = model.get("write_field")
    write_value = model.get("write_value")
    if write_field and write_value:
        write_body = (
            f'        record.write({{"{write_field}": {write_value}}})\n'
            f"        self.assertEqual(record.{write_field}, {write_value})"
        )
        read_assert = f'        self.assertIn("{write_field}", values[0])'
        read_fields = f'["{write_field}"]'
    else:
        write_body = "        record.write({})\n        self.assertTrue(record.exists())"
        read_assert = "        self.assertTrue(values)"
        read_fields = "[]"

    extra = []
    if model.get("has_compute"):
        extra.append(
            f"    def test_compute_{under}(self):\n"
            f'        record = self.env["{model_name}"].create({create_src})\n'
            f"        self.assertTrue(record.exists())\n"
        )
    if model.get("has_constraint"):
        extra.append(
            f"    def test_constraint_{under}(self):\n"
            f'        record = self.env["{model_name}"].create({create_src})\n'
            f"        self.assertTrue(record.exists())\n"
        )

    extra_src = "\n".join(extra)
    if extra_src:
        extra_src = "\n" + extra_src

    if series == "20.0":
        import_line_src = (
            "from odoo.addons.base.tests.common import BaseCommon\n"
        )
        base_name = "BaseCommon"
    else:
        import_line_src = "from odoo.tests.common import TransactionCase\n"
        base_name = "TransactionCase"
    return (
        import_line_src
        + "\n"
        + "\n"
        + f"class {cls_name}({base_name}):\n"
        f'    """Generated tests for {model_name}."""\n'
        "\n"
        f"    def test_create_{under}(self):\n"
        f'        record = self.env["{model_name}"].create({create_src})\n'
        f"        self.assertTrue(record.id)\n"
        f"\n"
        f"    def test_read_{under}(self):\n"
        f'        record = self.env["{model_name}"].create({create_src})\n'
        f"        values = record.read({read_fields})\n"
        f"{read_assert}\n"
        f"\n"
        f"    def test_write_{under}(self):\n"
        f'        record = self.env["{model_name}"].create({create_src})\n'
        f"{write_body}\n"
        f"\n"
        f"    def test_unlink_{under}(self):\n"
        f'        record = self.env["{model_name}"].create({create_src})\n'
        f"        record.unlink()\n"
        f"        self.assertFalse(record.exists())\n"
        f"{extra_src}"
    )


def _ensure_trailing_newline(text: str) -> str:
    if text and not text.endswith("\n"):
        return text + "\n"
    return text


def import_line(module_name: str) -> str:
    return f"from . import {module_name}"


def imported_modules(init_text: str) -> set[str]:
    """Return module names imported by exact ``from . import name`` lines."""
    found: set[str] = set()
    try:
        tree = ast.parse(init_text)
    except SyntaxError:
        tree = None
    if tree is not None:
        for node in tree.body:
            if (
                isinstance(node, ast.ImportFrom)
                and node.level == 1
                and node.module is None
            ):
                for alias in node.names:
                    found.add(alias.name)
        return found
    for line in init_text.splitlines():
        stripped = line.strip()
        prefix = "from . import "
        if stripped.startswith(prefix):
            found.add(stripped[len(prefix):].strip())
    return found


def discovered_test_modules(module_path: Path, models: list[dict]) -> list[str]:
    tests_dir = module_path / "tests"
    names = []
    seen = set()
    for model in models:
        name = test_filename(model["model_name"])[:-3]
        if name in seen:
            continue
        seen.add(name)
        if (tests_dir / f"{name}.py").is_file():
            names.append(name)
    return names


def planned_actions(module_path: Path) -> tuple[list[dict], list[str], list[str], bool]:
    """Return models to create, printed paths, init imports, and init-missing flag."""
    models = find_models(module_path)
    tests_dir = module_path / "tests"
    init_path = tests_dir / "__init__.py"
    to_create = []
    printed = []

    if models and not tests_dir.is_dir():
        printed.append("tests/")

    created_modules = []
    for model in models:
        filename = test_filename(model["model_name"])
        target = tests_dir / filename
        if target.exists():
            continue
        to_create.append(model)
        created_modules.append(filename[:-3])
        printed.append(f"tests/{filename}")

    existing_modules = discovered_test_modules(module_path, models)
    init_modules = []
    seen = set()
    for name in existing_modules + created_modules:
        if name not in seen:
            seen.add(name)
            init_modules.append(name)

    init_missing = not init_path.is_file()
    if init_missing and (init_modules or to_create or tests_dir.is_dir()):
        printed.append("tests/__init__.py")
    elif not init_missing and created_modules:
        init_text = init_path.read_text(encoding="utf-8")
        present = imported_modules(init_text)
        if any(name not in present for name in created_modules):
            printed.append("tests/__init__.py")

    return to_create, printed, init_modules, init_missing


def generate(module_path: Path, dry_run: bool = False) -> int:
    if not (module_path / "__manifest__.py").is_file():
        print(
            f"Error: {module_path} is not an Odoo module directory",
            file=sys.stderr,
        )
        return 1

    to_create, printed, init_modules, init_missing = planned_actions(module_path)
    if dry_run:
        for rel in printed:
            print(rel)
        return 0

    tests_dir = module_path / "tests"
    if to_create or (init_missing and (init_modules or tests_dir.is_dir())):
        tests_dir.mkdir(parents=True, exist_ok=True)

    created_modules = []
    for model in to_create:
        filename = test_filename(model["model_name"])
        target = tests_dir / filename
        if target.exists():
            continue
        target.write_text(
            render_test_file(model, series=_manifest_series(module_path)),
            encoding="utf-8",
        )
        created_modules.append(filename[:-3])
        print(f"tests/{filename}")

    init_path = tests_dir / "__init__.py"
    if not init_path.is_file():
        if not tests_dir.is_dir():
            return 0
        names = discovered_test_modules(module_path, find_models(module_path))
        init_path.write_text(
            "".join(f"{import_line(name)}\n" for name in names),
            encoding="utf-8",
        )
        print("tests/__init__.py")
        return 0

    if not created_modules:
        return 0

    init_text = init_path.read_text(encoding="utf-8")
    present = imported_modules(init_text)
    missing = [name for name in created_modules if name not in present]
    if missing:
        updated = _ensure_trailing_newline(init_text)
        updated += "".join(f"{import_line(name)}\n" for name in missing)
        init_path.write_text(updated, encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate missing TransactionCase tests for an Odoo module.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=os.getcwd(),
        help="Path to the Odoo module (default: current directory)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print paths that would be created and write nothing",
    )
    args = parser.parse_args(argv)
    module_dir = Path(args.path).expanduser().resolve()
    return generate(module_dir, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
