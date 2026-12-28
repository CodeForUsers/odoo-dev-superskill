#!/usr/bin/env python3
"""Check Odoo HTTP controllers for auth and CSRF declarations.

Walks ``@http.route`` decorators with the AST. Odoo is not imported or run.

Checks:
- ERROR if a route is missing ``auth``.
- ERROR if ``type='json'`` or ``type='jsonrpc'`` uses ``auth='public'`` or
  ``auth='none'`` and ``csrf`` is not declared.
- WARNING if ``auth='public'`` or ``auth='none'`` is used on a route that
  does not start with ``/web`` or ``/my``.

A module whose ``controllers/`` directory is empty (scaffold default) passes.

Usage:
    python check_controllers.py [path_to_module] [--json]

Exit codes:
    0 — No ERROR findings (warnings are allowed).
    1 — One or more ERROR findings, or the check could not run.
    2 — Bad usage.
"""

import argparse
import ast
import json
import os
import sys

_SKIP_DIR_NAMES = {
    "__pycache__",
    ".git",
    ".hg",
    ".svn",
    ".tox",
    ".venv",
    "node_modules",
    "venv",
}
_JSON_TYPES = {"json", "jsonrpc"}
_OPEN_AUTH = {"public", "none"}
_SAFE_PUBLIC_PREFIXES = ("/web", "/my")


def _const_value(node):
    """Return a constant AST value, or None when it is not a literal."""
    if isinstance(node, ast.Constant):
        return node.value
    return None


def _is_route_decorator(decorator, route_names, http_names):
    """Return True when *decorator* is an @http.route / @route call."""
    call = decorator if isinstance(decorator, ast.Call) else None
    func = call.func if call is not None else decorator

    if isinstance(func, ast.Name) and func.id in route_names:
        return True

    if isinstance(func, ast.Attribute) and func.attr == "route":
        value = func.value
        if isinstance(value, ast.Name) and value.id in http_names:
            return True
        if (
            isinstance(value, ast.Attribute)
            and value.attr == "http"
            and isinstance(value.value, ast.Name)
            and value.value.id == "odoo"
        ):
            return True

    return False


def _collect_aliases(tree):
    """Collect local names bound to odoo.http and odoo.http.route."""
    http_names = {"http"}
    route_names = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "odoo.http":
                    # ``import odoo.http`` keeps the dotted form; handled above.
                    continue
        elif isinstance(node, ast.ImportFrom):
            if node.module == "odoo":
                for alias in node.names:
                    if alias.name == "http":
                        http_names.add(alias.asname or "http")
            elif node.module == "odoo.http":
                for alias in node.names:
                    if alias.name == "route":
                        route_names.add(alias.asname or "route")
                    elif alias.name == "http":
                        http_names.add(alias.asname or "http")

    return route_names, http_names


def _keyword_map(call):
    """Return declared keyword arguments of a decorator call."""
    keywords = {}
    if not isinstance(call, ast.Call):
        return keywords
    for keyword in call.keywords:
        if keyword.arg is None:
            continue
        keywords[keyword.arg] = keyword.value
    return keywords


def _route_paths(call):
    """Extract literal route paths from the decorator, or None if unknown."""
    if not isinstance(call, ast.Call):
        return None

    route_node = None
    if call.args:
        route_node = call.args[0]
    else:
        for keyword in call.keywords:
            if keyword.arg == "route":
                route_node = keyword.value
                break

    if route_node is None:
        return None

    value = _const_value(route_node)
    if isinstance(value, str):
        return [value]

    if isinstance(route_node, (ast.List, ast.Tuple)):
        paths = []
        for element in route_node.elts:
            item = _const_value(element)
            if not isinstance(item, str):
                return None
            paths.append(item)
        return paths

    return None


def _starts_with_safe_prefix(path):
    """Return True when a public route lives under /web or /my."""
    if not path.startswith("/"):
        path = "/" + path
    return path.startswith(_SAFE_PUBLIC_PREFIXES)


class ControllerChecker:
    """Static auth/CSRF checker for Odoo @http.route handlers."""

    def __init__(self, module_path):
        self.module_path = os.path.abspath(module_path)
        self.routes = []
        self.findings = []

    def check(self):
        """Run all controller checks.

        Returns:
            bool: True if there are no ERROR findings.
        """
        if not os.path.isdir(self.module_path):
            self._add_finding(
                self.module_path,
                0,
                "ERROR",
                f"Module path is not a directory: {self.module_path}",
            )
            return False

        for filepath in self._iter_python_files():
            self._check_file(filepath)

        return not any(item["severity"] == "ERROR" for item in self.findings)

    def _iter_python_files(self):
        for root, dirs, files in os.walk(self.module_path):
            dirs[:] = [
                name
                for name in dirs
                if name not in _SKIP_DIR_NAMES and not name.startswith(".")
            ]
            for filename in files:
                if filename.endswith(".py"):
                    yield os.path.join(root, filename)

    def _add_finding(self, filepath, line_num, severity, message):
        rel_path = os.path.relpath(filepath, self.module_path)
        if rel_path.startswith(".."):
            rel_path = filepath
        self.findings.append({
            "file": rel_path,
            "line": line_num,
            "severity": severity,
            "message": message,
        })

    def _check_file(self, filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as handle:
                content = handle.read()
            tree = ast.parse(content, filename=filepath)
        except SyntaxError as exc:
            self._add_finding(
                filepath,
                exc.lineno or 0,
                "ERROR",
                f"Could not parse Python file: {exc.msg}",
            )
            return
        except OSError as exc:
            self._add_finding(
                filepath,
                0,
                "ERROR",
                f"Could not read Python file: {exc}",
            )
            return

        route_names, http_names = _collect_aliases(tree)

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if _is_route_decorator(decorator, route_names, http_names):
                    self._check_route(filepath, node, decorator)

    def _check_route(self, filepath, func_node, decorator):
        call = decorator if isinstance(decorator, ast.Call) else None
        keywords = _keyword_map(call)
        paths = _route_paths(call)
        line_num = getattr(decorator, "lineno", func_node.lineno)
        handler = func_node.name
        path_label = ", ".join(paths) if paths else "<dynamic>"

        auth_declared = "auth" in keywords
        auth_value = _const_value(keywords["auth"]) if auth_declared else None
        type_declared = "type" in keywords
        type_value = _const_value(keywords["type"]) if type_declared else "http"
        csrf_declared = "csrf" in keywords

        self.routes.append({
            "file": os.path.relpath(filepath, self.module_path),
            "line": line_num,
            "function": handler,
            "paths": paths or [],
            "auth": auth_value,
            "type": type_value,
            "csrf_declared": csrf_declared,
        })

        if not auth_declared:
            self._add_finding(
                filepath,
                line_num,
                "ERROR",
                f"Route '{path_label}' ({handler}) is missing auth.",
            )

        if (
            isinstance(type_value, str)
            and type_value in _JSON_TYPES
            and isinstance(auth_value, str)
            and auth_value in _OPEN_AUTH
            and not csrf_declared
        ):
            self._add_finding(
                filepath,
                line_num,
                "ERROR",
                f"Route '{path_label}' ({handler}) uses type='{type_value}' "
                f"with auth='{auth_value}' and does not declare csrf.",
            )

        if isinstance(auth_value, str) and auth_value in _OPEN_AUTH:
            unsafe_paths = []
            if paths is None:
                unsafe_paths.append(path_label)
            else:
                unsafe_paths.extend(
                    path for path in paths if not _starts_with_safe_prefix(path)
                )
            for path in unsafe_paths:
                self._add_finding(
                    filepath,
                    line_num,
                    "WARNING",
                    f"Route '{path}' ({handler}) uses auth='{auth_value}' "
                    f"outside /web and /my.",
                )

    def print_report(self, json_output=False):
        """Print the controller check report."""
        errors = [item for item in self.findings if item["severity"] == "ERROR"]
        warnings = [item for item in self.findings if item["severity"] == "WARNING"]
        success = len(errors) == 0

        if json_output:
            print(json.dumps({
                "routes": self.routes,
                "findings": self.findings,
                "summary": {
                    "success": success,
                    "errors": len(errors),
                    "warnings": len(warnings),
                    "routes": len(self.routes),
                },
            }, indent=2))
            return

        module_name = os.path.basename(self.module_path)
        print(f"\n{'=' * 60}")
        print(f"Controller Check Report: {module_name}")
        print(f"{'=' * 60}")

        if self.routes:
            print(f"\nRoutes ({len(self.routes)}):")
            for route in self.routes:
                paths = ", ".join(route["paths"]) if route["paths"] else "<dynamic>"
                print(
                    f"  {route['file']}:{route['line']} {route['function']} "
                    f"[{paths}] auth={route['auth']!r} type={route['type']!r}"
                )

        if errors:
            print(f"\nERRORS ({len(errors)}):")
            for finding in errors:
                print(
                    f"  {finding['file']}:{finding['line']} — "
                    f"{finding['message']}"
                )

        if warnings:
            print(f"\nWARNINGS ({len(warnings)}):")
            for finding in warnings:
                print(
                    f"  {finding['file']}:{finding['line']} — "
                    f"{finding['message']}"
                )

        if not self.findings:
            print("\nNo controller auth/CSRF issues found.")
        elif success:
            print(f"\nController check passed ({len(warnings)} warnings).")
        else:
            print(
                f"\nController check FAILED "
                f"({len(errors)} errors, {len(warnings)} warnings)."
            )

        print(f"{'=' * 60}\n")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Check Odoo HTTP controllers for auth and CSRF declarations.",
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
