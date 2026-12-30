#!/usr/bin/env python3
"""Check HTTP controller routes for missing auth and public JSON exposure.

Parses @http.route, @route, and @odoo.http.route decorators with the AST.
Does not import or execute Odoo.

Usage:
    python check_controllers.py [path_to_module]
    python check_controllers.py [path_to_module] --json

Exit codes:
    0 — No ERROR findings (warnings are allowed).
    1 — One or more ERROR findings detected.
    2 — Incorrect CLI usage.
"""

import argparse
import ast
import json
import os
import sys

SKIP_DIR_NAMES = {"tests", "__pycache__"}
PUBLIC_AUTH = {"public", "none"}
JSON_TYPES = {"json", "jsonrpc", "json2"}
SAFE_PUBLIC_PREFIXES = ("/web", "/my")


class ControllerChecker:
    """Verifies controller route authentication and public JSON CSRF flags."""

    def __init__(self, module_path):
        self.module_path = os.path.abspath(module_path)
        self.findings = []
        self.series = self._detect_series()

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
        version = str(manifest.get("version", ""))
        parts = version.split(".")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            return f"{parts[0]}.{parts[1]}"
        return None

    def check(self):
        """Scan module Python files for insecure controller routes.

        Returns:
            bool: True if there are no ERROR findings, False otherwise.
        """
        self._scan_python_files()
        return not any(item["severity"] == "ERROR" for item in self.findings)

    def _relpath(self, filepath):
        return os.path.relpath(filepath, self.module_path)

    def _add_finding(self, severity, message, file=None, route=None):
        finding = {"severity": severity, "message": message}
        if file:
            finding["file"] = file
        if route:
            finding["route"] = route
        self.findings.append(finding)

    def _scan_python_files(self):
        if not os.path.isdir(self.module_path):
            return

        for root, dirs, files in os.walk(self.module_path):
            dirs[:] = [name for name in dirs if name not in SKIP_DIR_NAMES]
            for filename in files:
                if not filename.endswith(".py"):
                    continue
                self._check_file(os.path.join(root, filename))

    def _check_file(self, filepath):
        rel_path = self._relpath(filepath)
        try:
            with open(filepath, "r", encoding="utf-8") as handle:
                content = handle.read()
            tree = ast.parse(content)
        except (SyntaxError, OSError) as exc:
            self._add_finding(
                "WARNING",
                f"Could not parse {rel_path}: {exc}",
                file=rel_path,
            )
            return

        bindings = _RouteBindings.from_tree(tree)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                call = _route_call(decorator, bindings)
                if call is None:
                    continue
                self._check_route_call(call, rel_path)

    def _check_route_call(self, call, rel_path):
        routes = _extract_routes(call)
        keywords = {
            keyword.arg: keyword.value
            for keyword in call.keywords
            if keyword.arg
        }
        display_route = routes[0] if routes else None

        auth_node = keywords.get("auth")
        auth_value = _constant_str(auth_node) if auth_node is not None else None
        type_value = _constant_str(keywords.get("type"))
        csrf_declared = "csrf" in keywords

        if auth_node is None and routes:
            route_label = display_route or "<unknown>"
            self._add_finding(
                "ERROR",
                f"Route '{route_label}' is missing auth ({rel_path}).",
                file=rel_path,
                route=display_route,
            )

        if (
            type_value == "json"
            and self.series
            and self.series >= "19.0"
        ):
            route_label = display_route or "<unknown>"
            self._add_finding(
                "WARNING",
                (
                    f"Route '{route_label}' uses type='json', a deprecated "
                    f"alias of type='jsonrpc' since 19.0 ({rel_path})."
                ),
                file=rel_path,
                route=display_route,
            )

        if (
            auth_value == "bearer"
            and self.series == "20.0"
            and "bearer_scope" not in keywords
        ):
            route_label = display_route or "<unknown>"
            self._add_finding(
                "ERROR",
                (
                    f"Route '{route_label}' uses auth='bearer' without "
                    f"bearer_scope ({rel_path})."
                ),
                file=rel_path,
                route=display_route,
            )

        if (
            type_value in JSON_TYPES
            and auth_value in PUBLIC_AUTH
            and not csrf_declared
        ):
            route_label = display_route or "<unknown>"
            self._add_finding(
                "ERROR",
                (
                    f"JSON route '{route_label}' uses auth='{auth_value}' "
                    f"without declaring csrf ({rel_path})."
                ),
                file=rel_path,
                route=display_route,
            )

        if auth_value in PUBLIC_AUTH:
            exposed = [
                route for route in routes if not _is_safe_public_route(route)
            ]
            if not routes:
                exposed = [None]
            for route in exposed:
                route_label = route or "<unknown>"
                self._add_finding(
                    "WARNING",
                    (
                        f"Route '{route_label}' uses auth='{auth_value}' "
                        f"outside /web and /my prefixes ({rel_path})."
                    ),
                    file=rel_path,
                    route=route,
                )

    def print_report(self, json_output=False):
        """Print the controller security report."""
        errors = [item for item in self.findings if item["severity"] == "ERROR"]
        warnings = [item for item in self.findings if item["severity"] == "WARNING"]

        if json_output:
            print(json.dumps({
                "controllers": self.findings,
                "summary": {
                    "success": len(errors) == 0,
                    "errors": len(errors),
                    "warnings": len(warnings),
                },
            }, indent=2))
            return

        module_name = os.path.basename(self.module_path)
        print(f"\n{'=' * 60}")
        print(f"Controller Route Report: {module_name}")
        print(f"{'=' * 60}")

        if errors:
            print(f"\nERRORS ({len(errors)}):")
            for finding in errors:
                print(f"  • {finding['message']}")

        if warnings:
            print(f"\nWARNINGS ({len(warnings)}):")
            for finding in warnings:
                print(f"  • {finding['message']}")

        if not errors and not warnings:
            print("\nAll controller route checks passed.")
        elif not errors:
            print(f"\nController route checks passed with {len(warnings)} warnings.")
        else:
            print(f"\nController route checks FAILED ({len(errors)} errors).")

        print(f"{'=' * 60}\n")


class _RouteBindings:
    """Names that refer to Odoo HTTP route decorators in one module."""

    def __init__(self):
        self.http_names = set()
        self.route_names = set()
        self.odoo_names = set()

    @classmethod
    def from_tree(cls, tree):
        bindings = cls()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                bindings._read_import(node)
            elif isinstance(node, ast.ImportFrom):
                bindings._read_import_from(node)
        return bindings

    def _read_import(self, node):
        for alias in node.names:
            if alias.name == "odoo":
                self.odoo_names.add(alias.asname or "odoo")
            elif alias.name == "odoo.http":
                self.odoo_names.add("odoo")
                if alias.asname:
                    self.http_names.add(alias.asname)

    def _read_import_from(self, node):
        module = node.module or ""
        for alias in node.names:
            local = alias.asname or alias.name
            if module == "odoo" and alias.name == "http":
                self.http_names.add(local)
            elif module in ("odoo", "odoo.http") and alias.name == "route":
                self.route_names.add(local)


def _route_call(decorator, bindings):
    if not isinstance(decorator, ast.Call):
        return None
    func = decorator.func
    if isinstance(func, ast.Name) and func.id in bindings.route_names:
        return decorator
    if not isinstance(func, ast.Attribute) or func.attr != "route":
        return None
    value = func.value
    if isinstance(value, ast.Name) and (
        value.id in bindings.http_names or value.id == "http"
    ):
        return decorator
    if (
        isinstance(value, ast.Attribute)
        and value.attr == "http"
        and isinstance(value.value, ast.Name)
        and (value.value.id in bindings.odoo_names or value.value.id == "odoo")
    ):
        return decorator
    return None


def _constant_str(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _extract_routes(call):
    route_node = call.args[0] if call.args else None
    if route_node is None:
        for keyword in call.keywords:
            if keyword.arg == "route":
                route_node = keyword.value
                break
    if route_node is None:
        return []

    single = _constant_str(route_node)
    if single is not None:
        return [single]

    if isinstance(route_node, (ast.List, ast.Tuple)):
        routes = []
        for element in route_node.elts:
            value = _constant_str(element)
            if value is not None:
                routes.append(value)
        return routes
    return []


def _is_safe_public_route(route):
    for prefix in SAFE_PUBLIC_PREFIXES:
        if route == prefix or route.startswith(prefix + "/"):
            return True
    return False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Check controller routes for missing auth and public JSON exposure.",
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

    checker = ControllerChecker(args.path)
    success = checker.check()
    checker.print_report(json_output=args.json)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
