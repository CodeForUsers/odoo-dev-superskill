#!/usr/bin/env python3
"""Validate PO and POT files in an Odoo module.

Scans ``i18n/*.po`` and ``i18n/*.pot``. Reports unpaired msgid/msgstr
entries, a missing ``i18n/<module>.pot`` when the module has translation
calls, and empty language translations.

Usage:
    python validate_po.py [path_to_module]

Exit codes:
    0 — No errors (warnings are allowed).
    1 — Path is not a module, or at least one ERROR was found.
"""

from __future__ import annotations

import argparse
import ast
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
try:
    from extract_translations import _is_translation_call
except ImportError:
    def _is_translation_call(func):
        """Return True for `_()` and `self.env._()` / `env._()` calls."""
        if isinstance(func, ast.Name) and func.id == "_":
            return True
        if isinstance(func, ast.Attribute) and func.attr == "_":
            value = func.value
            if isinstance(value, ast.Attribute) and value.attr == "env":
                return True
            if isinstance(value, ast.Name) and value.id == "env":
                return True
        return False


def _unquote_po_string(token):
    """Decode a PO quoted string, including common escapes."""
    if len(token) < 2 or token[0] != '"' or token[-1] != '"':
        return token
    inner = token[1:-1]
    out = []
    i = 0
    while i < len(inner):
        char = inner[i]
        if char == "\\" and i + 1 < len(inner):
            nxt = inner[i + 1]
            mapping = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
            out.append(mapping.get(nxt, nxt))
            i += 2
            continue
        out.append(char)
        i += 1
    return "".join(out)


def _is_quoted_continuation(line):
    stripped = line.strip()
    return stripped.startswith('"') and stripped.endswith('"')


def _read_po_string(lines, index, first_line_value):
    """Read a PO string starting at index, including continued quotes."""
    parts = [_unquote_po_string(first_line_value.strip())]
    index += 1
    while index < len(lines) and _is_quoted_continuation(lines[index]):
        parts.append(_unquote_po_string(lines[index].strip()))
        index += 1
    return "".join(parts), index


def _keyword_and_value(line):
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None, None
    if stripped.startswith("msgstr["):
        close = stripped.find("]")
        if close == -1:
            return None, None
        rest = stripped[close + 1 :].strip()
        return "msgstr", rest
    for keyword in ("msgctxt", "msgid_plural", "msgid", "msgstr"):
        if stripped == keyword or stripped.startswith(keyword + " ") or stripped.startswith(keyword + "\t"):
            return keyword, stripped[len(keyword) :].strip()
    return None, None


def parse_po_entries(content):
    """Return (entries, errors) for a PO/POT file.

    Each entry is a dict with msgid and msgstr. errors lists unpaired msgid
    problems found while scanning.
    """
    lines = content.splitlines()
    entries = []
    errors = []
    index = 0
    pending_msgid = None

    def flush_unpaired():
        nonlocal pending_msgid
        if pending_msgid is not None:
            errors.append("msgid without a following msgstr")
            pending_msgid = None

    while index < len(lines):
        keyword, value = _keyword_and_value(lines[index])
        if keyword is None:
            index += 1
            continue
        if keyword == "msgctxt":
            flush_unpaired()
            _text, index = _read_po_string(lines, index, value)
            continue
        if keyword == "msgid":
            flush_unpaired()
            pending_msgid, index = _read_po_string(lines, index, value)
            continue
        if keyword == "msgid_plural":
            _text, index = _read_po_string(lines, index, value)
            continue
        if keyword == "msgstr":
            msgstr, index = _read_po_string(lines, index, value)
            if pending_msgid is None:
                continue
            entries.append({"msgid": pending_msgid, "msgstr": msgstr})
            pending_msgid = None
            continue
        index += 1

    flush_unpaired()
    return entries, errors


def _module_has_translation_calls(module_path):
    """True when any Python file uses _(), self.env._(), or env._()."""
    for root, dirs, files in os.walk(module_path):
        rel_root = os.path.relpath(root, module_path)
        parts = [] if rel_root == "." else rel_root.split(os.sep)
        dirs[:] = [
            name for name in dirs
            if not name.startswith(".") and name not in ("__pycache__", "i18n")
        ]
        if any(part.startswith(".") or part in ("__pycache__", "i18n") for part in parts):
            continue
        for filename in files:
            if not filename.endswith(".py"):
                continue
            filepath = os.path.join(root, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as handle:
                    tree = ast.parse(handle.read())
            except (SyntaxError, OSError):
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and _is_translation_call(node.func):
                    return True
    return False


def _i18n_catalog_files(module_path):
    i18n_dir = os.path.join(module_path, "i18n")
    if not os.path.isdir(i18n_dir):
        return []
    names = []
    for filename in sorted(os.listdir(i18n_dir)):
        if filename.endswith(".po") or filename.endswith(".pot"):
            names.append(os.path.join(i18n_dir, filename))
    return names


def validate_module(module_path):
    """Return a list of (severity, relative_path, message) findings."""
    findings = []
    module_name = os.path.basename(os.path.abspath(module_path))
    pot_rel = os.path.join("i18n", f"{module_name}.pot")
    pot_path = os.path.join(module_path, pot_rel)

    if _module_has_translation_calls(module_path) and not os.path.isfile(pot_path):
        findings.append(("ERROR", pot_rel.replace(os.sep, "/"), "missing POT file"))

    for filepath in _i18n_catalog_files(module_path):
        rel_path = os.path.relpath(filepath, module_path).replace(os.sep, "/")
        try:
            with open(filepath, "r", encoding="utf-8") as handle:
                content = handle.read()
        except OSError as exc:
            findings.append(("ERROR", rel_path, f"could not read file: {exc}"))
            continue
        entries, parse_errors = parse_po_entries(content)
        for message in parse_errors:
            findings.append(("ERROR", rel_path, message))
        if filepath.endswith(".pot"):
            continue
        for entry in entries:
            if entry["msgid"] == "":
                continue
            if entry["msgstr"] == "":
                findings.append(("WARNING", rel_path, "empty msgstr"))
    return findings


def main():
    parser = argparse.ArgumentParser(
        description="Validate PO and POT files in an Odoo module.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=os.getcwd(),
        help="Path to the Odoo module (default: current directory)",
    )
    args = parser.parse_args()
    path = args.path

    if not os.path.isfile(os.path.join(path, "__manifest__.py")):
        print(
            f"Error: '{path}' does not appear to be an Odoo module "
            f"(__manifest__.py not found).",
            file=sys.stderr,
        )
        sys.exit(1)

    findings = validate_module(path)
    has_error = False
    for severity, rel_path, message in findings:
        print(f"{severity}: {rel_path}: {message}")
        if severity == "ERROR":
            has_error = True
    sys.exit(1 if has_error else 0)


if __name__ == "__main__":
    main()
