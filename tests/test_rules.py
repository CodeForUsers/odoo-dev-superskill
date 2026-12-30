"""ir.rule checker: multi-company coverage, domain_force, and global rules."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_rules.py"
SCAFFOLD = ROOT / "scripts" / "scaffold_module.py"


class TestCheckRules(unittest.TestCase):
    def _write_module(self, tmp, model_src, xml_src=None, extra_files=None):
        module = Path(tmp) / "demo_rules"
        (module / "models").mkdir(parents=True)
        (module / "security").mkdir()
        (module / "__init__.py").write_text("")
        (module / "__manifest__.py").write_text(
            "{'name': 'Demo Rules', 'version': '18.0.1.0.0', 'depends': ['base']}\n"
        )
        (module / "models" / "demo.py").write_text(model_src)
        if xml_src is not None:
            (module / "security" / "security.xml").write_text(xml_src)
        for rel_path, content in (extra_files or {}).items():
            path = module / rel_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        return module

    def _run_checker(self, module, *extra):
        return subprocess.run(
            [sys.executable, str(CHECKER), str(module), *extra],
            capture_output=True,
            text=True,
        )

    def _json_report(self, module):
        result = self._run_checker(module, "--json")
        combined = result.stdout + result.stderr
        self.assertNotIn("Traceback", combined)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        self.assertEqual(result.stdout.strip(), json.dumps(payload, indent=2))
        self.assertIn("rules", payload)
        self.assertIn("summary", payload)
        return result, payload

    def _findings(self, payload, severity=None, needle=None):
        findings = payload["rules"]
        if severity:
            findings = [item for item in findings if item["severity"] == severity]
        if needle:
            findings = [
                item
                for item in findings
                if needle.lower() in item["message"].lower()
            ]
        return findings

    def test_company_model_without_rule_is_error(self):
        model_src = (
            "from odoo import fields, models\n\n"
            "class DemoCompany(models.Model):\n"
            '    _name = "demo.company"\n'
            '    _description = "Demo Company"\n'
            '    company_id = fields.Many2one("res.company")\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, model_src)
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="demo.company")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(payload["summary"]["success"])
            self.assertGreaterEqual(payload["summary"]["errors"], 1)
            self.assertEqual(payload["summary"]["errors"], len(
                self._findings(payload, severity="ERROR")
            ))

    def test_rule_without_domain_force_is_error(self):
        model_src = (
            "from odoo import fields, models\n\n"
            "class DemoCompany(models.Model):\n"
            '    _name = "demo.company"\n'
            '    _description = "Demo Company"\n'
            '    company_id = fields.Many2one("res.company")\n'
        )
        xml_src = """<?xml version="1.0" encoding="UTF-8"?>
<odoo>
    <record id="rule_demo_company" model="ir.rule">
        <field name="name">Demo company rule</field>
        <field name="model_id" ref="model_demo_company"/>
    </record>
</odoo>
"""
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, model_src, xml_src)
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="domain_force")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(payload["summary"]["success"])

    def test_global_rule_on_non_company_model_is_warning(self):
        model_src = (
            "from odoo import fields, models\n\n"
            "class DemoNote(models.Model):\n"
            '    _name = "demo.note"\n'
            '    _description = "Demo Note"\n'
            "    name = fields.Char()\n"
        )
        xml_src = """<?xml version="1.0" encoding="UTF-8"?>
<odoo>
    <record id="rule_demo_note" model="ir.rule">
        <field name="name">Demo note global</field>
        <field name="model_id" ref="demo_rules.model_demo_note"/>
        <field name="domain_force">[(1, '=', 1)]</field>
    </record>
</odoo>
"""
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, model_src, xml_src)
            result, payload = self._json_report(module)
            warnings = self._findings(payload, severity="WARNING", needle="demo.note")
            self.assertTrue(warnings, payload)
            self.assertEqual(self._findings(payload, severity="ERROR"), [])
            self.assertEqual(result.returncode, 0)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertGreaterEqual(payload["summary"]["warnings"], 1)

    def test_odoo_20_company_model_without_restriction_is_error(self):
        model_src = (
            "from odoo import fields, models\n\n"
            "class DemoCompany(models.Model):\n"
            '    _name = "demo.company"\n'
            '    _description = "Demo Company"\n'
            '    company_id = fields.Many2one("res.company")\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, model_src)
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo Rules', 'version': '20.0.1.0.0', 'depends': ['base']}\n"
            )
            (module / "security" / "ir.access.csv").write_text(
                "id,name,model_id,group_id/id,operation,domain\n"
                "access_demo_company,demo.company,demo.company,base.group_user,crud,\n"
            )
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="demo.company")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_odoo_20_company_restriction_row_passes(self):
        model_src = (
            "from odoo import fields, models\n\n"
            "class DemoCompany(models.Model):\n"
            '    _name = "demo.company"\n'
            '    _description = "Demo Company"\n'
            '    company_id = fields.Many2one("res.company")\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, model_src)
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo Rules', 'version': '20.0.1.0.0', 'depends': ['base']}\n"
            )
            (module / "security" / "ir.access.csv").write_text(
                "id,name,model_id,group_id/id,operation,domain\n"
                "access_demo_company,demo.company,demo.company,base.group_user,crud,\n"
                'demo_company_rule,Demo company,demo.company,,crud,'
                '"[(\'company_id\', \'in\', company_ids)]"\n'
            )
            result, payload = self._json_report(module)
            self.assertEqual(result.returncode, 0, payload)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)

    def test_odoo_20_restriction_without_domain_is_error(self):
        model_src = (
            "from odoo import fields, models\n\n"
            "class DemoCompany(models.Model):\n"
            '    _name = "demo.company"\n'
            '    _description = "Demo Company"\n'
            '    company_id = fields.Many2one("res.company")\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, model_src)
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo Rules', 'version': '20.0.1.0.0', 'depends': ['base']}\n"
            )
            (module / "security" / "ir.access.csv").write_text(
                "id,name,model_id,group_id/id,operation,domain\n"
                "access_demo_company,demo.company,demo.company,base.group_user,crud,\n"
                "demo_company_rule,Demo company,demo.company,,crud,\n"
            )
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="domain")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_scaffold_20_passes_rule_checks(self):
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
                    "20.0",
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
            result, payload = self._json_report(module)
            self.assertEqual(result.returncode, 0, payload)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)

    def test_scaffold_18_passes_without_global_warning(self):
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
            result, payload = self._json_report(module)
            self.assertEqual(result.returncode, 0, payload)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertEqual(self._findings(payload, severity="ERROR"), [])
            self.assertEqual(self._findings(payload, severity="WARNING"), [])

    def test_underscore_model_name_matches_xml_id_rule(self):
        model_src = (
            "from odoo import fields, models\n\n"
            "class DemoSkillRecord(models.Model):\n"
            '    _name = "demo.skill_record"\n'
            '    _description = "Demo Skill Record"\n'
            '    company_id = fields.Many2one("res.company")\n'
        )
        xml_src = """<?xml version="1.0" encoding="UTF-8"?>
<odoo>
    <record id="rule_demo_skill_record" model="ir.rule">
        <field name="name">Demo skill record rule</field>
        <field name="model_id" ref="model_demo_skill_record"/>
        <field name="domain_force">[('company_id', 'in', company_ids)]</field>
    </record>
</odoo>
"""
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, model_src, xml_src)
            result, payload = self._json_report(module)
            errors = self._findings(
                payload, severity="ERROR", needle="demo.skill_record"
            )
            self.assertFalse(errors, payload)
            self.assertEqual(result.returncode, 0)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)

    def test_malformed_xml_and_python_warn_without_traceback(self):
        model_src = "class Broken(\n"
        xml_src = "<odoo><record model='ir.rule'>"
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, model_src, xml_src)
            result, payload = self._json_report(module)
            self.assertGreaterEqual(payload["summary"]["warnings"], 1)
            self.assertTrue(self._findings(payload, severity="WARNING"), payload)
            self.assertEqual(result.returncode, 0 if payload["summary"]["errors"] == 0 else 1)
