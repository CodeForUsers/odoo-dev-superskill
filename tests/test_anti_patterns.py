"""Anti-pattern checker: SQL injection, sudo(), comments, and migrations."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_anti_patterns.py"
SCAFFOLD = ROOT / "scripts" / "scaffold_module.py"


def _cli_command():
    script = Path(sys.executable).resolve().parent / "odoo-superskill"
    if script.is_file():
        return [str(script)]
    return [sys.executable, "-m", "odoo_superskill"]


class TestAntiPatterns(unittest.TestCase):
    def _write_module(self, tmp, files):
        module = Path(tmp) / "demo_anti"
        module.mkdir()
        (module / "__init__.py").write_text("")
        (module / "__manifest__.py").write_text(
            "{'name': 'Demo Anti', 'version': '18.0.1.0.0', 'depends': ['base']}\n"
        )
        for rel_path, content in files.items():
            path = module / rel_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        return module

    def _run_checker(self, module, *extra):
        return subprocess.run(
            [sys.executable, str(CHECKER), str(module), "--version", "18.0", *extra],
            capture_output=True,
            text=True,
        )

    def _json_report(self, module):
        result = self._run_checker(module, "--json")
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        return result, payload

    def _findings(self, payload, severity=None, needle=None):
        findings = payload["findings"]
        if severity:
            findings = [item for item in findings if item["severity"] == severity]
        if needle:
            findings = [
                item for item in findings if needle.lower() in item["message"].lower()
            ]
        return findings

    def test_sql_format_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                {
                    "models.py": (
                        "def load(self):\n"
                        "    self.env.cr.execute("
                        '"SELECT id FROM res_partner WHERE name = \'{}\'".format(name)'
                        ")\n"
                    )
                },
            )
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="SQL")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_single_sudo_is_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                {
                    "models.py": (
                        "def load(self):\n"
                        "    return self.env['res.partner'].sudo().search([])\n"
                    )
                },
            )
            result, payload = self._json_report(module)
            warnings = self._findings(payload, severity="WARNING", needle="sudo")
            self.assertTrue(warnings, payload)
            self.assertEqual(result.returncode, 0)

    def test_multiline_execute_with_plus_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                {
                    "models.py": (
                        "def load(self, name):\n"
                        "    self.env.cr.execute(\n"
                        '        "SELECT id FROM res_partner WHERE name = \'" + name + "\'"\n'
                        "    )\n"
                    )
                },
            )
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="SQL")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_comments_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                {
                    "models.py": (
                        "def load(self):\n"
                        "    # self.env.cr.execute(f\"SELECT {name}\")\n"
                        "    # partner.sudo()\n"
                        "    return True\n"
                    )
                },
            )
            result, payload = self._json_report(module)
            self.assertFalse(self._findings(payload, severity="ERROR"), payload)
            self.assertFalse(self._findings(payload, needle="sudo"), payload)
            self.assertEqual(result.returncode, 0)

    def test_cr_commit_in_migrations_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                {
                    "migrations/18.0.1.0.0/pre-migrate.py": (
                        "def migrate(cr, version):\n"
                        "    cr.execute('UPDATE res_partner SET active = TRUE')\n"
                        "    cr.commit()\n"
                    )
                },
            )
            result, payload = self._json_report(module)
            commit_findings = [
                item
                for item in payload["findings"]
                if "cr.commit" in item["message"]
            ]
            self.assertFalse(commit_findings, payload)
            self.assertEqual(result.returncode, 0)

    def test_json_stdout_is_only_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                {"models.py": "def load(self):\n    return True\n"},
            )
            result = self._run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertIn("findings", payload)
            self.assertIn("summary", payload)
            self.assertEqual(result.stderr, "")

    def test_underscore_cr_execute_percent_format_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                {
                    "models.py": (
                        "def load(self):\n"
                        '    self._cr.execute("SELECT %s" % self.id)\n'
                    )
                },
            )
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="SQL")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_underscore_cr_execute_in_syntax_error_fallback_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                {
                    "models.py": (
                        "def load(self):\n"
                        '    self._cr.execute("SELECT %s" % self.id)\n'
                        "    this is not valid python\n"
                    )
                },
            )
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="SQL")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_parameterized_execute_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                {
                    "models.py": (
                        "def load(self, name):\n"
                        "    self.env.cr.execute(\n"
                        '        "SELECT id FROM res_partner WHERE name = %s",\n'
                        "        [name],\n"
                        "    )\n"
                    )
                },
            )
            result, payload = self._json_report(module)
            self.assertFalse(self._findings(payload, severity="ERROR"), payload)
            self.assertEqual(result.returncode, 0)

    def test_scaffold_has_no_sudo_and_check_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [
                    sys.executable,
                    str(SCAFFOLD),
                    "--name",
                    "demo_skill",
                    "--title",
                    "Demo Skill",
                    "--version",
                    "18.0",
                    "--models",
                    "demo.skill.record",
                    "--output",
                    tmp,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            module = Path(tmp) / "demo_skill"
            sudo_hits = []
            for path in module.rglob("*.py"):
                text = path.read_text()
                if ".sudo()" in text or "sudo()" in text:
                    sudo_hits.append(str(path.relative_to(module)))
            self.assertEqual(sudo_hits, [])

            checker = self._run_checker(module, "--json")
            self.assertEqual(checker.returncode, 0, checker.stdout + checker.stderr)
            payload = json.loads(checker.stdout)
            self.assertFalse(self._findings(payload, needle="sudo"), payload)

            env = os.environ.copy()
            env.pop("ODOO_SUPERSKILL_HOME", None)
            check = subprocess.run(
                [*_cli_command(), "check", str(module), "--version", "18.0"],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_hidden_parent_directory_still_detects_unsafe_sql(self):
        with tempfile.TemporaryDirectory() as tmp:
            hidden_parent = Path(tmp) / ".hidden_mod_probe"
            hidden_parent.mkdir()
            module = self._write_module(
                hidden_parent,
                {
                    "models.py": (
                        "def load(self):\n"
                        "    self.env.cr.execute('SELECT %s' % 1)\n"
                    )
                },
            )
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="SQL")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)
