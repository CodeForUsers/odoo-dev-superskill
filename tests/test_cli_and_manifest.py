import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestCliAndManifest(unittest.TestCase):
    def test_python_scripts_support_help(self):
        scripts = [
            "validate_manifest.py",
            "check_acls.py",
            "check_anti_patterns.py",
            "check_test_coverage.py",
            "detect_odoo_version.py",
            "extract_translations.py",
            "autofix_linter.py",
        ]
        for name in scripts:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / name), "--help"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, name + result.stderr)
            self.assertIn("usage:", (result.stdout + result.stderr).lower())

    def test_skill_manifest_matches_real_cli(self):
        manifest = json.loads((ROOT / "skill-manifest.json").read_text())
        self.assertEqual(
            manifest["automation_scripts"]["validate_manifest"]["args"],
            ["path", "--json"],
        )
        self.assertIn("codex-cli", manifest["compatibility"]["agents"])
        skill_install = manifest["cli"]["commands"]["skill install"]["description"]
        self.assertIn("pyproject.toml", skill_install)
        self.assertIn("src/", skill_install)
        self.assertIn("bin/", skill_install)
        self.assertEqual(
            manifest["cli"]["commands"]["skill install"]["fallback"],
            "odoo-superskill skill install",
        )
        for key in (
            "autofix_linter",
            "auto_migrate_full",
            "create_migration",
            "extract_translations",
            "migrate_code_patterns",
            "port_addon",
        ):
            self.assertIn(key, manifest["automation_scripts"])

    def test_docs_omit_npx_skill_installer(self):
        docs = (
            ROOT / "SKILL.md",
            ROOT / "references" / "cheatsheet-agent.md",
            ROOT / "skill-manifest.json",
        )
        for path in docs:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("npx odoo-dev-superskill", text, path.name)

    def test_cli_install_uses_github_not_npx(self):
        manifest = json.loads((ROOT / "skill-manifest.json").read_text())
        install = manifest["cli"]["install"]
        joined = "\n".join(install)
        self.assertTrue(
            any("github.com/CodeForUsers/odoo-dev-superskill" in item for item in install),
            joined,
        )
        self.assertNotIn("npx", joined)
        self.assertTrue(any("v1.3.1" in item and ".whl" in item for item in install), joined)
        self.assertIn(
            "pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git",
            install,
        )
        self.assertIn("pipx install .", install)
        self.assertIn("pip install -e .", install)