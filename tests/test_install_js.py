"""npm skill installer copies the same skill data as odoo-superskill skill install."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "bin" / "install.js"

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


class TestNpmSkillInstaller(unittest.TestCase):
    def test_npm_installer_copies_cli_package_and_passes_consistency(self):
        node = shutil.which("node")
        self.assertTrue(node, "node is required to run bin/install.js")
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [node, str(INSTALLER)],
                cwd=tmp,
                capture_output=True,
                text=True,
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)

            dest = Path(tmp) / ".agents" / "skills" / "odoo-dev-superskill"
            for name in SKILL_INSTALL_NAMES:
                self.assertTrue((dest / name).exists(), name)
            self.assertTrue((dest / "src" / "odoo_superskill" / "cli.py").is_file())
            self.assertTrue((dest / "bin" / "install.js").is_file())
            self.assertFalse((dest / "src" / "odoo_superskill" / "data").exists())
            self.assertTrue((dest / "templates" / "data" / "data.xml.tpl").is_file())

            consistency = subprocess.run(
                [sys.executable, str(dest / "scripts" / "validate_repo_consistency.py")],
                cwd=dest,
                capture_output=True,
                text=True,
            )
            combined = consistency.stdout + consistency.stderr
            self.assertEqual(consistency.returncode, 0, combined)
            self.assertIn("Success!", combined)
