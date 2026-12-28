"""Tests for the multi-company ir.rule checker."""

import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_rules.py"


def run_checker(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=cwd,
    )


def write_module(root, *, model_name="demo.rule.record", with_company=True, rules_xml=None):
    module = Path(root) / "demo_rule"
    (module / "models").mkdir(parents=True)
    (module / "security").mkdir(parents=True)
    (module / "__manifest__.py").write_text(
        textwrap.dedent(
            """\
            {
                "name": "Demo Rule",
                "version": "18.0.1.0.0",
                "depends": ["base"],
                "data": ["security/rules.xml"],
                "installable": True,
            }
            """
        ),
        encoding="utf-8",
    )
    company_field = ""
    if with_company:
        company_field = (
            '    company_id = fields.Many2one("res.company", required=True)\n'
        )
    (module / "models" / "__init__.py").write_text(
        "from . import record\n", encoding="utf-8"
    )
    (module / "models" / "record.py").write_text(
        textwrap.dedent(
            f"""\
            from odoo import fields, models

            class DemoRuleRecord(models.Model):
                _name = "{model_name}"
                _description = "Demo Rule Record"

                name = fields.Char()
            """
        )
        + company_field,
        encoding="utf-8",
    )
    xml_id = model_name.replace(".", "_")
    if rules_xml is None:
        rules_xml = textwrap.dedent(
            f"""\
            <?xml version="1.0" encoding="UTF-8"?>
            <odoo>
                <record id="demo_rule.rule_{xml_id}_company" model="ir.rule">
                    <field name="name">Demo Rule Record: multi-company</field>
                    <field name="model_id" ref="demo_rule.model_{xml_id}"/>
                    <field name="domain_force">['|', ('company_id', '=', False), ('company_id', 'in', company_ids)]</field>
                </record>
            </odoo>
            """
        )
    (module / "security" / "rules.xml").write_text(rules_xml, encoding="utf-8")
    return module


class TestCheckRules(unittest.TestCase):
    def test_help_exits_zero(self):
        result = run_checker("--help")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("usage:", output.lower())

    def test_unknown_flag_exits_2(self):
        result = run_checker("--not-a-flag")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_json_shape_and_optional_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            with_path = run_checker(str(module), "--json")
            self.assertEqual(with_path.returncode, 0, with_path.stdout + with_path.stderr)
            payload = json.loads(with_path.stdout)
            self.assertIsInstance(payload["rules"], list)
            self.assertIn("success", payload["summary"])
            self.assertIn("errors", payload["summary"])
            self.assertIn("warnings", payload["summary"])
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)

            from_cwd = run_checker("--json", cwd=str(module))
            self.assertEqual(from_cwd.returncode, 0, from_cwd.stdout + from_cwd.stderr)
            cwd_payload = json.loads(from_cwd.stdout)
            self.assertTrue(cwd_payload["summary"]["success"])
            self.assertEqual(len(cwd_payload["rules"]), len(payload["rules"]))

    def test_scaffold_18_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            scaffold = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "scaffold_module.py"),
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
            result = run_checker(str(module), "--json")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertGreaterEqual(len(payload["rules"]), 1)

    def test_company_model_without_rule_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                rules_xml="<?xml version='1.0'?><odoo></odoo>\n",
            )
            result = run_checker(str(module), "--json")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            payload = json.loads(result.stdout)
            self.assertFalse(payload["summary"]["success"])
            self.assertGreaterEqual(payload["summary"]["errors"], 1)

    def test_rule_without_domain_force_is_error(self):
        xml_id = "demo_rule_record"
        rules_xml = textwrap.dedent(
            f"""\
            <?xml version="1.0" encoding="UTF-8"?>
            <odoo>
                <record id="demo_rule.rule_{xml_id}_company" model="ir.rule">
                    <field name="name">Missing domain</field>
                    <field name="model_id" ref="demo_rule.model_{xml_id}"/>
                </record>
            </odoo>
            """
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, rules_xml=rules_xml)
            result = run_checker(str(module), "--json")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            payload = json.loads(result.stdout)
            self.assertFalse(payload["summary"]["success"])
            self.assertGreaterEqual(payload["summary"]["errors"], 1)
            self.assertTrue(payload["rules"])
            self.assertFalse(payload["rules"][0].get("has_domain_force", True))

    def test_global_rule_on_non_company_model_is_warning(self):
        xml_id = "demo_rule_record"
        rules_xml = textwrap.dedent(
            f"""\
            <?xml version="1.0" encoding="UTF-8"?>
            <odoo>
                <record id="demo_rule.rule_{xml_id}_global" model="ir.rule">
                    <field name="name">Global without groups</field>
                    <field name="model_id" ref="demo_rule.model_{xml_id}"/>
                    <field name="domain_force">[(1, '=', 1)]</field>
                </record>
            </odoo>
            """
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, with_company=False, rules_xml=rules_xml)
            result = run_checker(str(module), "--json")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertGreaterEqual(payload["summary"]["warnings"], 1)

    def test_grouped_rule_on_non_company_model_has_no_warning(self):
        xml_id = "demo_rule_record"
        rules_xml = textwrap.dedent(
            f"""\
            <?xml version="1.0" encoding="UTF-8"?>
            <odoo>
                <record id="demo_rule.rule_{xml_id}_user" model="ir.rule">
                    <field name="name">Users only</field>
                    <field name="model_id" ref="demo_rule.model_{xml_id}"/>
                    <field name="groups" eval="[(4, ref('base.group_user'))]"/>
                    <field name="domain_force">[(1, '=', 1)]</field>
                </record>
            </odoo>
            """
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, with_company=False, rules_xml=rules_xml)
            result = run_checker(str(module), "--json")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertEqual(payload["summary"]["warnings"], 0)

    def test_missing_path_exits_1(self):
        result = run_checker("/no/such/odoo/module", "--json")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
