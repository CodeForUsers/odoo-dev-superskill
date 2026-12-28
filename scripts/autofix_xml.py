#!/usr/bin/env python3
"""Auto-refactor XML files for modern Odoo versions (17.0 - 20.0).

This script automatically refactors legacy XML syntax to the modern syntax
required by Odoo 17.0+, 18.0+, 19.0, and 20.0.

Features:
- Converts `<tree>` to `<list>` (required in 18.0+).
- Converts `attrs="{'invisible': [('field', '=', 'val')]}"` to `invisible="field == 'val'"` (Odoo 17.0+).
- Converts `states="draft,done"` to `invisible="state not in ('draft', 'done')"` (Odoo 17.0+).

WARNING: This script modifies files IN PLACE.
Ensure your code is committed to Git before running this script so you can easily revert if needed.

Usage:
    python autofix_xml.py --version 18.0 [path_to_module]

Exit codes:
    0 — Refactoring completed successfully.
    1 — An error occurred.
"""

import argparse
import ast
import html
import os
import re
import sys

_LEAF_OP_MAP = {"=": "=="}
_PREC_OR = 1
_PREC_AND = 2
_PREC_ATOM = 3


def _format_domain_value(val):
    if isinstance(val, str):
        return f"'{val}'"
    if isinstance(val, bool):
        return str(val)
    return str(val)


def _is_domain_leaf(item):
    return (
        isinstance(item, (list, tuple))
        and len(item) == 3
        and isinstance(item[0], str)
        and isinstance(item[1], str)
    )


def _leaf_to_python(item):
    field, op, val = item
    py_op = _LEAF_OP_MAP.get(op, op)
    return f"{field} {py_op} {_format_domain_value(val)}"


def _wrap_if_needed(expr, prec, min_prec):
    if prec < min_prec:
        return f"({expr})"
    return expr


def _parse_domain_tokens(tokens):
    """Parse one prefix-domain expression. Returns (expr, precedence)."""
    if not tokens:
        raise ValueError("incomplete domain")
    item = tokens.pop(0)
    if item == "!":
        expr, prec = _parse_domain_tokens(tokens)
        return f"not {_wrap_if_needed(expr, prec, _PREC_ATOM)}", _PREC_ATOM
    if item in ("&", "|"):
        left, left_prec = _parse_domain_tokens(tokens)
        right, right_prec = _parse_domain_tokens(tokens)
        join_op = "and" if item == "&" else "or"
        join_prec = _PREC_AND if item == "&" else _PREC_OR
        left = _wrap_if_needed(left, left_prec, join_prec)
        right = _wrap_if_needed(right, right_prec, join_prec)
        return f"{left} {join_op} {right}", join_prec
    if _is_domain_leaf(item):
        return _leaf_to_python(item), _PREC_ATOM
    raise ValueError(f"invalid domain item: {item!r}")


def _domain_list_to_python(domain):
    tokens = list(domain)
    if not tokens:
        return "True"
    parts = []
    while tokens:
        expr, prec = _parse_domain_tokens(tokens)
        parts.append((expr, prec))
    if len(parts) == 1:
        return parts[0][0]
    return " and ".join(
        _wrap_if_needed(expr, prec, _PREC_AND) for expr, prec in parts
    )


def _unescape_xml_entities(value):
    if isinstance(value, str):
        return html.unescape(value)
    return value


def convert_domain_to_python(domain_str):
    """Convert an Odoo domain list to a Python evaluation string.

    Adjacent leaves are implicit AND. Prefix ``|`` / ``&`` become infix
    ``or`` / ``and``. Example: "[('state', '=', 'draft')]" -> "state == 'draft'"
    XML entities such as ``&amp;`` and ``&quot;`` are unescaped before parsing.
    Returns None when the domain cannot be converted.
    """
    try:
        if isinstance(domain_str, str):
            domain_str = html.unescape(domain_str)
        domain = domain_str if isinstance(domain_str, list) else ast.literal_eval(domain_str)
        if not isinstance(domain, list):
            return None
        domain = [
            _unescape_xml_entities(item) if isinstance(item, str) else item
            for item in domain
        ]
        return _domain_list_to_python(domain)
    except Exception:
        return None

def fix_attrs(content):
    """Convert attrs="..." to invisible="..." readonly="..."."""
    # Regex to find attrs="{...}"
    pattern = r'attrs="(\{.*?\})"'
    
    def replacer(match):
        dict_str = html.unescape(match.group(1))
        try:
            attrs_dict = ast.literal_eval(dict_str)
            new_attrs = []
            for key, domain in attrs_dict.items():
                if key in ('invisible', 'readonly', 'required', 'column_invisible'):
                    py_expr = convert_domain_to_python(domain)
                    if not py_expr or str(py_expr).lstrip().startswith("["):
                        return match.group(0)
                    new_attrs.append(f'{key}="{py_expr}"')
            
            if new_attrs:
                return " ".join(new_attrs)
            return match.group(0) # Fallback
        except Exception:
            return match.group(0) # Fallback
            
    return re.sub(pattern, replacer, content)

def fix_states(content):
    """Convert states="draft,done" to invisible="..."."""
    pattern = r'states="([^"]+)"'
    
    def replacer(match):
        states_str = match.group(1)
        states = [s.strip() for s in states_str.split(',')]
        if len(states) == 1:
            return f"invisible=\"state != '{states[0]}'\""
        else:
            states_tuple = ", ".join(f"'{s}'" for s in states)
            return f"invisible=\"state not in ({states_tuple})\""
            
    return re.sub(pattern, replacer, content)

def fix_tree_to_list(content):
    """Convert <tree> to <list> (Odoo 18.0+)."""
    content = re.sub(r"<tree(\s|>)", r"<list\1", content)
    content = content.replace("</tree>", "</list>")
    content = content.replace("//tree", "//list")
    content = re.sub(r'(view_mode">\s*)tree', r"\1list", content)
    content = content.replace("tree,form", "list,form")
    content = content.replace("form,tree", "form,list")
    return content

def process_file(filepath, target_version):
    """Process a single XML file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        
    original = content
    
    # Apply Odoo 17.0+ fixes
    if float(target_version) >= 17.0:
        content = fix_attrs(content)
        content = fix_states(content)
        
    # Apply Odoo 18.0+ fixes
    if float(target_version) >= 18.0:
        content = fix_tree_to_list(content)
        
    if content != original:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    return False

def main():
    parser = argparse.ArgumentParser(description="Auto-refactor Odoo XML files.")
    parser.add_argument("--version", required=True, choices=["17.0", "18.0", "19.0", "20.0"],
                        help="Target Odoo version")
    parser.add_argument("path", nargs="?", default=os.getcwd(), 
                        help="Path to the Odoo module (default: current dir)")

    args = parser.parse_args()
    
    module_path = os.path.abspath(args.path)
    
    if not os.path.isdir(module_path):
        print(f"Error: {module_path} is not a directory.")
        sys.exit(1)

    print(f"🪄  Running auto-fixer for Odoo {args.version} on {module_path}...")
    
    changed_files = 0
    
    for root, _dirs, files in os.walk(module_path):
        for filename in files:
            if filename.endswith(".xml"):
                filepath = os.path.join(root, filename)
                if process_file(filepath, args.version):
                    changed_files += 1
                    print(f"   [FIXED] {os.path.relpath(filepath, module_path)}")
                    
    print(f"\n✅ Auto-fix completed. Modified {changed_files} files.")
    if changed_files > 0:
        print("   Please review the changes (git diff) and test thoroughly.")
        print("   Note: Complex domains in attrs may need manual correction.")

if __name__ == "__main__":
    main()
