"""Support for Odoo 14.0 and 15.0 in detection, scaffold, CLI, and docs."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DETECT = ROOT / "scripts" / "detect_odoo_version.py"
SCAFFOLD = ROOT / "scripts" / "scaffold_module.py"
ANTI = ROOT / "scripts" / "check_anti_patterns.py"
GENERATE = ROOT / "scripts" / "generate_tests.py"


def _cli_command():
    script = Path(sys.executable).resolve().parent / "odoo-superskill"
    if script.is_file():
        return [str(script)]
    return [sys.executable, "-m", "odoo_superskill"]


def run_detect(*args):
    return subprocess.run(
        [sys.executable, str(DETECT), *args],
        capture_output=True,
        text=True,
    )


def scaffold(version, output):
    result = subprocess.run(
        [
            sys.executable,
            str(SCAFFOLD),
            "--name",
            "demo_skill",
            "--title",
            "Demo Skill",
            "--version",
            version,
            "--models",
            "demo.skill.record",
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
    )
    return result, Path(output) / "demo_skill"


class TestLegacyDetect(unittest.TestCase):
    def test_manifest_14_is_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "demo14"
            module.mkdir()
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo 14', 'version': '14.0.1.0.0', 'depends': ['base']}\n"
            )
            result = run_detect("--json", str(module))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"version": "14.0"})
        self.assertNotIn("not in the supported list", result.stderr)

    def test_manifest_15_is_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "demo15"
            module.mkdir()
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo 15', 'version': '15.0.1.0.0', 'depends': ['base']}\n"
            )
            result = run_detect("--json", str(module))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"version": "15.0"})
        self.assertNotIn("not in the supported list", result.stderr)

    def test_human_output_for_14_recommends_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "demo14"
            module.mkdir()
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo 14', 'version': '14.0.1.0.0', 'depends': ['base']}\n"
            )
            result = run_detect(str(module))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Detected Odoo version: 14.0", result.stdout)
        self.assertIn("Use <tree> for list views", result.stdout)

    def test_git_branch_14_is_detected(self):
        tmp_root = ROOT / ".tmp"
        tmp_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=tmp_root) as tmp:
            module = Path(tmp) / "demo_branch"
            module.mkdir()
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo Branch', 'version': '16.0.1.0.0', 'depends': ['base']}\n"
            )
            subprocess.run(
                ["git", "init", "-b", "14.0"],
                cwd=tmp,
                check=True,
                capture_output=True,
                text=True,
            )
            result = run_detect("--json", str(module))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"version": "14.0"})


class TestLegacyScaffold(unittest.TestCase):
    def _assert_legacy_module(self, version):
        with tempfile.TemporaryDirectory() as tmp:
            result, module = scaffold(version, tmp)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            views = (module / "views" / "demo_skill_record_views.xml").read_text()
            model = (module / "models" / "demo_skill_record.py").read_text()
            tests = (module / "tests" / "test_demo_skill_record.py").read_text()
            manifest = (module / "__manifest__.py").read_text()
            self.assertIn("<tree", views)
            self.assertIn("attrs=", views)
            self.assertIn('view_mode">tree,form', views)
            self.assertNotIn("<list", views)
            self.assertIn("ir.model.access.csv", manifest)
            self.assertTrue((module / "security" / "ir.model.access.csv").is_file())
            self.assertFalse((module / "security" / "ir.access.csv").exists())
            self.assertIn("_sql_constraints", model)
            self.assertIn("from odoo import _, api, fields, models", model)
            self.assertNotIn("self.env._(", model)
            self.assertIn("TransactionCase", tests)
            self.assertNotIn("BaseCommon", tests)
            commands = [
                ["scripts/validate_manifest.py", str(module)],
                ["scripts/check_acls.py", str(module)],
                ["scripts/check_rules.py", str(module)],
                ["scripts/check_anti_patterns.py", str(module), "--version", version],
                ["scripts/check_test_coverage.py", str(module)],
            ]
            for command in commands:
                check = subprocess.run(
                    [sys.executable, str(ROOT / command[0]), *command[1:]],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    check.returncode,
                    0,
                    command[0] + "\n" + check.stdout + check.stderr,
                )

    def test_scaffold_14_uses_legacy_tree_attrs_and_acls(self):
        self._assert_legacy_module("14.0")

    def test_scaffold_15_uses_legacy_tree_attrs_and_acls(self):
        self._assert_legacy_module("15.0")

    def test_cli_scaffold_accepts_14_and_15(self):
        for version in ("14.0", "15.0"):
            with tempfile.TemporaryDirectory() as tmp:
                result = subprocess.run(
                    [
                        *_cli_command(),
                        "scaffold",
                        "--name",
                        "demo_skill",
                        "--title",
                        "Demo Skill",
                        "--version",
                        version,
                        "--models",
                        "demo.skill.record",
                        "--output",
                        tmp,
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                views = (
                    Path(tmp) / "demo_skill" / "views" / "demo_skill_record_views.xml"
                ).read_text()
                self.assertIn("<tree", views)

    def test_cli_scaffold_still_rejects_13(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [
                    *_cli_command(),
                    "scaffold",
                    "--name",
                    "demo_skill",
                    "--version",
                    "13.0",
                    "--models",
                    "demo.skill.record",
                    "--output",
                    tmp,
                ],
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)


class TestLegacyAntiPatterns(unittest.TestCase):
    def _module(self, tmp, version, files):
        module = Path(tmp) / "demo_legacy"
        module.mkdir()
        (module / "__init__.py").write_text("")
        (module / "__manifest__.py").write_text(
            f"{{'name': 'Demo Legacy', 'version': '{version}.1.0.0', 'depends': ['base']}}\n"
        )
        for rel_path, content in files.items():
            path = module / rel_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        return module

    def test_list_tag_is_error_on_14(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._module(
                tmp,
                "14.0",
                {
                    "views/demo.xml": (
                        '<?xml version="1.0"?>\n<odoo>\n'
                        '  <record id="view_demo" model="ir.ui.view">\n'
                        "    <field name=\"arch\" type=\"xml\">\n"
                        "      <list><field name=\"name\"/></list>\n"
                        "    </field>\n"
                        "  </record>\n</odoo>\n"
                    )
                },
            )
            result = subprocess.run(
                [sys.executable, str(ANTI), str(module), "--version", "14.0"],
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("<list>", result.stdout + result.stderr)

    def test_attrs_and_name_get_are_allowed_on_14(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._module(
                tmp,
                "14.0",
                {
                    "models/demo.py": (
                        "from odoo import models\n\n"
                        "class Demo(models.Model):\n"
                        "    _name = 'demo.legacy'\n"
                        "    _description = 'Demo'\n\n"
                        "    def name_get(self):\n"
                        "        return [(rec.id, rec.display_name) for rec in self]\n"
                    ),
                    "views/demo.xml": (
                        '<?xml version="1.0"?>\n<odoo>\n'
                        '  <record id="view_demo" model="ir.ui.view">\n'
                        "    <field name=\"arch\" type=\"xml\">\n"
                        "      <form>\n"
                        "        <field name=\"name\" "
                        "attrs=\"{'invisible': [('state', '=', 'draft')]}\"/>\n"
                        "      </form>\n"
                        "    </field>\n"
                        "  </record>\n</odoo>\n"
                    ),
                },
            )
            result = subprocess.run(
                [sys.executable, str(ANTI), str(module), "--version", "14.0"],
                capture_output=True,
                text=True,
            )
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, combined)
        self.assertNotIn("attrs", combined)
        self.assertNotIn("name_get", combined)


class TestLegacyGenerateTests(unittest.TestCase):
    def test_generate_tests_on_14_uses_transaction_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "demo14"
            (module / "models").mkdir(parents=True)
            (module / "__init__.py").write_text("from . import models\n")
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo 14', 'version': '14.0.1.0.0', 'depends': ['base']}\n"
            )
            (module / "models" / "__init__.py").write_text("from . import demo\n")
            (module / "models" / "demo.py").write_text(
                "from odoo import fields, models\n\n"
                "class Demo(models.Model):\n"
                "    _name = 'demo.legacy'\n"
                "    _description = 'Demo'\n"
                "    name = fields.Char()\n"
            )
            result = subprocess.run(
                [sys.executable, str(GENERATE), str(module)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            generated = (module / "tests" / "test_demo_legacy.py").read_text()
        self.assertIn("TransactionCase", generated)
        self.assertNotIn("BaseCommon", generated)


class TestLegacyDocs(unittest.TestCase):
    def test_skill_manifest_lists_14_and_15(self):
        manifest = json.loads((ROOT / "skill-manifest.json").read_text())
        versions = manifest["compatibility"]["odoo_versions"]
        self.assertEqual(
            versions,
            ["14.0", "15.0", "16.0", "17.0", "18.0", "19.0", "20.0"],
        )

    def test_public_docs_cover_14_and_15(self):
        skill = (ROOT / "SKILL.md").read_text()
        readme = (ROOT / "README.md").read_text()
        migrations = (ROOT / "references" / "migrations-and-versions.md").read_text()
        frontend = (ROOT / "references" / "frontend-ui-rules.md").read_text()
        backend = (ROOT / "references" / "backend-rules.md").read_text()
        self.assertIn("14.0", skill)
        self.assertIn("15.0", skill)
        self.assertIn("14.0 / 15.0 / 16.0 / 17.0 / 18.0 / 19.0 / 20.0", skill)
        self.assertIn("14.0", readme)
        self.assertIn("15.0", readme)
        self.assertIn("**14.0**", migrations)
        self.assertIn("**15.0**", migrations)
        self.assertIn("Odoo 14.0", frontend)
        self.assertIn("attrs", frontend)
        self.assertIn("Command", backend)
        self.assertIn("15.0", backend)
        self.assertIn("(0, 0", backend)

    def test_odoo_skills_reference_corrects_command_and_file_open(self):
        text = (ROOT / "references" / "odoo-skills.md").read_text()
        self.assertIn("Command", text)
        self.assertIn("15.0", text)
        self.assertIn("file_open", text)
        self.assertIn("14.0", text)
        self.assertNotIn("`Command` helpers exist from 16.0", text)
        self.assertNotIn("`odoo.tools.file_open` exists from 16.0", text)
        self.assertIn("Portal and public groups exist from", text)
        self.assertIn("14.0", text)
        self.assertNotIn("Portal and public groups exist from\n  16.0", text)
        self.assertIn("t-esc", text)

    def test_tour_template_covers_legacy_registration(self):
        text = (ROOT / "templates" / "tests" / "tour.js.tpl").read_text()
        self.assertIn("odoo.define", text)
        self.assertIn("tour.register", text)
        self.assertIn("web.assets_tests", text)
        self.assertIn("14.0", text)
        testing = (ROOT / "references" / "testing.md").read_text()
        self.assertIn("tour.register", testing)
        self.assertIn("web.assets_tests", testing)
