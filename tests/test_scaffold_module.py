import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def scaffold(version, output):
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "scaffold_module.py"),
            "--name", "demo_skill",
            "--title", "Demo Skill",
            "--version", version,
            "--models", "demo.skill.record",
            "--output", str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return Path(output) / "demo_skill"


class TestScaffoldModule(unittest.TestCase):
    def test_odoo_16_uses_attrs(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold("16.0", tmp)
            views = (module / "views" / "demo_skill_record_views.xml").read_text()
            self.assertIn("<tree", views)
            self.assertIn("attrs=", views)
            self.assertNotIn("invisible=\"state != 'draft'\"", views)

    def test_odoo_20_uses_constraint_api_and_valid_demo(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold("20.0", tmp)
            model = (module / "models" / "demo_skill_record.py").read_text()
            demo = (module / "demo" / "demo_data.xml").read_text()
            self.assertIn(
                'models.UniqueIndex("(name, company_id)", "Name must be unique per company.")',
                model,
            )
            self.assertNotIn("_sql_constraints", model)
            self.assertIn("self.env._(", model)
            self.assertIn('ref="base.main_company"', demo)

    def test_generated_module_passes_own_validators(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold("20.0", tmp)
            commands = [
                ["scripts/validate_manifest.py", str(module)],
                ["scripts/check_acls.py", str(module)],
                ["scripts/check_anti_patterns.py", str(module), "--version", "20.0"],
                ["scripts/check_test_coverage.py", str(module)],
            ]
            for command in commands:
                result = subprocess.run(
                    [sys.executable, str(ROOT / command[0]), *command[1:]],
                    capture_output=True,
                    text=True,
                )
                combined = result.stdout + result.stderr
                self.assertEqual(result.returncode, 0, combined)
                if command[0] == "scripts/check_anti_patterns.py":
                    self.assertNotIn("Dynamic string formatting", combined)

    def test_odoo_18_scaffold_has_no_coverage_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold("18.0", tmp)
            tests_path = module / "tests" / "test_demo_skill_record.py"
            tests = tests_path.read_text()
            compile(tests, str(tests_path), "exec")
            self.assertIn("def test_read_demo_skill_record", tests)
            self.assertIn("def test_write_demo_skill_record", tests)
            self.assertIn("def test_unlink_demo_skill_record", tests)
            self.assertIn("def test_compute_display_name_demo_skill_record", tests)
            self.assertIn("def test_constraint_name_required_demo_skill_record", tests)
            self.assertIn("ValidationError", tests)
            self.assertRegex(tests, r'["\']name["\']\s*:\s*False')

            model = (module / "models" / "demo_skill_record.py").read_text()
            self.assertIn('if rec.state not in ("draft", "cancelled"):', model)

            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "check_test_coverage.py"),
                    str(module),
                    "--json",
                ],
                capture_output=True,
                text=True,
            )
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, combined)
            payload = json.loads(result.stdout)
            warnings = "\n".join(payload.get("warnings", []))
            for snippet in (
                "No test found for 'read'",
                "No test found for 'write'",
                "No test found for 'unlink'",
                "No test found for compute methods",
                "No test found for constraints/validations",
            ):
                self.assertNotIn(snippet, warnings, combined)

    def test_odoo_19_security_uses_privilege_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold("19.0", tmp)
            security = (module / "security" / "security.xml").read_text()
            self.assertIn("privilege_id", security)
            self.assertIn("user_ids", security)
            self.assertIn('model="res.groups.privilege"', security)
            self.assertNotIn('<field name="users"', security)
            groups = re.findall(
                r'<record\b[^>]*\bmodel="res\.groups"[^>]*>.*?</record>',
                security,
                flags=re.DOTALL,
            )
            self.assertGreaterEqual(len(groups), 1)
            for group in groups:
                self.assertNotIn("category_id", group)
                self.assertIn("privilege_id", group)

    def test_manifest_loads_security_xml_before_acl_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold("18.0", tmp)
            manifest = (module / "__manifest__.py").read_text()
            xml_pos = manifest.find("security/security.xml")
            csv_pos = manifest.find("security/ir.model.access.csv")
            self.assertNotEqual(xml_pos, -1, manifest)
            self.assertNotEqual(csv_pos, -1, manifest)
            self.assertLess(xml_pos, csv_pos, manifest)


def _load_anti_patterns():
    spec = importlib.util.spec_from_file_location(
        "check_anti_patterns", ROOT / "scripts" / "check_anti_patterns.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestTranslationAntiPattern(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checker = _load_anti_patterns()

    def test_named_placeholder_is_not_dynamic(self):
        line = (
            'self.env._("Cannot delete record %(name)s in state %(state)s.", '
            "name=rec.name, state=rec.state)"
        )
        self.assertFalse(self.checker.translation_uses_dynamic_format(line))

    def test_fstring_and_format_on_result_are_dynamic(self):
        samples = [
            'self.env._(f"Cannot delete {rec.name}")',
            '_("Cannot delete %s") % rec.name',
            'self.env._("Cannot delete {}").format(rec.name)',
            '_("Cannot delete %s" % rec.name)',
        ]
        for line in samples:
            self.assertTrue(
                self.checker.translation_uses_dynamic_format(line),
                line,
            )
