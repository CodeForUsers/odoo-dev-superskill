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
        for key in (
            "autofix_linter",
            "auto_migrate_full",
            "create_migration",
            "extract_translations",
            "migrate_code_patterns",
            "port_addon",
        ):
            self.assertIn(key, manifest["automation_scripts"])

    def test_public_docs_do_not_mention_npx_skill_install(self):
        for rel in ("SKILL.md", "references/cheatsheet-agent.md", "skill-manifest.json"):
            text = (ROOT / rel).read_text()
            self.assertNotIn("npx odoo-dev-superskill", text, rel)

    def test_manifest_cli_install_uses_github_not_npx(self):
        manifest = json.loads((ROOT / "skill-manifest.json").read_text())
        install = "\n".join(manifest["cli"]["install"])
        self.assertIn("github.com/CodeForUsers/odoo-dev-superskill", install)
        self.assertNotIn("npx", install)
        self.assertEqual(
            manifest["cli"]["install"],
            [
                "pipx install https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/v1.4.5/odoo_superskill-1.4.5-py3-none-any.whl",
                "pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git",
                "pipx install .",
                "pip install -e .",
            ],
        )
        self.assertEqual(
            manifest["cli"]["commands"]["skill install"]["fallback"],
            "odoo-superskill skill install",
        )

    def test_skill_md_documents_github_cli_install(self):
        skill = (ROOT / "SKILL.md").read_text()
        self.assertIn(
            "https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/v1.4.5/odoo_superskill-1.4.5-py3-none-any.whl",
            skill,
        )
        self.assertIn(
            "pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git",
            skill,
        )
        self.assertIn("odoo-superskill skill install", skill)
        self.assertNotIn("npx", skill)
        self.assertNotIn("npm", skill)