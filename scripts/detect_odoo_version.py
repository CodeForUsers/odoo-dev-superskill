#!/usr/bin/env python3
"""Detect the Odoo version from a module's manifest or environment.

This script searches for version clues in the following order:
1. Git branch, when it is named after an Odoo series (`19.0` or `19.0-topic`).
2. __manifest__.py — extracts the MAJOR.MINOR prefix from the 'version' key.
3. requirements.txt — looks for 'odoo>=XX' or similar patterns.
4. odoo-bin --version — attempts to run the Odoo binary.
5. If nothing is found, prints a clear message asking the user to specify.

If the git branch and the manifest disagree, the branch wins. During a
migration the manifest often keeps the previous series until it is bumped.

Usage:
    python detect_odoo_version.py [path_to_module_or_project] [--json]

If no path is provided, the current working directory is used.
With --json, stdout is a single object: {"version": "16.0"} or {"version": null}.

Exit codes:
    0 — Version detected successfully.
    1 — Could not detect version.
"""

import argparse
import ast
import json
import os
import re
import subprocess
import sys

# Supported Odoo versions
SUPPORTED_VERSIONS = {"14.0", "15.0", "16.0", "17.0", "18.0", "19.0", "20.0"}
VERSION_BRANCH_RE = re.compile(r"^(\d+\.\d+)(?:$|-)")


def detect_from_git_branch(path):
    """Detect Odoo version from the git branch name.

    OCA names addon branches after the series (`20.0` or `20.0-topic`).
    A non-version branch such as `main` is ignored so the manifest can be used.

    Args:
        path: Path to the module or project directory.

    Returns:
        str or None: Detected version (e.g. '19.0') or None.
    """
    current = os.path.abspath(path)
    while True:
        git_marker = os.path.join(current, ".git")
        if os.path.exists(git_marker):
            try:
                result = subprocess.run(
                    ["git", "-C", current, "symbolic-ref", "--short", "HEAD"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
            except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
                return None
            branch = (result.stdout or "").strip()
            match = VERSION_BRANCH_RE.match(branch)
            if match:
                detected = match.group(1)
                if detected in SUPPORTED_VERSIONS:
                    return detected
            return None
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent


def detect_from_manifest(module_path):
    """Detect Odoo version from __manifest__.py.

    Args:
        module_path: Path to the module directory.

    Returns:
        str or None: Detected version (e.g. '18.0') or None.
    """
    manifest_path = os.path.join(module_path, "__manifest__.py")
    if not os.path.isfile(manifest_path):
        return None

    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Parse manifest as a Python literal (dict)
        manifest = ast.literal_eval(content)

        if not isinstance(manifest, dict):
            return None

        version = manifest.get("version", "")
        if not version:
            return None

        # Extract MAJOR.MINOR prefix (e.g. '18.0.1.2.0' -> '18.0')
        match = re.match(r"^(\d+\.\d+)", version)
        if match:
            detected = match.group(1)
            if detected in SUPPORTED_VERSIONS:
                return detected
            else:
                print(
                    f"Warning: Version prefix '{detected}' found in manifest "
                    f"is not in the supported list: {sorted(SUPPORTED_VERSIONS)}",
                    file=sys.stderr,
                )
                return detected

    except (SyntaxError, ValueError) as e:
        print(
            f"Warning: Could not parse {manifest_path}: {e}",
            file=sys.stderr,
        )
    except OSError as e:
        print(
            f"Warning: Could not read {manifest_path}: {e}",
            file=sys.stderr,
        )

    return None


def detect_from_requirements(project_path):
    """Detect Odoo version from requirements.txt.

    Looks for patterns like:
        odoo>=18.0
        odoo==17.0
        odoo~=16.0

    Args:
        project_path: Path to the project directory.

    Returns:
        str or None: Detected version (e.g. '17.0') or None.
    """
    req_path = os.path.join(project_path, "requirements.txt")
    if not os.path.isfile(req_path):
        return None

    try:
        with open(req_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("#") or not line:
                    continue

                # Match patterns: odoo>=18.0, odoo==17.0, odoo~=16.0, odoo>=18
                match = re.match(
                    r"odoo\s*[><=~!]+\s*(\d+)(?:\.(\d+))?", line, re.IGNORECASE
                )
                if match:
                    major = match.group(1)
                    minor = match.group(2) or "0"
                    detected = f"{major}.{minor}"
                    if detected in SUPPORTED_VERSIONS:
                        return detected

    except OSError as e:
        print(
            f"Warning: Could not read {req_path}: {e}",
            file=sys.stderr,
        )

    return None


def detect_from_odoo_bin():
    """Detect Odoo version by running odoo-bin --version.

    Returns:
        str or None: Detected version (e.g. '18.0') or None.
    """
    for cmd in ["odoo-bin", "odoo", "openerp-server"]:
        try:
            result = subprocess.run(
                [cmd, "--version"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            output = result.stdout.strip()
            # Output format: "Odoo Server 18.0" or similar
            match = re.search(r"(\d+\.\d+)", output)
            if match:
                detected = match.group(1)
                if detected in SUPPORTED_VERSIONS:
                    return detected

        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            continue

    return None


def detect_odoo_version(path=None):
    """Detect Odoo version using all available strategies.

    Args:
        path: Path to the module or project directory.
              Defaults to the current working directory.

    Returns:
        str or None: Detected version (e.g. '18.0') or None.
    """
    if path is None:
        path = os.getcwd()

    path = os.path.abspath(path)

    if not os.path.isdir(path):
        print(f"Error: '{path}' is not a valid directory.", file=sys.stderr)
        return None

    # Strategy 0: Git branch named after the series wins over a stale manifest.
    version = detect_from_git_branch(path)
    if version:
        return version

    # Strategy 1: Check __manifest__.py in the given path
    version = detect_from_manifest(path)
    if version:
        return version

    # Strategy 1b: Check parent directory (in case path is a subdirectory)
    parent = os.path.dirname(path)
    if parent != path:
        version = detect_from_manifest(parent)
        if version:
            return version

    # Strategy 2: Check requirements.txt
    version = detect_from_requirements(path)
    if version:
        return version

    # Strategy 2b: Check parent directory for requirements.txt
    if parent != path:
        version = detect_from_requirements(parent)
        if version:
            return version

    # Strategy 3: Try odoo-bin --version
    version = detect_from_odoo_bin()
    if version:
        return version

    return None


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description=(
            "Detect the Odoo version from the git branch, a module's manifest, "
            "or the environment."
        ),
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=os.getcwd(),
        help="Path to the module or project (default: current directory)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the detected version as JSON",
    )
    args = parser.parse_args()

    version = detect_odoo_version(args.path)

    if args.json:
        print(json.dumps({"version": version}))
        sys.exit(0 if version else 1)

    if version:
        print(f"Detected Odoo version: {version}")
        # Also print version-specific guidance
        if version in ("14.0", "15.0", "16.0", "17.0"):
            print(f"  -> Use <tree> for list views (Odoo {version})")
        elif version in ("18.0", "19.0", "20.0"):
            print(f"  -> Use <list> for list views (Odoo {version})")
        sys.exit(0)
    else:
        print("Could not detect Odoo version automatically.")
        print(
            "Please specify the target version "
            "(14.0 / 15.0 / 16.0 / 17.0 / 18.0 / 19.0 / 20.0)."
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
