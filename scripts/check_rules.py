#!/usr/bin/env python3
"""Check record-rule coverage for models defined in an Odoo module.

Discovers models with a _name attribute. On Odoo 14.0-19.0 it parses ir.rule
XML records. On Odoo 20.0 it parses restriction rows in ir.access.csv.
Reports missing multi-company rules, empty domains, and global rules on
models that are not multi-company.

Usage:
    python check_rules.py [path_to_module]
    python check_rules.py [path_to_module] --json

Exit codes:
    0 — No ERROR findings (warnings are allowed).
    1 — One or more ERROR findings detected.
"""

import argparse
import ast
import csv
import json
import os
import re
import sys
import xml.etree.ElementTree as ET


class RuleChecker:
    """Verifies ir.rule coverage and basic rule quality for a module."""

    def __init__(self, module_path):
        self.module_path = os.path.abspath(module_path)
        self.models_found = {}  # {model_name: {"file": rel_path, "company_id": bool}}
        self.rules = []
        self.findings = []
        self.series = self._detect_series()
        self.uses_ir_access = self.series == "20.0"

    def _detect_series(self):
        """Return the MAJOR.MINOR prefix from the module manifest, if any."""
        manifest_path = os.path.join(self.module_path, "__manifest__.py")
        if not os.path.isfile(manifest_path):
            return None
        try:
            with open(manifest_path, "r", encoding="utf-8") as handle:
                manifest = ast.literal_eval(handle.read())
        except (OSError, SyntaxError, ValueError):
            return None
        if not isinstance(manifest, dict):
            return None
        match = re.match(r"^(\d+\.\d+)", str(manifest.get("version", "")))
        return match.group(1) if match else None

    def check(self):
        """Run all record-rule checks.

        Returns:
            bool: True if there are no ERROR findings, False otherwise.
        """
        self._find_models()
        self._parse_rule_files()
        if self.uses_ir_access:
            self._parse_access_csv_files()
        self._cross_check()
        return not any(item["severity"] == "ERROR" for item in self.findings)

    def _relpath(self, filepath):
        return os.path.relpath(filepath, self.module_path)

    def _add_finding(self, severity, message, model=None, file=None):
        finding = {"severity": severity, "message": message}
        if model:
            finding["model"] = model
        if file:
            finding["file"] = file
        self.findings.append(finding)

    def _find_models(self):
        """Find models with a _name attribute, matching check_acls.py."""
        search_dirs = []

        models_dir = os.path.join(self.module_path, "models")
        if os.path.isdir(models_dir):
            search_dirs.append(models_dir)
        else:
            search_dirs.append(self.module_path)

        wizards_dir = os.path.join(self.module_path, "wizards")
        if os.path.isdir(wizards_dir):
            search_dirs.append(wizards_dir)

        for search_dir in search_dirs:
            for root, _dirs, files in os.walk(search_dir):
                for filename in files:
                    if not filename.endswith(".py") or filename.startswith("__"):
                        continue
                    filepath = os.path.join(root, filename)
                    self._extract_models_from_file(filepath)

    def _extract_models_from_file(self, filepath):
        """Extract model names and company_id assignments from a Python file."""
        try:
            with open(filepath, "r", encoding="utf-8") as handle:
                content = handle.read()
            tree = ast.parse(content)
        except (SyntaxError, OSError) as exc:
            self._add_finding(
                "WARNING",
                f"Could not parse {self._relpath(filepath)}: {exc}",
                file=self._relpath(filepath),
            )
            return

        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue

            model_name = None
            is_abstract = False
            has_company = False

            for item in node.body:
                if not isinstance(item, ast.Assign):
                    continue
                if len(item.targets) != 1:
                    continue
                target = item.targets[0]
                if not isinstance(target, ast.Name):
                    continue

                if target.id == "_name" and isinstance(item.value, ast.Constant):
                    model_name = item.value.value
                elif target.id == "_auto" and isinstance(item.value, ast.Constant):
                    if item.value.value is False:
                        is_abstract = True
                elif target.id == "company_id":
                    has_company = True

            if model_name and not is_abstract:
                self.models_found[model_name] = {
                    "file": self._relpath(filepath),
                    "company_id": has_company,
                }

    def _parse_rule_files(self):
        """Parse ir.rule records from every XML file in the module."""
        for root, _dirs, files in os.walk(self.module_path):
            for filename in files:
                if not filename.endswith(".xml"):
                    continue
                filepath = os.path.join(root, filename)
                self._parse_rule_file(filepath)

    def _parse_rule_file(self, filepath):
        """Parse a single XML file for ir.rule records."""
        rel_path = self._relpath(filepath)
        try:
            tree = ET.parse(filepath)
        except (ET.ParseError, OSError) as exc:
            self._add_finding(
                "WARNING",
                f"Could not parse {rel_path}: {exc}",
                file=rel_path,
            )
            return

        for record in tree.findall(".//record"):
            if record.get("model") != "ir.rule":
                continue
            if self.uses_ir_access:
                self._add_finding(
                    "WARNING",
                    (
                        f"ir.rule in {rel_path} is leftover from Odoo 14.0-19.0. "
                        "Odoo 20.0 record rules belong in ir.access.csv."
                    ),
                    file=rel_path,
                )
                continue
            self.rules.append(self._read_rule(record, rel_path))

    def _parse_access_csv_files(self):
        """Parse 20.0 restriction rows from ir.access.csv files."""
        for root, _dirs, files in os.walk(self.module_path):
            for filename in files:
                if filename != "ir.access.csv":
                    continue
                filepath = os.path.join(root, filename)
                self._parse_access_csv_file(filepath)

    def _parse_access_csv_file(self, filepath):
        """Read restriction rows (empty group) from one ir.access.csv file."""
        rel_path = self._relpath(filepath)
        try:
            with open(filepath, "r", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                for row in reader:
                    row_id = (row.get("id") or "").lstrip()
                    if row_id.startswith("#"):
                        continue
                    group_ref = (
                        row.get("group_id/id") or row.get("group_id:id") or ""
                    ).strip()
                    if group_ref:
                        continue
                    model_ref = (
                        row.get("model_id") or row.get("model_id:id") or ""
                    ).strip()
                    if not model_ref or model_ref.startswith("#"):
                        continue
                    if model_ref.startswith("model_"):
                        model_name = model_ref[6:].replace("_", ".")
                    else:
                        model_name = model_ref
                    domain_value = (row.get("domain") or "").strip()
                    self.rules.append({
                        "model": model_name,
                        "file": rel_path,
                        "has_domain": bool(domain_value),
                        "domain": domain_value,
                        "global": True,
                        "xml_id": row_id,
                    })
        except (OSError, csv.Error) as exc:
            self._add_finding(
                "WARNING",
                f"Could not parse {rel_path}: {exc}",
                file=rel_path,
            )

    def _field_map(self, record):
        fields = {}
        for field in record.findall("field"):
            name = field.get("name")
            if name:
                fields[name] = field
        return fields

    def _field_text(self, field):
        if field is None:
            return None
        text = (field.text or "").strip()
        if text:
            return text
        eval_attr = field.get("eval")
        if eval_attr is not None:
            return eval_attr.strip()
        return ""

    def _groups_empty(self, field):
        if field is None:
            return True
        text = (field.text or "").strip()
        eval_attr = (field.get("eval") or "").strip()
        ref_attr = (field.get("ref") or "").strip()
        if text or ref_attr:
            return False
        if not eval_attr or eval_attr in ("[]", "()", "False", "None"):
            return True
        return False

    def _normalize_model_token(self, value):
        """Treat '.' and '_' as equivalent when matching model XML ids."""
        if not value:
            return None
        return value.replace(".", "_")

    def _resolve_model_ref(self, ref):
        if not ref:
            return None
        local = ref.rsplit(".", 1)[-1]
        if local.startswith("model_"):
            return local[6:]
        return None

    def _model_name_for_token(self, token):
        """Return the discovered _name that matches a normalized XML id."""
        normalized = self._normalize_model_token(token)
        if not normalized:
            return None
        for model_name in self.models_found:
            if self._normalize_model_token(model_name) == normalized:
                return model_name
        return token.replace("_", ".")

    def _read_rule(self, record, rel_path):
        fields = self._field_map(record)
        model_field = fields.get("model_id")
        model_ref = model_field.get("ref") if model_field is not None else None
        model_name = self._resolve_model_ref(model_ref)
        domain_value = self._field_text(fields.get("domain_force"))
        has_domain = bool(domain_value)
        is_global = self._groups_empty(fields.get("groups"))
        return {
            "model": model_name,
            "file": rel_path,
            "has_domain": has_domain,
            "global": is_global,
            "xml_id": record.get("id"),
        }

    def _cross_check(self):
        """Apply coverage, domain_force, and global-rule checks."""
        covered_models = set()

        for rule in self.rules:
            model_token = rule["model"]
            model_name = self._model_name_for_token(model_token)
            rel_path = rule["file"]

            if not rule["has_domain"]:
                if self.uses_ir_access:
                    if model_name:
                        message = (
                            f"Restriction for model '{model_name}' is missing a "
                            f"domain in {rel_path}."
                        )
                    else:
                        message = (
                            f"Restriction in {rel_path} is missing a domain "
                            "and its model_id could not be resolved."
                        )
                elif model_name:
                    message = (
                        f"ir.rule for model '{model_name}' is missing domain_force "
                        f"in {rel_path}."
                    )
                else:
                    message = (
                        f"ir.rule in {rel_path} is missing domain_force "
                        "and its model_id could not be resolved."
                    )
                self._add_finding(
                    "ERROR",
                    message,
                    model=model_name,
                    file=rel_path,
                )

            domain_value = rule.get("domain") or ""
            covers_company = (
                rule["has_domain"]
                and (
                    not self.uses_ir_access
                    or "company_id" in domain_value
                )
            )
            if model_token and covers_company:
                covered_models.add(self._normalize_model_token(model_token))

            model_info = self.models_found.get(model_name) if model_name else None
            if (
                rule["global"]
                and model_info is not None
                and not model_info["company_id"]
            ):
                kind = "restriction" if self.uses_ir_access else "ir.rule"
                self._add_finding(
                    "WARNING",
                    (
                        f"Global {kind} for model '{model_name}' has no groups "
                        f"and the model is not multi-company ({rel_path})."
                    ),
                    model=model_name,
                    file=rel_path,
                )

        for model_name, info in sorted(self.models_found.items()):
            if (
                info["company_id"]
                and self._normalize_model_token(model_name) not in covered_models
            ):
                missing = (
                    "no company restriction in ir.access.csv"
                    if self.uses_ir_access
                    else "no ir.rule"
                )
                self._add_finding(
                    "ERROR",
                    (
                        f"Model '{model_name}' has company_id but {missing} "
                        f"({info['file']})."
                    ),
                    model=model_name,
                    file=info["file"],
                )

    def print_report(self, json_output=False):
        """Print the ir.rule coverage report."""
        errors = [item for item in self.findings if item["severity"] == "ERROR"]
        warnings = [item for item in self.findings if item["severity"] == "WARNING"]

        if json_output:
            print(json.dumps({
                "rules": self.findings,
                "summary": {
                    "success": len(errors) == 0,
                    "errors": len(errors),
                    "warnings": len(warnings),
                },
            }, indent=2))
            return

        module_name = os.path.basename(self.module_path)
        print(f"\n{'=' * 60}")
        print(f"ir.rule Coverage Report: {module_name}")
        print(f"{'=' * 60}")

        if self.models_found:
            print(f"\nModels ({len(self.models_found)}):")
            for model_name, info in sorted(self.models_found.items()):
                company = "multi-company" if info["company_id"] else "no company_id"
                print(f"  {model_name}  ({info['file']}, {company})")

        if errors:
            print(f"\nERRORS ({len(errors)}):")
            for finding in errors:
                print(f"  • {finding['message']}")

        if warnings:
            print(f"\nWARNINGS ({len(warnings)}):")
            for finding in warnings:
                print(f"  • {finding['message']}")

        if not errors and not warnings:
            print("\nAll ir.rule checks passed.")
        elif not errors:
            print(f"\nir.rule checks passed with {len(warnings)} warnings.")
        else:
            print(f"\nir.rule checks FAILED ({len(errors)} errors).")

        print(f"{'=' * 60}\n")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description=(
            "Check ir.rule coverage (14.0-19.0) or ir.access.csv restrictions "
            "(20.0) for models in an Odoo module."
        ),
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

    checker = RuleChecker(args.path)
    success = checker.check()
    checker.print_report(json_output=args.json)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
