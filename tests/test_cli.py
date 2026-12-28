"""Public CLI behavior for odoo-superskill."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SUBCOMMANDS = (
    "detect",
    "scaffold",
    "manifest",
    "acls",
    "anti-patterns",
    "coverage",
    "check",
    "audit",
    "test",
    "generate-tests",
    "xml",
    "fix",
    "i18n",
    "i18n-check",
    "migrate-create",
    "migrate-patterns",
    "port",
    "migrate",
    "consistency",
    "skill",
)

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

OCA_PORT_INSTALL_LINE = "pip install git+https://github.com/OCA/oca-port.git"


def _cli_command():
    """Prefer the installed console script; otherwise the module entry."""
    script = Path(sys.executable).resolve().parent / "odoo-superskill"
    if script.is_file():
        return [str(script)]
    return [sys.executable, "-m", "odoo_superskill"]


class TestOdooSuperskillCli(unittest.TestCase):
    def run_cli(self, *args, env=None, cwd=None):
        command_env = os.environ.copy()
        command_env.pop("ODOO_SUPERSKILL_HOME", None)
        if env:
            command_env.update(env)
        return subprocess.run(
            [*_cli_command(), *args],
            capture_output=True,
            text=True,
            env=command_env,
            cwd=cwd,
        )

    def test_help_lists_every_subcommand(self):
        result = self.run_cli("--help")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("usage:", output.lower())
        for name in SUBCOMMANDS:
            self.assertIn(name, output)
        self.assertRegex(output, r"(?m)^\s+test\s+")

    def test_scaffold_help_lists_flags(self):
        result = self.run_cli("scaffold", "--help")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        for flag in ("--name", "--title", "--version", "--models", "--output", "--dry-run"):
            self.assertIn(flag, output)

    def test_unknown_command_exits_2(self):
        result = self.run_cli("not-a-command")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_scaffold_and_check_on_temporary_18_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            scaffold = self.run_cli(
                "scaffold",
                "--name", "demo_cli",
                "--title", "Demo CLI",
                "--version", "18.0",
                "--models", "demo.cli.record",
                "--output", tmp,
            )
            self.assertEqual(scaffold.returncode, 0, scaffold.stdout + scaffold.stderr)
            module = Path(tmp) / "demo_cli"
            self.assertTrue((module / "__manifest__.py").is_file())
            self.assertIn("odoo-superskill check", scaffold.stdout)
            self.assertIn(str(module), scaffold.stdout)

            check = self.run_cli("check", str(module), "--version", "18.0")
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_check_json_aggregates_four_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            scaffold = self.run_cli(
                "scaffold",
                "--name", "demo_cli",
                "--title", "Demo CLI",
                "--version", "18.0",
                "--models", "demo.cli.record",
                "--output", tmp,
            )
            self.assertEqual(scaffold.returncode, 0, scaffold.stdout + scaffold.stderr)
            module = Path(tmp) / "demo_cli"

            result = self.run_cli("check", str(module), "--version", "18.0", "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            for key in ("manifest", "acls", "anti_patterns", "coverage"):
                self.assertIsInstance(payload[key], dict)
                self.assertIn("summary", payload[key])
                self.assertTrue(payload[key]["summary"]["success"])
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["failed"], [])
            self.assertEqual(
                set(payload),
                {"manifest", "acls", "anti_patterns", "coverage", "summary"},
            )
            self.assertNotIn("rules", payload)
            self.assertNotIn("controllers", payload)

    def test_audit_json_aggregates_four_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            scaffold = self.run_cli(
                "scaffold",
                "--name", "demo_cli",
                "--title", "Demo CLI",
                "--version", "18.0",
                "--models", "demo.cli.record",
                "--output", tmp,
            )
            self.assertEqual(scaffold.returncode, 0, scaffold.stdout + scaffold.stderr)
            module = Path(tmp) / "demo_cli"

            result = self.run_cli("audit", str(module), "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            for key in ("acls", "rules", "controllers", "anti_patterns"):
                self.assertIsInstance(payload[key], dict)
                self.assertIn("summary", payload[key])
                self.assertTrue(payload[key]["summary"]["success"])
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["failed"], [])
            self.assertEqual(
                set(payload),
                {"acls", "rules", "controllers", "anti_patterns", "summary"},
            )
            self.assertNotIn("manifest", payload)
            self.assertNotIn("coverage", payload)

            check = self.run_cli("check", str(module), "--version", "18.0", "--json")
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
            check_payload = json.loads(check.stdout)
            self.assertEqual(
                set(check_payload),
                {"manifest", "acls", "anti_patterns", "coverage", "summary"},
            )
            self.assertNotIn("rules", check_payload)
            self.assertNotIn("controllers", check_payload)

    def test_audit_json_failure_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli("audit", tmp, "--json")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            payload = json.loads(result.stdout)
            self.assertFalse(payload["summary"]["success"])
            self.assertTrue(payload["summary"]["failed"])
            self.assertIn("acls", payload["summary"]["failed"])
            for key in ("acls", "rules", "controllers", "anti_patterns"):
                self.assertIsInstance(payload[key], dict)

    def test_audit_rules_failure_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "demo_audit_rules"
            (module / "models").mkdir(parents=True)
            (module / "security").mkdir()
            (module / "__init__.py").write_text("")
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo Audit Rules', 'version': '18.0.1.0.0', "
                "'depends': ['base']}\n"
            )
            (module / "models" / "demo.py").write_text(
                "from odoo import fields, models\n\n"
                "class DemoCompany(models.Model):\n"
                '    _name = "demo.company"\n'
                '    _description = "Demo Company"\n'
                '    company_id = fields.Many2one("res.company")\n'
            )
            (module / "security" / "ir.model.access.csv").write_text(
                "id,name,model_id:id,group_id:id,perm_read,perm_write,"
                "perm_create,perm_unlink\n"
                "access_demo_company,demo.company,model_demo_company,"
                "base.group_user,1,1,1,0\n"
            )
            result = self.run_cli("audit", str(module), "--json")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            payload = json.loads(result.stdout)
            self.assertFalse(payload["summary"]["success"])
            self.assertIn("rules", payload["summary"]["failed"])
            self.assertTrue(payload["acls"]["summary"]["success"])
            self.assertFalse(payload["rules"]["summary"]["success"])

    def test_audit_text_failure_lists_failed_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli("audit", tmp)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("audit failed:", result.stderr)
            self.assertIn("acls", result.stderr)

    def test_check_json_failure_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli("check", tmp, "--version", "18.0", "--json")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            payload = json.loads(result.stdout)
            self.assertFalse(payload["summary"]["success"])
            self.assertTrue(payload["summary"]["failed"])

    def test_skill_install_writes_skill_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "odoo-dev-superskill"
            result = self.run_cli("skill", "install", "--dest", str(dest))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertEqual(
                (dest / "SKILL.md").read_text(encoding="utf-8"),
                (ROOT / "SKILL.md").read_text(encoding="utf-8"),
            )
            for name in SKILL_INSTALL_NAMES:
                self.assertTrue((dest / name).exists(), name)

            stale = dest / "scripts" / "stale_removed.py"
            stale.write_text("stale\n", encoding="utf-8")
            again = self.run_cli("skill", "install", "--dest", str(dest))
            self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
            self.assertFalse(stale.exists())
            self.assertTrue((dest / "scripts" / "scaffold_module.py").is_file())
            self.assertEqual(
                (dest / "SKILL.md").read_text(encoding="utf-8"),
                (ROOT / "SKILL.md").read_text(encoding="utf-8"),
            )
            self.assertTrue((dest / "pyproject.toml").is_file())
            self.assertTrue((dest / "src" / "odoo_superskill" / "cli.py").is_file())
            self.assertTrue((dest / "bin" / "install.js").is_file())
            self.assertFalse((dest / "src" / "odoo_superskill" / "data").exists())
            self.assertTrue((dest / "templates" / "data" / "data.xml.tpl").is_file())

    def test_consistency_succeeds_from_clone(self):
        result = self.run_cli("consistency")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("Success!", output)

    def test_skill_install_default_dest_from_clone(self):
        dest = ROOT / ".agents" / "skills" / "odoo-dev-superskill"
        agents = ROOT / ".agents"
        created_agents = not agents.exists()
        try:
            result = self.run_cli("skill", "install", cwd=str(ROOT))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertEqual(
                (dest / "SKILL.md").read_text(encoding="utf-8"),
                (ROOT / "SKILL.md").read_text(encoding="utf-8"),
            )
        finally:
            if created_agents and agents.exists():
                shutil.rmtree(agents)

    def test_skill_install_rejects_overlapping_dest(self):
        overlap_dests = (
            ROOT,
            ROOT / "scripts",
            ROOT / "references",
            ROOT / "templates",
            ROOT / "src",
            ROOT / "bin",
            ROOT / "scripts" / "nested-dest",
            ROOT.parent,
        )
        for dest in overlap_dests:
            with self.subTest(dest=str(dest)):
                result = self.run_cli("skill", "install", "--dest", str(dest))
                output = result.stdout + result.stderr
                self.assertNotEqual(result.returncode, 0, output)
                self.assertNotIn("Traceback", output)
                self.assertIn("overlaps skill data root", output)

    def test_skill_install_rejects_case_variant_scripts_dest(self):
        scripts = ROOT / "scripts"
        variant = ROOT / "Scripts"
        case_insensitive = False
        if scripts.exists() and variant.exists():
            try:
                case_insensitive = scripts.samefile(variant)
            except OSError:
                case_insensitive = False
        if not case_insensitive:
            self.skipTest("filesystem is case-sensitive")

        overlap_dests = (
            "Scripts",
            "Scripts/nested-dest",
            str(ROOT.parent / ROOT.name.swapcase()),
        )
        for dest in overlap_dests:
            with self.subTest(dest=dest):
                result = self.run_cli(
                    "skill", "install", "--dest", dest, cwd=str(ROOT)
                )
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 1, output)
                self.assertNotIn("Traceback", output)
                self.assertIn("overlaps skill data root", output)
        self.assertFalse((scripts / "SKILL.md").exists())
        self.assertFalse((scripts / "scripts").exists())

    def test_port_without_oca_port_exits_1_with_install_message(self):
        with tempfile.TemporaryDirectory() as empty_path:
            result = self.run_cli(
                "port",
                "--source", "origin/16.0",
                "--target", "origin/18.0",
                "--module", "demo_skill",
                env={"PATH": empty_path},
            )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        self.assertIn("oca-port' is not installed", output)
        self.assertIn(OCA_PORT_INSTALL_LINE, output)

    def test_console_script_help(self):
        script = Path(sys.executable).resolve().parent / "odoo-superskill"
        self.assertTrue(script.is_file(), f"missing console script: {script}")
        result = subprocess.run(
            [str(script), "--help"],
            capture_output=True,
            text=True,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("scaffold", output)
