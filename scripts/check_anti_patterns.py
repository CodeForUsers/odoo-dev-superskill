#!/usr/bin/env python3
"""Check for common anti-patterns in Odoo module code.

Scans Python and XML files for known anti-patterns including:
- cr.commit() outside migrations/crons
- Bare except clauses (except: pass)
- SQL injection via string concatenation
- Direct use of deprecated record._cr, record._uid, record._context
- Use of <tree> in Odoo 18.0+ modules
- Use of deprecated methods (name_get, read_group) in newer versions

Usage:
    python check_anti_patterns.py [path_to_module] [--version VERSION]

Exit codes:
    0 — No ERROR findings (warnings are allowed).
    1 — One or more ERROR findings detected.
"""

import argparse
import ast
import os
import re
import sys

# Import version detection from sibling script
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
try:
    from detect_odoo_version import detect_odoo_version
except ImportError:
    detect_odoo_version = None

_STRING_LITERAL_RE = re.compile(
    r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
)

_SQL_INJECTION_MESSAGE = (
    "Potential SQL injection: string formatting/concatenation "
    "in cr.execute(). Use parameterized queries or SQL() wrapper."
)


def _is_cursor_execute(func):
    """Return True for cr.execute / _cr.execute calls."""
    if not isinstance(func, ast.Attribute) or func.attr != "execute":
        return False
    value = func.value
    if isinstance(value, ast.Name) and value.id in ("cr", "_cr"):
        return True
    if isinstance(value, ast.Attribute) and value.attr in ("cr", "_cr"):
        return True
    return False


def _first_execute_arg(node):
    """Return the first argument passed to cr.execute, if any."""
    if node.args:
        return node.args[0]
    if node.keywords:
        return node.keywords[0].value
    return None


def _unsafe_sql_expr(node):
    """Return True when the SQL argument is built with f-string, %, + or .format(."""
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.Add)):
        return True
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "format"
    ):
        return True
    return False


def translation_uses_dynamic_format(line):
    """Return True when a translation call is formatted dynamically.

    Static placeholders are valid, including
    ``self.env._("... %(name)s ...", name=value)``.
    F-strings, and ``%`` or ``.format()`` applied to the translation call
    result (or to the message before it is translated), are not.
    """
    if re.search(r'\b(?:self\.env\._|_)\s*\(\s*f["\']', line):
        return True
    masked = _STRING_LITERAL_RE.sub('""', line)
    call = r'\b(?:self\.env\._|_)\s*\('
    if re.search(call + r'[^)]*(?:%|\.format\s*\()', masked):
        return True
    if re.search(call + r'[^)]*\)\s*(?:%|\.format\s*\()', masked):
        return True
    return False


class AntiPatternChecker:
    """Scans Odoo module files for anti-patterns."""

    def __init__(self, module_path, odoo_version=None):
        self.module_path = os.path.abspath(module_path)
        self.odoo_version = odoo_version
        self.findings = []

    def check_all(self):
        """Run all checks on the module."""
        # Detect version if not provided
        if not self.odoo_version and detect_odoo_version:
            self.odoo_version = detect_odoo_version(self.module_path)

        # Scan Python files
        for filepath in self._find_files("*.py"):
            self._check_python_file(filepath)

        # Scan XML files
        for filepath in self._find_files("*.xml"):
            self._check_xml_file(filepath)

        return not any(f["severity"] == "ERROR" for f in self.findings)

    def _find_files(self, pattern):
        """Find files matching a glob pattern recursively."""
        import fnmatch

        for root, _dirs, files in os.walk(self.module_path):
            # Skip hidden directories and __pycache__
            if any(
                part.startswith(".") or part == "__pycache__"
                for part in root.split(os.sep)
            ):
                continue

            for filename in files:
                if fnmatch.fnmatch(filename, pattern):
                    yield os.path.join(root, filename)

    def _add_finding(self, filepath, line_num, severity, message):
        """Add a finding to the results."""
        rel_path = os.path.relpath(filepath, self.module_path)
        self.findings.append({
            "file": rel_path,
            "line": line_num,
            "severity": severity,
            "message": message,
        })

    def _check_python_file(self, filepath):
        """Check a Python file for anti-patterns."""
        # Skip migration scripts (cr.commit is allowed there)
        rel_path = os.path.relpath(filepath, self.module_path)
        is_migration = "migrations/" in rel_path or "migration" in os.path.basename(filepath)

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                source = f.read()
                lines = source.splitlines(keepends=True)
        except (OSError, UnicodeDecodeError):
            return

        sql_checked_with_ast = self._check_sql_execute_ast(filepath, source)

        for i, line in enumerate(lines, start=1):
            stripped = line.strip()

            # Skip comments
            if stripped.startswith("#"):
                continue

            # 1. cr.commit() outside migrations
            if not is_migration and re.search(
                r"\bcr\.commit\s*\(\s*\)", stripped
            ):
                self._add_finding(
                    filepath, i, "ERROR",
                    "cr.commit() found outside migration script. "
                    "Never use cr.commit() in business logic."
                )

            # 2. Bare except
            if re.match(r"^\s*except\s*:\s*$", line):
                self._add_finding(
                    filepath, i, "ERROR",
                    "Bare 'except:' clause. Always catch specific exceptions."
                )

            # 3. except + pass (swallowing errors)
            if re.match(r"^\s*except\s+\w*.*:\s*$", line):
                # Check if next non-empty line is just 'pass'
                for j in range(i, min(i + 3, len(lines))):
                    next_line = lines[j].strip()
                    if next_line and next_line != "":
                        if next_line == "pass":
                            self._add_finding(
                                filepath, i, "WARNING",
                                "'except: pass' pattern. Errors should be "
                                "logged or re-raised, not silently swallowed."
                            )
                        break

            # 4. SQL injection via string concatenation (regex fallback)
            if not sql_checked_with_ast and (
                re.search(
                    r'cr\.execute\s*\(\s*["\'].*["\']\s*%\s*', stripped
                ) or re.search(
                    r'cr\.execute\s*\(\s*["\'].*["\']\s*\+', stripped
                ) or re.search(
                    r'cr\.execute\s*\(\s*f["\']', stripped
                ) or re.search(
                    r'cr\.execute\s*\(.*\.format\s*\(', stripped
                )
            ):
                self._add_finding(
                    filepath, i, "ERROR",
                    _SQL_INJECTION_MESSAGE,
                )

            # 5. Deprecated record._cr, record._uid, record._context (19.0+)
            if self.odoo_version and self.odoo_version >= "19.0":
                if re.search(r'\bself\._cr\b', stripped):
                    self._add_finding(
                        filepath, i, "WARNING",
                        "self._cr is deprecated in 19.0+. Use self.env.cr instead."
                    )
                if re.search(r'\bself\._uid\b', stripped):
                    self._add_finding(
                        filepath, i, "WARNING",
                        "self._uid is deprecated in 19.0+. Use self.env.uid instead."
                    )
                if re.search(r'\bself\._context\b', stripped):
                    self._add_finding(
                        filepath, i, "WARNING",
                        "self._context is deprecated in 19.0+. "
                        "Use self.env.context instead."
                    )

            # 6. Deprecated name_get (17.0+)
            if self.odoo_version and self.odoo_version >= "17.0":
                if re.search(r'\bdef\s+name_get\s*\(', stripped):
                    self._add_finding(
                        filepath, i, "WARNING",
                        f"name_get() is deprecated in {self.odoo_version}. "
                        "Use _compute_display_name instead."
                    )

            # 7. Deprecated read_group (18.0+)
            if self.odoo_version and self.odoo_version >= "18.0":
                if re.search(r'\.read_group\s*\(', stripped):
                    self._add_finding(
                        filepath, i, "WARNING",
                        "read_group() is deprecated in 18.0+. "
                        "Use _read_group() or formatted_read_group() instead."
                    )

            # 8. Deprecated expression.AND/OR in Odoo 19.0+
            if self.odoo_version and self.odoo_version >= "19.0":
                if re.search(r'\bexpression\.(?:AND|OR)\b', stripped):
                    self._add_finding(
                        filepath, i, "WARNING",
                        "expression.AND/OR is deprecated in Odoo 19.0+. "
                        "Use odoo.fields.Domain.AND / Domain.OR instead."
                    )

            # 9. Dynamic string formatting in translations _(...)
            if translation_uses_dynamic_format(stripped):
                self._add_finding(
                    filepath, i, "WARNING",
                    "Dynamic string formatting inside translation call _(...). "
                    "Translate only static literals; pass dynamic parameters as arguments."
                )

            # 10. _sql_constraints ignored in Odoo 19.0+
            if self.odoo_version and self.odoo_version >= "19.0":
                if re.search(r"\b_sql_constraints\b", stripped):
                    self._add_finding(
                        filepath, i, "ERROR",
                        "_sql_constraints is ignored in Odoo 19.0+. "
                        "Use models.Constraint, models.Index or models.UniqueIndex."
                    )

            # 11. Using sudo() without apparent reason
            sudo_count = stripped.count(".sudo()")
            if sudo_count:
                if sudo_count > 1:
                    message = (
                        f"Multiple sudo() calls ({sudo_count}) on one line. "
                        "Review if all are necessary."
                    )
                else:
                    message = (
                        "Use of sudo() detected. Review if privilege "
                        "escalation is necessary."
                    )
                self._add_finding(filepath, i, "WARNING", message)

    def _check_sql_execute_ast(self, filepath, source):
        """Flag unsafe cr.execute() first arguments, including multiline calls.

        Returns True when the file parsed successfully and AST checks ran.
        """
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return False

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not _is_cursor_execute(node.func):
                continue
            first_arg = _first_execute_arg(node)
            if first_arg is not None and _unsafe_sql_expr(first_arg):
                self._add_finding(
                    filepath,
                    getattr(node, "lineno", 1),
                    "ERROR",
                    _SQL_INJECTION_MESSAGE,
                )
        return True

    def _check_xml_file(self, filepath):
        """Check an XML file for anti-patterns."""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except (OSError, UnicodeDecodeError):
            return

        for i, line in enumerate(lines, start=1):
            # 1. <tree> in 18.0+ modules
            if self.odoo_version and self.odoo_version >= "18.0":
                if re.search(r"<tree\b", line) and not line.strip().startswith("<!--"):
                    self._add_finding(
                        filepath, i, "ERROR",
                        f"<tree> tag found in Odoo {self.odoo_version} module. "
                        "Must use <list> instead (breaking change in 18.0)."
                    )
                if re.search(r"</tree>", line) and not line.strip().startswith("<!--"):
                    self._add_finding(
                        filepath, i, "ERROR",
                        f"</tree> closing tag found in Odoo {self.odoo_version} module. "
                        "Must use </list> instead."
                    )

            # 2. <list> in 16.0/17.0 modules
            if self.odoo_version and self.odoo_version in ("16.0", "17.0"):
                if re.search(r"<list\b", line) and not line.strip().startswith("<!--"):
                    self._add_finding(
                        filepath, i, "ERROR",
                        f"<list> tag found in Odoo {self.odoo_version} module. "
                        "Must use <tree> instead (<list> is only for 18.0+)."
                    )

            # 3. view_mode with 'tree' in 18.0+
            if self.odoo_version and self.odoo_version >= "18.0":
                if re.search(r'view_mode.*tree', line, re.IGNORECASE):
                    self._add_finding(
                        filepath, i, "WARNING",
                        "view_mode contains 'tree'. "
                        "In 18.0+ use 'list' instead of 'tree'."
                    )

            # 4. Old-style attrs (deprecated in 17.0+)
            if self.odoo_version and self.odoo_version >= "17.0":
                if re.search(r'\battrs\s*=\s*["\']', line):
                    self._add_finding(
                        filepath, i, "WARNING",
                        "'attrs' attribute is deprecated in 17.0+. "
                        "Use direct attributes (invisible, readonly, required) instead."
                    )

    def print_report(self, json_output=False):
        """Print the findings report."""
        if json_output:
            import json
            errors = len([f for f in self.findings if f["severity"] == "ERROR"])
            warnings = len([f for f in self.findings if f["severity"] == "WARNING"])
            print(json.dumps({
                "findings": self.findings,
                "summary": {
                    "errors": errors,
                    "warnings": warnings,
                    "success": errors == 0
                }
            }, indent=2))
            return

        module_name = os.path.basename(self.module_path)
        version_str = self.odoo_version or "unknown"

        print(f"\n{'=' * 60}")
        print(f"Anti-Pattern Check Report: {module_name} (Odoo {version_str})")
        print(f"{'=' * 60}")

        if not self.findings:
            print("\n✅ No anti-patterns found!")
            print(f"{'=' * 60}\n")
            return

        errors = [f for f in self.findings if f["severity"] == "ERROR"]
        warnings = [f for f in self.findings if f["severity"] == "WARNING"]

        if errors:
            print(f"\n❌ ERRORS ({len(errors)}):")
            for finding in errors:
                print(
                    f"  {finding['file']}:{finding['line']} — "
                    f"{finding['message']}"
                )

        if warnings:
            print(f"\n⚠️  WARNINGS ({len(warnings)}):")
            for finding in warnings:
                print(
                    f"  {finding['file']}:{finding['line']} — "
                    f"{finding['message']}"
                )

        print(f"\n{'=' * 60}")
        print(
            f"Total: {len(errors)} errors, {len(warnings)} warnings"
        )
        print(f"{'=' * 60}\n")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Check for common anti-patterns in Odoo module code.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=os.getcwd(),
        help="Path to the Odoo module (default: current directory)",
    )
    parser.add_argument(
        "--version",
        help="Target Odoo version (e.g. 18.0, 20.0)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print results as JSON",
    )
    args = parser.parse_args()

    checker = AntiPatternChecker(args.path, odoo_version=args.version)
    checker.check_all()
    checker.print_report(json_output=args.json)

    success = not any(f["severity"] == "ERROR" for f in checker.findings)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
