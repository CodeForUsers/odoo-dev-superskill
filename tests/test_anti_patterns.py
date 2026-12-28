"""Anti-pattern checker: SQL formatting, multiline execute, and sudo()."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_anti_patterns.py"
SCAFFOLD = ROOT / "scripts" / "scaffold_module.py"


def _run_checker(module_path, version="18.0"):
    result = subprocess.run(
        [
            sys.executable,
            str(CHECKER),
            str(module_path),
            "--version",
            version,
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"checker did not return JSON: {result.stdout}\n{result.stderr}"
        ) from exc
    return result, payload


def _write_module(tmp, files):
    module = Path(tmp) / "demo_anti"
    for rel_path, content in files.items():
        path = module / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return module


def _sql_errors(payload):
    return [
        finding
        for finding in payload["findings"]
        if finding["severity"] == "ERROR"
        and "SQL injection" in finding["message"]
    ]


def _sudo_warnings(payload):
    return [
        finding
        for finding in payload["findings"]
        if finding["severity"] == "WARNING" and "sudo()" in finding["message"]
    ]


class TestAntiPatternSql(unittest.TestCase):
    def test_fstring_execute_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def search(cr, name):\n"
                    "    cr.execute(f\"SELECT id FROM demo WHERE name = '{name}'\")\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertTrue(_sql_errors(payload), payload["findings"])

    def test_percent_format_execute_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def search(cr, name):\n"
                    "    cr.execute(\"SELECT id FROM demo WHERE name = '%s'\" % name)\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertTrue(_sql_errors(payload), payload["findings"])

    def test_concat_execute_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def search(cr, name):\n"
                    "    cr.execute(\"SELECT id FROM demo WHERE name = '\" + name + \"'\")\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertTrue(_sql_errors(payload), payload["findings"])

    def test_format_method_execute_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def search(cr, name):\n"
                    "    cr.execute(\"SELECT id FROM demo WHERE name = '{}'\".format(name))\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertTrue(_sql_errors(payload), payload["findings"])

    def test_multiline_fstring_execute_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def search(cr, name):\n"
                    "    cr.execute(\n"
                    "        f\"SELECT id FROM demo WHERE name = '{name}'\"\n"
                    "    )\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            errors = _sql_errors(payload)
            self.assertTrue(errors, payload["findings"])
            self.assertEqual(errors[0]["line"], 2)

    def test_multiline_format_execute_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def search(cr, name):\n"
                    "    self.env.cr.execute(\n"
                    "        \"SELECT id FROM demo WHERE name = '{}'\".format(\n"
                    "            name\n"
                    "        )\n"
                    "    )\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertTrue(_sql_errors(payload), payload["findings"])

    def test_multiline_percent_and_concat_execute_are_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/percent.py": (
                    "def search(cr, name):\n"
                    "    cr.execute(\n"
                    "        \"SELECT id FROM demo WHERE name = '%s'\" % name\n"
                    "    )\n"
                ),
                "models/concat.py": (
                    "def search(cr, name):\n"
                    "    cr.execute(\n"
                    "        \"SELECT id FROM demo WHERE name = '\" + name\n"
                    "    )\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            files = {finding["file"] for finding in _sql_errors(payload)}
            self.assertIn("models/percent.py", files)
            self.assertIn("models/concat.py", files)

    def test_parameterized_execute_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def search(cr, name):\n"
                    "    cr.execute(\n"
                    "        \"SELECT id FROM demo WHERE name = %s\",\n"
                    "        [name],\n"
                    "    )\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(_sql_errors(payload), payload["findings"])

    def test_commented_sql_format_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def search(cr, name):\n"
                    "    # cr.execute(f\"SELECT id FROM demo WHERE name = '{name}'\")\n"
                    "    # cr.execute(\"SELECT {}\".format(name))\n"
                    "    return name\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(_sql_errors(payload), payload["findings"])


class TestAntiPatternSudo(unittest.TestCase):
    def test_single_sudo_is_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def elevate(records):\n"
                    "    return records.sudo().write({'active': True})\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            warnings = _sudo_warnings(payload)
            self.assertEqual(len(warnings), 1, payload["findings"])
            self.assertEqual(warnings[0]["file"], "models/demo.py")

    def test_commented_sudo_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def elevate(records):\n"
                    "    # records.sudo().write({'active': True})\n"
                    "    return records\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(_sudo_warnings(payload), payload["findings"])


class TestAntiPatternMigrationsAndScaffold(unittest.TestCase):
    def test_cr_commit_in_migrations_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "migrations/18.0.1.0.1/post-migrate.py": (
                    "def migrate(cr, version):\n"
                    "    cr.execute(\"UPDATE demo SET active = TRUE\")\n"
                    "    cr.commit()\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            commit_errors = [
                finding
                for finding in payload["findings"]
                if "cr.commit()" in finding["message"]
            ]
            self.assertFalse(commit_errors, payload["findings"])

    def test_cr_commit_outside_migrations_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def persist(cr):\n"
                    "    cr.commit()\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertTrue(
                any("cr.commit()" in finding["message"] for finding in payload["findings"]),
                payload["findings"],
            )

    def test_commented_cr_commit_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = _write_module(tmp, {
                "models/demo.py": (
                    "def persist(cr):\n"
                    "    # cr.commit()\n"
                    "    return None\n"
                ),
            })
            result, payload = _run_checker(module)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_generated_scaffold_has_no_sudo_and_passes_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            scaffold = subprocess.run(
                [
                    sys.executable,
                    str(SCAFFOLD),
                    "--name", "demo_skill",
                    "--title", "Demo Skill",
                    "--version", "18.0",
                    "--models", "demo.skill.record",
                    "--output", tmp,
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(scaffold.returncode, 0, scaffold.stdout + scaffold.stderr)
            module = Path(tmp) / "demo_skill"
            python_sources = "\n".join(
                path.read_text(encoding="utf-8")
                for path in module.rglob("*.py")
            )
            self.assertNotIn(".sudo()", python_sources)

            result, payload = _run_checker(module, version="18.0")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(payload["summary"]["success"])
            self.assertFalse(_sudo_warnings(payload), payload["findings"])
