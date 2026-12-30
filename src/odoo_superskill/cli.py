"""Console entry point for odoo-superskill.

Each subcommand forwards to the matching script under ``data_root()/scripts``
and keeps that script's exit code. ``check`` runs the four validators.
``audit`` runs acls, rules, controllers, and anti-patterns.
``test`` runs the module tests through odoo-bin.
``generate-tests`` writes missing test files for module models.
``i18n-check`` validates PO and POT files in a module.
``skill install`` copies the skill files into an agent skills directory.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from odoo_superskill.paths import data_root

ODOO_VERSIONS = ("14.0", "15.0", "16.0", "17.0", "18.0", "19.0", "20.0")
XML_VERSIONS = ("17.0", "18.0", "19.0", "20.0")
DEFAULT_SKILL_DEST = Path(".agents") / "skills" / "odoo-dev-superskill"
SKILL_INSTALL_NAMES = (
    "SKILL.md",
    "README.md",
    "LICENSE",
    "skill-manifest.json",
    "pyproject.toml",
    "src",
    "bin",
    "references",
    "scripts",
    "templates",
)
SKILL_INSTALL_DIR_NAMES = (
    "src",
    "bin",
    "references",
    "scripts",
    "templates",
)
_CHECK_STEPS = (
    ("manifest", "validate_manifest.py", False),
    ("acls", "check_acls.py", False),
    ("anti_patterns", "check_anti_patterns.py", True),
    ("coverage", "check_test_coverage.py", False),
)
_AUDIT_STEPS = (
    ("acls", "check_acls.py"),
    ("rules", "check_rules.py"),
    ("controllers", "check_controllers.py"),
    ("anti_patterns", "check_anti_patterns.py"),
)
_COPY_IGNORE = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".DS_Store",
    "*.egg-info",
)
_SRC_COPY_IGNORE = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".DS_Store",
    "*.egg-info",
    "data",
)


def _run_script(
    script_name: str,
    args: list[str],
    *,
    capture: bool = False,
) -> subprocess.CompletedProcess[str]:
    script = data_root() / "scripts" / script_name
    if not script.is_file():
        raise FileNotFoundError(f"Missing script: {script}")
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=capture,
        text=True,
    )


def _path_args(path: str | None) -> list[str]:
    if path:
        return [path]
    return []


def _cmd_detect(args: argparse.Namespace) -> int:
    forwarded = _path_args(args.path)
    if args.json:
        forwarded.append("--json")
    return _run_script("detect_odoo_version.py", forwarded).returncode


def _cmd_scaffold(args: argparse.Namespace) -> int:
    forwarded = ["--name", args.name, "--version", args.version, "--models", *args.models]
    if args.title:
        forwarded.extend(["--title", args.title])
    if args.output:
        forwarded.extend(["--output", args.output])
    if args.dry_run:
        forwarded.append("--dry-run")
    return _run_script("scaffold_module.py", forwarded).returncode


def _cmd_manifest(args: argparse.Namespace) -> int:
    forwarded = _path_args(args.path)
    if args.json:
        forwarded.append("--json")
    return _run_script("validate_manifest.py", forwarded).returncode


def _cmd_acls(args: argparse.Namespace) -> int:
    forwarded = _path_args(args.path)
    if args.json:
        forwarded.append("--json")
    return _run_script("check_acls.py", forwarded).returncode


def _cmd_anti_patterns(args: argparse.Namespace) -> int:
    forwarded = _path_args(args.path)
    if args.version:
        forwarded.extend(["--version", args.version])
    if args.json:
        forwarded.append("--json")
    return _run_script("check_anti_patterns.py", forwarded).returncode


def _cmd_coverage(args: argparse.Namespace) -> int:
    forwarded = _path_args(args.path)
    if args.json:
        forwarded.append("--json")
    return _run_script("check_test_coverage.py", forwarded).returncode


def _check_forwarded(path: str | None, version: str | None, takes_version: bool, as_json: bool) -> list[str]:
    forwarded = _path_args(path)
    if takes_version and version:
        forwarded.extend(["--version", version])
    if as_json:
        forwarded.append("--json")
    return forwarded


def _load_report(completed: subprocess.CompletedProcess[str]) -> tuple[dict, bool]:
    try:
        report = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return (
            {
                "summary": {"success": False},
                "stdout": completed.stdout,
                "stderr": completed.stderr,
            },
            False,
        )
    if not isinstance(report, dict):
        return ({"summary": {"success": False}, "value": report}, False)
    return report, True


def _cmd_check(args: argparse.Namespace) -> int:
    failed: list[str] = []
    reports: dict[str, dict] = {}
    for key, script, takes_version in _CHECK_STEPS:
        forwarded = _check_forwarded(args.path, args.version, takes_version, args.json)
        completed = _run_script(script, forwarded, capture=args.json)
        if args.json:
            report, parsed = _load_report(completed)
            reports[key] = report
            if completed.returncode != 0 or not parsed:
                failed.append(key)
        elif completed.returncode != 0:
            failed.append(key)
    if args.json:
        print(json.dumps({
            "manifest": reports["manifest"],
            "acls": reports["acls"],
            "anti_patterns": reports["anti_patterns"],
            "coverage": reports["coverage"],
            "summary": {"success": not failed, "failed": failed},
        }, indent=2))
    elif failed:
        print("check failed: " + ", ".join(failed), file=sys.stderr)
    return 1 if failed else 0


def _cmd_audit(args: argparse.Namespace) -> int:
    failed: list[str] = []
    reports: dict[str, dict] = {}
    for key, script in _AUDIT_STEPS:
        forwarded = _path_args(args.path)
        if args.json:
            forwarded.append("--json")
        completed = _run_script(script, forwarded, capture=args.json)
        if args.json:
            report, parsed = _load_report(completed)
            reports[key] = report
            if completed.returncode != 0 or not parsed:
                failed.append(key)
        elif completed.returncode != 0:
            failed.append(key)
    if args.json:
        print(json.dumps({
            "acls": reports["acls"],
            "rules": reports["rules"],
            "controllers": reports["controllers"],
            "anti_patterns": reports["anti_patterns"],
            "summary": {"success": not failed, "failed": failed},
        }, indent=2))
    elif failed:
        print("audit failed: " + ", ".join(failed), file=sys.stderr)
    return 1 if failed else 0


def _cmd_test(args: argparse.Namespace) -> int:
    forwarded = _path_args(args.path)
    forwarded.extend(["--database", args.database])
    if args.odoo_bin:
        forwarded.extend(["--odoo-bin", args.odoo_bin])
    return _run_script("run_odoo_tests.py", forwarded).returncode


def _cmd_generate_tests(args: argparse.Namespace) -> int:
    forwarded = _path_args(args.path)
    if args.dry_run:
        forwarded.append("--dry-run")
    return _run_script("generate_tests.py", forwarded).returncode


def _cmd_xml(args: argparse.Namespace) -> int:
    forwarded = _path_args(args.path)
    forwarded.extend(["--version", args.version])
    return _run_script("autofix_xml.py", forwarded).returncode


def _cmd_fix(args: argparse.Namespace) -> int:
    return _run_script("autofix_linter.py", _path_args(args.path)).returncode


def _cmd_i18n(args: argparse.Namespace) -> int:
    return _run_script("extract_translations.py", _path_args(args.path)).returncode


def _cmd_i18n_check(args: argparse.Namespace) -> int:
    return _run_script("validate_po.py", _path_args(args.path)).returncode


def _cmd_migrate_create(args: argparse.Namespace) -> int:
    forwarded = _path_args(args.path)
    forwarded.extend(["--version", args.version])
    return _run_script("create_migration.py", forwarded).returncode


def _cmd_migrate_patterns(args: argparse.Namespace) -> int:
    forwarded = [
        "--source", args.source,
        "--target", args.target,
        "--module", args.module,
        "--repo", args.repo,
    ]
    if args.no_commit:
        forwarded.append("--no-commit")
    return _run_script("migrate_code_patterns.py", forwarded).returncode


def _cmd_port(args: argparse.Namespace) -> int:
    forwarded = [
        "--source", args.source,
        "--target", args.target,
        "--module", args.module,
    ]
    if args.destination:
        forwarded.extend(["--destination", args.destination])
    if args.format_patch:
        forwarded.append("--format-patch")
    if args.no_dry_run:
        forwarded.append("--no-dry-run")
    if args.verbose:
        forwarded.append("--verbose")
    return _run_script("port_addon.py", forwarded).returncode


def _cmd_migrate(args: argparse.Namespace) -> int:
    forwarded = [
        "--source", args.source,
        "--target", args.target,
        "--module", args.module,
        "--repo", args.repo,
    ]
    return _run_script("auto_migrate_full.py", forwarded).returncode


def _cmd_consistency(_args: argparse.Namespace) -> int:
    return _run_script("validate_repo_consistency.py", []).returncode


def _copy_named(source_root: Path, dest_root: Path, name: str) -> None:
    source = source_root / name
    destination = dest_root / name
    if not source.exists():
        raise FileNotFoundError(f"Missing skill data: {source}")
    if source.is_dir():
        if destination.exists():
            shutil.rmtree(destination)
        ignore = _SRC_COPY_IGNORE if name == "src" else _COPY_IGNORE
        shutil.copytree(source, destination, ignore=ignore)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def _resolved(path: Path) -> Path:
    return path.expanduser().resolve()


def _same_inode(left: Path, right: Path) -> bool:
    try:
        return left.exists() and right.exists() and os.path.samefile(left, right)
    except OSError:
        return False


def _is_same_or_within(path: Path, directory: Path) -> bool:
    """True when path is directory or a descendant, compared by inode identity."""
    if not directory.exists():
        return False
    current = path
    while True:
        if _same_inode(current, directory):
            return True
        parent = current.parent
        if parent == current:
            return False
        current = parent


def _dest_overlaps_skill_data(dest: Path, source_root: Path) -> bool:
    dest_resolved = _resolved(dest)
    source_resolved = _resolved(source_root)
    if _same_inode(dest_resolved, source_resolved) or dest_resolved == source_resolved:
        return True
    if _is_same_or_within(source_resolved, dest_resolved):
        return True
    for name in SKILL_INSTALL_DIR_NAMES:
        copied = _resolved(source_resolved / name)
        if _is_same_or_within(dest_resolved, copied):
            return True
        if _is_same_or_within(copied, dest_resolved):
            return True
    return False


def _cmd_skill_install(args: argparse.Namespace) -> int:
    source_root = data_root()
    dest_root = Path(args.dest).expanduser()
    if _dest_overlaps_skill_data(dest_root, source_root):
        print(
            f"Error: destination {dest_root} overlaps skill data root {source_root}",
            file=sys.stderr,
        )
        return 1
    dest_root.mkdir(parents=True, exist_ok=True)
    for name in SKILL_INSTALL_NAMES:
        _copy_named(source_root, dest_root, name)
    print(f"Installed skill data into {dest_root}")
    return 0


def _add_optional_path(parser: argparse.ArgumentParser, help_text: str) -> None:
    parser.add_argument("path", nargs="?", help=help_text)


def _add_json(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="Print results as JSON")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="odoo-superskill",
        description="Local CLI for creating, checking, and migrating Odoo modules (14.0-20.0).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    detect = subparsers.add_parser("detect", help="Detect the Odoo version of a module or project")
    _add_optional_path(detect, "Path to the module or project (default: current directory)")
    _add_json(detect)
    detect.set_defaults(handler=_cmd_detect)

    scaffold = subparsers.add_parser("scaffold", help="Scaffold a new Odoo module")
    scaffold.add_argument("--name", required=True, help="Technical module name (e.g. sale_custom)")
    scaffold.add_argument("--title", help="Human-readable title")
    scaffold.add_argument("--version", required=True, choices=ODOO_VERSIONS, help="Target Odoo version")
    scaffold.add_argument("--models", nargs="+", required=True, help="Model names, e.g. sale.custom.line")
    scaffold.add_argument("--output", help="Output directory (default: current directory)")
    scaffold.add_argument("--dry-run", action="store_true", help="Show what would be created")
    scaffold.set_defaults(handler=_cmd_scaffold)

    manifest = subparsers.add_parser("manifest", help="Validate __manifest__.py")
    _add_optional_path(manifest, "Path to the Odoo module (default: current directory)")
    _add_json(manifest)
    manifest.set_defaults(handler=_cmd_manifest)

    acls = subparsers.add_parser(
        "acls",
        help="Check ir.model.access.csv (14.0-19.0) or ir.access.csv (20.0) coverage",
    )
    _add_optional_path(acls, "Path to the Odoo module (default: current directory)")
    _add_json(acls)
    acls.set_defaults(handler=_cmd_acls)

    anti = subparsers.add_parser("anti-patterns", help="Check common Odoo anti-patterns")
    _add_optional_path(anti, "Path to the Odoo module (default: current directory)")
    anti.add_argument("--version", choices=ODOO_VERSIONS, help="Target Odoo version")
    _add_json(anti)
    anti.set_defaults(handler=_cmd_anti_patterns)

    coverage = subparsers.add_parser("coverage", help="Check test coverage")
    _add_optional_path(coverage, "Path to the Odoo module (default: current directory)")
    _add_json(coverage)
    coverage.set_defaults(handler=_cmd_coverage)

    check = subparsers.add_parser(
        "check",
        help="Run manifest, ACL, anti-pattern, and coverage checks",
    )
    _add_optional_path(check, "Path to the Odoo module (default: current directory)")
    check.add_argument("--version", choices=ODOO_VERSIONS, help="Target Odoo version for the anti-pattern check")
    _add_json(check)
    check.set_defaults(handler=_cmd_check)

    audit = subparsers.add_parser(
        "audit",
        help="Run ACL, ir.rule, controller, and anti-pattern checks",
    )
    _add_optional_path(audit, "Path to the Odoo module (default: current directory)")
    _add_json(audit)
    audit.set_defaults(handler=_cmd_audit)

    test = subparsers.add_parser("test", help="Run module tests with odoo-bin")
    _add_optional_path(test, "Path to the Odoo module (default: current directory)")
    test.add_argument("--database", required=True, help="Database name passed to odoo-bin")
    test.add_argument("--odoo-bin", help="odoo-bin path or command name (default: odoo-bin)")
    test.set_defaults(handler=_cmd_test)

    generate_tests = subparsers.add_parser(
        "generate-tests",
        help="Generate missing TransactionCase tests for module models",
    )
    _add_optional_path(generate_tests, "Path to the Odoo module (default: current directory)")
    generate_tests.add_argument(
        "--dry-run",
        action="store_true",
        help="Print paths that would be created and write nothing",
    )
    generate_tests.set_defaults(handler=_cmd_generate_tests)

    xml = subparsers.add_parser("xml", help="Rewrite version-specific XML")
    _add_optional_path(xml, "Path to the Odoo module (default: current directory)")
    xml.add_argument("--version", required=True, choices=XML_VERSIONS, help="Target Odoo version")
    xml.set_defaults(handler=_cmd_xml)

    fix = subparsers.add_parser("fix", help="Apply safe linter fixes")
    _add_optional_path(fix, "Path to the Odoo module")
    fix.set_defaults(handler=_cmd_fix)

    i18n = subparsers.add_parser("i18n", help="Extract translatable strings into a POT file")
    _add_optional_path(i18n, "Path to the Odoo module (default: current directory)")
    i18n.set_defaults(handler=_cmd_i18n)

    i18n_check = subparsers.add_parser("i18n-check", help="Validate PO and POT files")
    _add_optional_path(i18n_check, "Path to the Odoo module (default: current directory)")
    i18n_check.set_defaults(handler=_cmd_i18n_check)

    migrate_create = subparsers.add_parser("migrate-create", help="Scaffold migration scripts")
    _add_optional_path(migrate_create, "Path to the Odoo module (default: current directory)")
    migrate_create.add_argument("--version", required=True, help="Target module version (e.g. 18.0.1.0.0)")
    migrate_create.set_defaults(handler=_cmd_migrate_create)

    migrate_patterns = subparsers.add_parser(
        "migrate-patterns",
        help="Migrate code patterns with odoo-module-migrator",
    )
    migrate_patterns.add_argument("--source", required=True, help="Source Odoo version (e.g. 16.0)")
    migrate_patterns.add_argument("--target", required=True, help="Target Odoo version (e.g. 18.0)")
    migrate_patterns.add_argument("--module", required=True, help="Module name")
    migrate_patterns.add_argument("--repo", required=True, help="Path to the repository")
    migrate_patterns.add_argument("--no-commit", action="store_true", help="Do not commit changes")
    migrate_patterns.set_defaults(handler=_cmd_migrate_patterns)

    port = subparsers.add_parser("port", help="Port commits between branches with oca-port")
    port.add_argument("--source", required=True, help="Source branch (e.g. origin/16.0)")
    port.add_argument("--target", required=True, help="Target branch (e.g. origin/18.0)")
    port.add_argument("--module", required=True, help="Module name or path")
    port.add_argument("--destination", help="Custom destination branch name")
    port.add_argument("--format-patch", action="store_true", help="Use the format-patch method")
    port.add_argument("--no-dry-run", action="store_true", help="Perform the port instead of a dry run")
    port.add_argument("--verbose", action="store_true", help="Verbose output")
    port.set_defaults(handler=_cmd_port)

    migrate = subparsers.add_parser("migrate", help="Run the full migration pipeline")
    migrate.add_argument("--source", required=True, help="Source branch (e.g. origin/16.0)")
    migrate.add_argument("--target", required=True, help="Target branch (e.g. origin/18.0)")
    migrate.add_argument("--module", required=True, help="Module name")
    migrate.add_argument("--repo", required=True, help="Path to the repository")
    migrate.set_defaults(handler=_cmd_migrate)

    consistency = subparsers.add_parser(
        "consistency",
        help="Validate links and paths in the skill docs",
    )
    consistency.set_defaults(handler=_cmd_consistency)

    skill = subparsers.add_parser("skill", help="Install skill files for an agent")
    skill_sub = skill.add_subparsers(dest="skill_command", required=True)
    install = skill_sub.add_parser("install", help="Copy skill files into a destination directory")
    install.add_argument(
        "--dest",
        default=str(DEFAULT_SKILL_DEST),
        help="Destination directory (default: .agents/skills/odoo-dev-superskill)",
    )
    install.set_defaults(handler=_cmd_skill_install)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 2
    try:
        return int(handler(args))
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except (OSError, shutil.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
