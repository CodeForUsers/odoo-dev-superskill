#!/usr/bin/env python3
"""Run an Odoo module's tests through odoo-bin.

Usage:
    python run_odoo_tests.py [path] --database DB [--odoo-bin odoo-bin]

If no path is provided, the current working directory is used.
The module technical name is the basename of the module directory.

Exit codes:
    0 — odoo-bin completed successfully (or forwarded odoo-bin's 0).
    1 — path is not a module, or odoo-bin could not be resolved.
    2 — incorrect usage (for example a missing --database).
    other — forwarded from odoo-bin.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

MISSING_BIN_MESSAGE = "Error: odoo-bin is not installed"
DEFAULT_ODOO_BIN = "odoo-bin"


def resolve_odoo_bin(value: str) -> str | None:
    """Return an executable odoo-bin path, or None when it cannot be resolved."""
    if os.path.dirname(value):
        candidate = Path(value)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
        return None
    return shutil.which(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run Odoo module tests with odoo-bin.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=os.getcwd(),
        help="Path to the Odoo module (default: current directory)",
    )
    parser.add_argument(
        "--database",
        required=True,
        help="Database name passed to odoo-bin with -d",
    )
    parser.add_argument(
        "--odoo-bin",
        default=DEFAULT_ODOO_BIN,
        help="odoo-bin path or command name (default: odoo-bin)",
    )
    args = parser.parse_args(argv)

    module_dir = Path(args.path).expanduser().resolve()
    if not (module_dir / "__manifest__.py").is_file():
        print(
            f"Error: {module_dir} is not an Odoo module directory",
            file=sys.stderr,
        )
        return 1

    odoo_bin = resolve_odoo_bin(args.odoo_bin)
    if odoo_bin is None:
        print(MISSING_BIN_MESSAGE, file=sys.stderr)
        return 1

    module_name = module_dir.name
    completed = subprocess.run(
        [
            odoo_bin,
            "-d",
            args.database,
            "-i",
            module_name,
            "--test-enable",
            "--stop-after-init",
            "--test-tags",
            f"/{module_name}",
        ],
    )
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
