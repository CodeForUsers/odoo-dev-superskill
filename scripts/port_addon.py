#!/usr/bin/env python3
"""Wrapper script for oca-port.

Automates the porting of commits between branches.
Usage:
    python port_addon.py --source origin/16.0 --target origin/18.0 --module my_module [--destination branch] [--format-patch] [--no-dry-run] [--verbose]

By default this script does not perform a real port. If oca-port supports
--dry-run, that flag is passed through. If oca-port does not support
--dry-run, the script exits with code 1 and does not invoke the porting
command.

auto_migrate_full.py is the exception: it calls this script with
--no-dry-run because that pipeline is an explicit full migration.
"""

import argparse
import os
import subprocess
import sys

def main():
    parser = argparse.ArgumentParser(description="Port commits between branches using oca-port")
    parser.add_argument("--source", required=True, help="Source branch (e.g., origin/16.0)")
    parser.add_argument("--target", required=True, help="Target branch (e.g., origin/18.0)")
    parser.add_argument("--module", required=True, help="Module name (or relative path like ./addons/my_module)")
    parser.add_argument("--destination", help="Custom destination branch name")
    parser.add_argument("--format-patch", action="store_true", help="Use format-patch method")
    parser.add_argument("--no-dry-run", action="store_true", help="Actually perform the porting (by default it's a dry run)")
    parser.add_argument("--verbose", action="store_true", help="Verbose output")
    args = parser.parse_args()

    # Ensure oca-port is installed
    try:
        subprocess.run(
            ["oca-port", "--help"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True
        )
    except FileNotFoundError:
        print("❌ Error: 'oca-port' is not installed.")
        print("Install it with: pip install git+https://github.com/OCA/oca-port.git")
        sys.exit(1)

    print(f"🚀 Starting commit porting for '{args.module}' from {args.source} to {args.target}...")

    cmd = [
        "oca-port",
        args.source,
        args.target,
        args.module
    ]
    
    if args.destination:
        cmd.extend(["--destination", args.destination])
    if args.format_patch:
        cmd.append("--format-patch")
    if args.verbose:
        cmd.append("--verbose")

    help_text = subprocess.run(
        ["oca-port", "--help"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    help_blob = (help_text.stdout or "") + (help_text.stderr or "")

    if not args.no_dry_run:
        if any(token.strip(".,:;") == "--dry-run" for token in help_blob.split()):
            cmd.append("--dry-run")
            print("Running oca-port in dry-run mode.")
        else:
            print("oca-port does not support --dry-run.")
            print("Re-run with --no-dry-run only after reviewing the source and target branches.")
            sys.exit(1)
    else:
        print("Executing real porting because --no-dry-run was set.")

    try:
        subprocess.run(cmd, check=True)
        print("\n✅ Porting process completed.")
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Error during porting: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
