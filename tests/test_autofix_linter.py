"""Autofix linter: interpreter, JSON failures, and tree-to-list rewrites."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTOFIX = ROOT / "scripts" / "autofix_linter.py"
SCAFFOLD = ROOT / "scripts" / "scaffold_module.py"


def _cli_command():
    script = Path(sys.executable).resolve().parent / "odoo-superskill"
    if script.is_file():
        return [str(script)]
    return [sys.executable, "-m", "odoo_superskill"]


def scaffold_18(output):
    subprocess.run(
        [
            sys.executable,
            str(SCAFFOLD),
            "--name", "demo_skill",
            "--title", "Demo Skill",
            "--version", "18.0",
            "--models", "demo.skill.record",
            "--output", str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return Path(output) / "demo_skill"


def rewrite_list_tags_to_tree(module):
    views = module / "views" / "demo_skill_record_views.xml"
    text = views.read_text()
    views.write_text(text.replace("<list", "<tree").replace("</list>", "</tree>"))
    return views


def run_autofix(module, script=AUTOFIX, env=None):
    return subprocess.run(
        [sys.executable, str(script), str(module)],
        capture_output=True,
        text=True,
        env=env,
    )


class TestAutofixLinter(unittest.TestCase):
    def test_invokes_checkers_with_sys_executable_when_python3_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold_18(tmp)
            empty_bin = Path(tmp) / "empty-bin"
            empty_bin.mkdir()
            env = os.environ.copy()
            env["PATH"] = str(empty_bin)
            result = run_autofix(module, env=env)
            combined = result.stdout + result.stderr
            self.assertNotIn("No such file or directory: 'python3'", combined)
            self.assertNotIn("python3: not found", combined)
            self.assertEqual(result.returncode, 0, combined)
            self.assertIn("No missing ACLs", result.stdout)

    def test_invalid_acl_checker_json_exits_1_without_claiming_no_missing_acls(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold_18(tmp)
            scripts = Path(tmp) / "scripts"
            scripts.mkdir()
            shutil.copy(AUTOFIX, scripts / "autofix_linter.py")
            (scripts / "check_acls.py").write_text(
                "#!/usr/bin/env python3\n"
                "print('not-json')\n"
            )
            shutil.copy(
                ROOT / "scripts" / "check_anti_patterns.py",
                scripts / "check_anti_patterns.py",
            )
            shutil.copy(
                ROOT / "scripts" / "detect_odoo_version.py",
                scripts / "detect_odoo_version.py",
            )
            result = run_autofix(module, script=scripts / "autofix_linter.py")
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, combined)
            self.assertNotIn("No missing ACLs", combined)

    def test_invalid_anti_patterns_json_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold_18(tmp)
            scripts = Path(tmp) / "scripts"
            scripts.mkdir()
            shutil.copy(AUTOFIX, scripts / "autofix_linter.py")
            shutil.copy(
                ROOT / "scripts" / "check_acls.py",
                scripts / "check_acls.py",
            )
            (scripts / "check_anti_patterns.py").write_text(
                "#!/usr/bin/env python3\n"
                "print('checker exploded')\n"
            )
            result = run_autofix(module, script=scripts / "autofix_linter.py")
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, combined)
            self.assertNotIn("No anti-patterns found", combined)

    def test_odoo_18_tree_tags_are_rewritten_to_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold_18(tmp)
            views = rewrite_list_tags_to_tree(module)
            before = views.read_text()
            self.assertIn("<tree", before)
            self.assertIn("</tree>", before)

            checker = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "check_anti_patterns.py"),
                    str(module),
                    "--json",
                ],
                capture_output=True,
                text=True,
            )
            self.assertIn("<tree> tag found", checker.stdout)
            self.assertIn("</tree> closing tag", checker.stdout)

            result = run_autofix(module)
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, combined)
            after = views.read_text()
            self.assertIn("<list", after)
            self.assertIn("</list>", after)
            self.assertNotIn("<tree", after)
            self.assertNotIn("</tree>", after)

    def test_cli_fix_rewrites_tree_tags_on_18_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold_18(tmp)
            views = rewrite_list_tags_to_tree(module)
            env = os.environ.copy()
            env.pop("ODOO_SUPERSKILL_HOME", None)
            result = subprocess.run(
                [*_cli_command(), "fix", str(module)],
                capture_output=True,
                text=True,
                env=env,
            )
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, combined)
            after = views.read_text()
            self.assertIn("<list", after)
            self.assertNotIn("<tree", after)

    def test_odoo_20_missing_access_is_written_to_ir_access_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [
                    sys.executable,
                    str(SCAFFOLD),
                    "--name", "demo_skill",
                    "--title", "Demo Skill",
                    "--version", "20.0",
                    "--models", "demo.skill.record",
                    "--output", tmp,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            module = Path(tmp) / "demo_skill"
            csv_path = module / "security" / "ir.access.csv"
            csv_path.write_text("id,name,model_id,group_id/id,operation,domain\n")
            result = run_autofix(module)
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, combined)
            csv_text = csv_path.read_text()
            self.assertIn("demo.skill.record", csv_text)
            self.assertIn("base.group_user", csv_text)
            self.assertFalse((module / "security" / "ir.model.access.csv").exists())
            self.assertIn("id,name,model_id,group_id/id,operation,domain", csv_text)

    def test_cli_fix_exits_1_when_checker_stdout_is_not_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold_18(tmp)
            home = Path(tmp) / "skill-home"
            home.mkdir()
            shutil.copy(ROOT / "SKILL.md", home / "SKILL.md")
            shutil.copytree(ROOT / "templates", home / "templates")
            shutil.copytree(ROOT / "references", home / "references")
            scripts = home / "scripts"
            scripts.mkdir()
            shutil.copy(AUTOFIX, scripts / "autofix_linter.py")
            shutil.copy(
                ROOT / "scripts" / "scaffold_module.py",
                scripts / "scaffold_module.py",
            )
            (scripts / "check_acls.py").write_text(
                "#!/usr/bin/env python3\n"
                "print('not-json')\n"
            )
            shutil.copy(
                ROOT / "scripts" / "check_anti_patterns.py",
                scripts / "check_anti_patterns.py",
            )
            shutil.copy(
                ROOT / "scripts" / "detect_odoo_version.py",
                scripts / "detect_odoo_version.py",
            )
            env = os.environ.copy()
            env["ODOO_SUPERSKILL_HOME"] = str(home)
            result = subprocess.run(
                [*_cli_command(), "fix", str(module)],
                capture_output=True,
                text=True,
                env=env,
            )
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, combined)
            self.assertNotIn("No missing ACLs", combined)
