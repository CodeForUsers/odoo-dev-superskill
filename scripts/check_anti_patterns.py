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
_SUDO_MESSAGE = (
    "Use of sudo(). Review if privilege escalation is necessary "
    "and keep it scoped to the minimum."
)
_PICKLE_MESSAGE = (
    "pickle can execute arbitrary code on load. Store or exchange data with JSON."
)
_EVAL_MESSAGE = (
    "eval()/exec() run attacker-controlled code. Use json.loads() or "
    "ast.literal_eval()."
)
_OPEN_MESSAGE = (
    "Built-in open() is not confined to addon paths. Use odoo.tools.file_open()."
)
_MUTABLE_DEFAULT_MESSAGE = (
    "Mutable default argument. Lists and dicts persist across calls; "
    "use None and create the value inside the function."
)
_ORDER_MESSAGE = (
    "_order must end on a unique field, usually id, so pagination and "
    "search(..., limit=1) stay stable."
)
_TRAW_MESSAGE_20 = (
    "t-raw is gone from Odoo 20 QWeb. Render with t-out."
)
_TRAW_MESSAGE_LEGACY = (
    "t-raw is deprecated. Render with t-out."
)
_TRAW_MESSAGE_14 = (
    "t-raw inserts unescaped HTML. Render text with t-esc."
)


def _is_cursor_name(name):
    """Return True for cursor names ``cr`` and any name ending in ``_cr``."""
    return name == "cr" or name.endswith("_cr")


def _is_cursor_execute(node):
    """Return True for cr.execute(...), *_cr.execute(...), and bare _cr.execute."""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if not isinstance(func, ast.Attribute) or func.attr != "execute":
        return False
    value = func.value
    if isinstance(value, ast.Name) and _is_cursor_name(value.id):
        return True
    return isinstance(value, ast.Attribute) and _is_cursor_name(value.attr)


def _unsafe_sql_argument(node):
    """Return True when the first execute() argument is dynamically built."""
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.Add)):
        return True
    if isinstance(node, ast.Call):
        func = node.func
        return isinstance(func, ast.Attribute) and func.attr == "format"
    return False


def _is_sudo_call(node):
    """Return True for any .sudo(...) call."""
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "sudo"
    )


def _is_pickle_use(node, pickle_names):
    """Return True for pickle.loads/load/dumps/dump calls."""
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return False
    if node.func.attr not in {"load", "loads", "dump", "dumps"}:
        return False
    value = node.func.value
    return isinstance(value, ast.Name) and value.id in pickle_names


def _is_eval_or_exec(node):
    """Return True for builtin eval() or exec()."""
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"eval", "exec"}
    )


def _is_builtin_open(node):
    """Return True for builtin open()."""
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "open"
    )


def _has_mutable_default(node):
    """Return True when a function default is a list, dict, or set."""
    defaults = list(node.args.defaults) + [
        default for default in node.args.kw_defaults if default is not None
    ]
    return any(
        isinstance(default, (ast.List, ast.Dict, ast.Set))
        for default in defaults
    )


def _order_missing_tiebreaker(node):
    """Return True when _order is a string that does not end on id."""
    if not isinstance(node, ast.Assign) or len(node.targets) != 1:
        return False
    target = node.targets[0]
    if not isinstance(target, ast.Name) or target.id != "_order":
        return False
    if not isinstance(node.value, ast.Constant) or not isinstance(node.value.value, str):
        return False
    parts = [part.strip() for part in node.value.value.split(",") if part.strip()]
    if not parts:
        return False
    last = parts[-1].split()[0]
    return last != "id"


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
            # Skip hidden directories and __pycache__ relative to the module.
            rel_root = os.path.relpath(root, self.module_path)
            parts = [] if rel_root == "." else rel_root.split(os.sep)
            if any(
                part.startswith(".") or part == "__pycache__"
                for part in parts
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
        except (OSError, UnicodeDecodeError):
            return

        lines = source.splitlines(keepends=True)
        self._check_python_ast(filepath, source)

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

            # 6. Deprecated or removed name_get
            if self.odoo_version and self.odoo_version >= "17.0":
                if re.search(r'\bdef\s+name_get\s*\(', stripped):
                    if self.odoo_version >= "18.0":
                        message = (
                            f"name_get() is removed in {self.odoo_version}. "
                            "Use _compute_display_name instead."
                        )
                    else:
                        message = (
                            f"name_get() is deprecated in {self.odoo_version}. "
                            "Use _compute_display_name instead."
                        )
                    self._add_finding(
                        filepath, i, "WARNING",
                        message,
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

    def _check_python_ast(self, filepath, source):
        """Flag unsafe SQL execute() arguments and any sudo() call."""
        try:
            tree = ast.parse(source)
        except SyntaxError:
            self._check_python_sql_and_sudo_fallback(filepath, source)
            return

        pickle_names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "pickle" or alias.name.startswith("pickle."):
                        pickle_names.add(alias.asname or "pickle")
                        self._add_finding(
                            filepath, node.lineno, "ERROR", _PICKLE_MESSAGE
                        )
            elif isinstance(node, ast.ImportFrom) and node.module == "pickle":
                self._add_finding(
                    filepath, node.lineno, "ERROR", _PICKLE_MESSAGE
                )

        for node in ast.walk(tree):
            if _is_cursor_execute(node) and node.args:
                if _unsafe_sql_argument(node.args[0]):
                    self._add_finding(
                        filepath, node.lineno, "ERROR", _SQL_INJECTION_MESSAGE
                    )
            if _is_sudo_call(node):
                self._add_finding(
                    filepath, node.lineno, "WARNING", _SUDO_MESSAGE
                )
            if _is_pickle_use(node, pickle_names):
                self._add_finding(
                    filepath, node.lineno, "ERROR", _PICKLE_MESSAGE
                )
            if _is_eval_or_exec(node):
                self._add_finding(
                    filepath, node.lineno, "ERROR", _EVAL_MESSAGE
                )
            if _is_builtin_open(node):
                self._add_finding(
                    filepath, node.lineno, "WARNING", _OPEN_MESSAGE
                )
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if _has_mutable_default(node):
                    self._add_finding(
                        filepath, node.lineno, "WARNING", _MUTABLE_DEFAULT_MESSAGE
                    )
            if _order_missing_tiebreaker(node):
                self._add_finding(
                    filepath, node.lineno, "WARNING", _ORDER_MESSAGE
                )

    def _check_python_sql_and_sudo_fallback(self, filepath, source):
        """Regex fallback when the file cannot be parsed as Python."""
        for match in re.finditer(
            r"(?:\b(?:\w*_cr|cr)\.execute)\s*\(",
            source,
        ):
            start = match.end()
            snippet = source[start:start + 400]
            first_arg = snippet.split(",", 1)[0]
            if re.search(r'f["\']|\.format\s*\(|["\']\s*[%+]|%\s*\(', first_arg):
                line_num = source.count("\n", 0, match.start()) + 1
                line = source.splitlines()[line_num - 1].strip()
                if line.startswith("#"):
                    continue
                self._add_finding(
                    filepath, line_num, "ERROR", _SQL_INJECTION_MESSAGE
                )

        for i, line in enumerate(source.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if ".sudo()" in stripped:
                self._add_finding(filepath, i, "WARNING", _SUDO_MESSAGE)
            if re.search(r"\bpickle\b", stripped):
                self._add_finding(filepath, i, "ERROR", _PICKLE_MESSAGE)
            if re.search(r"(?<![\w.])(?:eval|exec)\s*\(", stripped):
                self._add_finding(filepath, i, "ERROR", _EVAL_MESSAGE)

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

            # 2. <list> in 14.0-17.0 modules
            if self.odoo_version and self.odoo_version in (
                "14.0",
                "15.0",
                "16.0",
                "17.0",
            ):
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

            # 5. t-raw: gone on 20.0, deprecated from 15.0, unescaped on 14.0
            if re.search(r"\bt-raw\b", line) and not line.strip().startswith("<!--"):
                if self.odoo_version and self.odoo_version >= "20.0":
                    self._add_finding(filepath, i, "ERROR", _TRAW_MESSAGE_20)
                elif self.odoo_version == "14.0":
                    self._add_finding(filepath, i, "WARNING", _TRAW_MESSAGE_14)
                else:
                    self._add_finding(filepath, i, "WARNING", _TRAW_MESSAGE_LEGACY)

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
