#!/usr/bin/env python3
"""Check multi-company ir.rule coverage for an Odoo module.

Verifies that:
- Every model that defines company_id has at least one ir.rule.
- Every ir.rule declares a non-empty domain_force.
- A global ir.rule (no groups) on a model without company_id is reported
  as a warning.

Usage:
    python check_rules.py [path_to_module] [--json]

Exit codes:
    0 — No ERROR findings (warnings are allowed).
    1 — One or more ERROR findings, or the path is invalid.
    2 — Incorrect usage.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

_SKIP_DIR_NAMES = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    "migrations",
    "static",
    "tests",
}
_MODEL_BASES = {"Model", "TransientModel"}
_ABSTRACT_BASES = {"AbstractModel"}
_SEARCH_MODEL_RE = re.compile(
    r"""['"]model['"]\s*,\s*['"]=['"]\s*,\s*['"]([^'"]+)['"]"""
)


def _local_tag(tag):
    if isinstance(tag, str) and tag.startswith("{"):
        return tag.rsplit("}", 1)[-1]
    return tag


def _const_str(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _base_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _assign_target_name(target):
    if isinstance(target, ast.Name):
        return target.id
    return None


class RuleChecker:
    """Scan an Odoo module for ir.rule and company_id coverage."""

    def __init__(self, module_path):
        self.module_path = os.path.abspath(module_path)
        self.models = {}  # model_name -> {"file": relpath, "has_company_id": bool}
        self.rules = []
        self.errors = []
        self.warnings = []

    def check(self):
        """Run all record-rule checks.

        Returns:
            bool: True when there are no ERROR findings.
        """
        self._find_models()
        self._find_rules()
        self._cross_check()
        return len(self.errors) == 0

    def _rel(self, filepath):
        return os.path.relpath(filepath, self.module_path)

    def _iter_files(self, suffix):
        for root, dirs, files in os.walk(self.module_path):
            dirs[:] = [
                name
                for name in dirs
                if name not in _SKIP_DIR_NAMES and not name.startswith(".")
            ]
            for filename in files:
                if filename.endswith(suffix) and not filename.startswith("__"):
                    yield os.path.join(root, filename)

    def _find_models(self):
        search_roots = []
        models_dir = os.path.join(self.module_path, "models")
        wizards_dir = os.path.join(self.module_path, "wizards")
        if os.path.isdir(models_dir):
            search_roots.append(models_dir)
        if os.path.isdir(wizards_dir):
            search_roots.append(wizards_dir)
        if not search_roots:
            search_roots.append(self.module_path)

        seen = set()
        for search_root in search_roots:
            for dirpath, dirs, files in os.walk(search_root):
                dirs[:] = [
                    name
                    for name in dirs
                    if name not in _SKIP_DIR_NAMES and not name.startswith(".")
                ]
                for filename in files:
                    if not filename.endswith(".py") or filename.startswith("__"):
                        continue
                    filepath = os.path.join(dirpath, filename)
                    if filepath in seen:
                        continue
                    seen.add(filepath)
                    self._extract_models_from_file(filepath)

    def _extract_models_from_file(self, filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as handle:
                tree = ast.parse(handle.read())
        except (SyntaxError, OSError) as exc:
            self.warnings.append(
                f"Could not parse {self._rel(filepath)}: {exc}"
            )
            return

        rel_path = self._rel(filepath)
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            info = self._class_model_info(node)
            if not info:
                continue
            model_name, has_company_id = info
            current = self.models.get(model_name)
            if current is None:
                self.models[model_name] = {
                    "file": rel_path,
                    "has_company_id": has_company_id,
                }
            elif has_company_id:
                current["has_company_id"] = True

    def _class_model_info(self, node):
        model_name = None
        inherit_name = None
        has_company_id = False
        is_abstract = False
        base_names = {_base_name(base) for base in node.bases}

        if base_names & _ABSTRACT_BASES and not (base_names & _MODEL_BASES):
            is_abstract = True

        for item in node.body:
            target_name = None
            value = None
            if isinstance(item, ast.Assign) and len(item.targets) == 1:
                target_name = _assign_target_name(item.targets[0])
                value = item.value
            elif isinstance(item, ast.AnnAssign):
                target_name = _assign_target_name(item.target)
                value = item.value

            if target_name == "_name":
                model_name = _const_str(value) if value is not None else None
            elif target_name == "_inherit":
                inherit_name = self._inherit_model_name(value)
            elif target_name == "_auto" and isinstance(value, ast.Constant):
                if value.value is False:
                    is_abstract = True
            elif target_name == "_abstract" and isinstance(value, ast.Constant):
                if value.value is True:
                    is_abstract = True
            elif target_name == "company_id":
                has_company_id = True

        if is_abstract:
            return None
        resolved = model_name or inherit_name
        if not resolved:
            return None
        if not (base_names & _MODEL_BASES) and model_name is None and inherit_name is None:
            return None
        return resolved, has_company_id

    def _inherit_model_name(self, value):
        if value is None:
            return None
        direct = _const_str(value)
        if direct:
            return direct
        if isinstance(value, (ast.List, ast.Tuple)):
            names = [_const_str(elt) for elt in value.elts]
            names = [name for name in names if name]
            if len(names) == 1:
                return names[0]
        return None

    def _find_rules(self):
        for filepath in self._iter_files(".xml"):
            self._extract_rules_from_file(filepath)

    def _extract_rules_from_file(self, filepath):
        rel_path = self._rel(filepath)
        try:
            tree = ET.parse(filepath)
        except (ET.ParseError, OSError) as exc:
            self.warnings.append(f"Could not parse {rel_path}: {exc}")
            return

        for elem in tree.iter():
            if _local_tag(elem.tag) != "record":
                continue
            if elem.get("model") != "ir.rule":
                continue
            self.rules.append(self._parse_rule(elem, rel_path))

    def _parse_rule(self, elem, rel_path):
        xml_id = elem.get("id") or ""
        name = ""
        model_name = None
        domain_text = ""
        has_domain_field = False
        has_groups = False

        for child in list(elem):
            if _local_tag(child.tag) != "field":
                continue
            field_name = child.get("name")
            if field_name == "name":
                name = "".join(child.itertext()).strip()
            elif field_name == "model_id":
                model_name = self._model_from_field(child)
            elif field_name == "domain_force":
                has_domain_field = True
                domain_text = "".join(child.itertext()).strip()
                if not domain_text and child.get("eval"):
                    domain_text = child.get("eval").strip()
            elif field_name == "groups":
                has_groups = self._field_has_groups(child)

        has_domain_force = bool(domain_text)
        return {
            "xml_id": xml_id,
            "name": name,
            "model": model_name,
            "file": rel_path,
            "has_domain_force": has_domain_force,
            "has_domain_field": has_domain_field,
            "global": not has_groups,
            "groups": has_groups,
        }

    def _model_from_field(self, field):
        ref = (field.get("ref") or "").strip()
        if ref:
            resolved = self._model_from_xmlid(ref)
            if resolved:
                return resolved
        search = (field.get("search") or "").strip()
        if search:
            match = _SEARCH_MODEL_RE.search(search)
            if match:
                return match.group(1)
        text = "".join(field.itertext()).strip()
        if text:
            return self._model_from_xmlid(text) or text
        eval_value = (field.get("eval") or "").strip()
        if eval_value:
            match = re.search(r"""['"]([^'"]+)['"]""", eval_value)
            if match:
                return self._model_from_xmlid(match.group(1)) or match.group(1)
        return None

    def _model_from_xmlid(self, xml_id):
        leaf = xml_id.rsplit(".", 1)[-1]
        if leaf.startswith("model_"):
            return leaf[6:].replace("_", ".")
        return None

    def _field_has_groups(self, field):
        eval_value = (field.get("eval") or "").strip()
        if eval_value and eval_value not in {"[]", "False", "None", "[(5,)]", "[(5, 0, 0)]"}:
            return True
        text = "".join(field.itertext()).strip()
        if text:
            return True
        if field.get("ref"):
            return True
        return False

    def _cross_check(self):
        covered = set()
        for rule in self.rules:
            label = rule["xml_id"] or rule["name"] or rule["file"]
            if not rule["has_domain_force"]:
                self.errors.append(
                    f"ir.rule '{label}' in {rule['file']} has no domain_force."
                )
            model_name = rule["model"]
            if model_name:
                covered.add(model_name)
            if rule["global"] and model_name:
                model_info = self.models.get(model_name)
                if model_info is not None and not model_info["has_company_id"]:
                    self.warnings.append(
                        f"Global ir.rule '{label}' on model '{model_name}' "
                        f"has no groups, and the model is not multi-company."
                    )

        for model_name, info in sorted(self.models.items()):
            if info["has_company_id"] and model_name not in covered:
                self.errors.append(
                    f"Model '{model_name}' (in {info['file']}) has company_id "
                    f"but no ir.rule."
                )

    def as_dict(self):
        rules = []
        for rule in self.rules:
            rules.append({
                "xml_id": rule["xml_id"],
                "name": rule["name"],
                "model": rule["model"],
                "file": rule["file"],
                "has_domain_force": rule["has_domain_force"],
                "global": rule["global"],
                "groups": rule["groups"],
            })
        errors = len(self.errors)
        warnings = len(self.warnings)
        return {
            "rules": rules,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "summary": {
                "success": errors == 0,
                "errors": errors,
                "warnings": warnings,
            },
        }

    def print_report(self, json_output=False):
        payload = self.as_dict()
        if json_output:
            print(json.dumps(payload, indent=2))
            return

        module_name = os.path.basename(self.module_path)
        print(f"\n{'=' * 60}")
        print(f"Record Rule Report: {module_name}")
        print(f"{'=' * 60}")

        if payload["rules"]:
            print(f"\nRules ({len(payload['rules'])}):")
            for rule in payload["rules"]:
                model = rule["model"] or "unknown model"
                domain = "domain_force" if rule["has_domain_force"] else "NO domain_force"
                scope = "global" if rule["global"] else "grouped"
                xml_id = rule["xml_id"] or "(no xml id)"
                print(f"  • {xml_id} [{model}] {scope}, {domain}  ({rule['file']})")

        if self.errors:
            print(f"\nERRORS ({len(self.errors)}):")
            for error in self.errors:
                print(f"  • {error}")

        if self.warnings:
            print(f"\nWARNINGS ({len(self.warnings)}):")
            for warning in self.warnings:
                print(f"  • {warning}")

        if not self.errors and not self.warnings:
            print("\nRecord rules look consistent.")
        elif not self.errors:
            print(f"\nRecord rules passed with {len(self.warnings)} warnings.")
        else:
            print(f"\nRecord rule check failed ({len(self.errors)} errors).")

        print(f"{'=' * 60}\n")


def _empty_payload(error_count):
    return {
        "rules": [],
        "errors": [],
        "warnings": [],
        "summary": {
            "success": False,
            "errors": error_count,
            "warnings": 0,
        },
    }


def main():
    parser = argparse.ArgumentParser(
        description="Check multi-company ir.rule coverage for an Odoo module.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=os.getcwd(),
        help="Path to the Odoo module (default: current directory)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print results as JSON",
    )
    args = parser.parse_args()

    if not os.path.isdir(args.path):
        message = f"Error: {args.path} is not a valid directory."
        if args.json:
            payload = _empty_payload(1)
            payload["errors"] = [message]
            print(json.dumps(payload, indent=2))
        else:
            print(message, file=sys.stderr)
        sys.exit(1)

    checker = RuleChecker(args.path)
    success = checker.check()
    checker.print_report(json_output=args.json)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
