"""ACL checker: commented CSV files, missing ACLs, and JSON output."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_acls.py"
TEMPLATE = ROOT / "templates" / "security" / "ir.model.access.csv.tpl"

ACL_HEADER = (
    "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
)


class TestCheckAcls(unittest.TestCase):
    def _write_module(self, tmp, csv_content, models=None):
        models = models or {"demo.acl": "demo_acl"}
        module = Path(tmp) / "demo_acl"
        (module / "models").mkdir(parents=True)
        (module / "security").mkdir()
        (module / "__init__.py").write_text("")
        (module / "__manifest__.py").write_text(
            "{'name': 'Demo ACL', 'version': '18.0.1.0.0', 'depends': ['base']}\n"
        )
        model_lines = ["from odoo import models\n"]
        for model_name, class_name in models.items():
            model_lines.append(
                f"\nclass {class_name}(models.Model):\n"
                f'    _name = "{model_name}"\n'
                f'    _description = "{class_name}"\n'
            )
        (module / "models" / "demo.py").write_text("".join(model_lines))
        (module / "security" / "ir.model.access.csv").write_text(csv_content)
        return module

    def _run_checker(self, module, *extra):
        return subprocess.run(
            [sys.executable, str(CHECKER), str(module), *extra],
            capture_output=True,
            text=True,
        )

    def _assert_no_traceback(self, result):
        combined = result.stdout + result.stderr
        self.assertNotIn("Traceback", combined)
        self.assertNotIn("AttributeError", combined)

    def test_comment_lines_after_header_do_not_traceback(self):
        csv_content = (
            ACL_HEADER
            + "# ACL naming conventions\n"
            + "# another comment\n"
            + "access_demo_acl_user,demo.acl.user,model_demo_acl,base.group_user,1,1,1,0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, csv_content)
            result = self._run_checker(module)
            self._assert_no_traceback(result)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_official_template_json_emits_json_without_attribute_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, "")
            shutil.copyfile(
                TEMPLATE, module / "security" / "ir.model.access.csv"
            )
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            payload = json.loads(result.stdout)
            self.assertIn("summary", payload)
            self.assertIn("models", payload)

    def test_valid_csv_still_detects_missing_acl(self):
        csv_content = (
            ACL_HEADER
            + "access_demo_acl_user,demo.acl.user,model_demo_acl,base.group_user,1,1,1,0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                csv_content,
                models={"demo.acl": "DemoAcl", "demo.missing": "DemoMissing"},
            )
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(payload["summary"]["success"])
            missing = [
                error
                for error in payload["errors"]
                if "demo.missing" in error and "no ACL entry" in error
            ]
            self.assertTrue(missing, payload)
            covered = [
                model
                for model in payload["models"]
                if model["model"] == "demo.acl"
            ]
            self.assertTrue(covered and covered[0]["has_acl"], payload)

    def test_json_stdout_is_only_json(self):
        csv_content = (
            ACL_HEADER
            + "# comment after header\n"
            + "access_demo_acl_user,demo.acl.user,model_demo_acl,base.group_user,1,1,1,0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, csv_content)
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            self.assertEqual(result.stderr, "")
            payload = json.loads(result.stdout)
            self.assertEqual(result.stdout.strip(), json.dumps(payload, indent=2))
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(result.returncode, 0)

    def _write_module_20(self, tmp, csv_content, models=None):
        models = models or {"demo.acl": "demo_acl"}
        module = Path(tmp) / "demo_acl"
        (module / "models").mkdir(parents=True)
        (module / "security").mkdir()
        (module / "__init__.py").write_text("")
        (module / "__manifest__.py").write_text(
            "{'name': 'Demo ACL', 'version': '20.0.1.0.0', 'depends': ['base']}\n"
        )
        model_lines = ["from odoo import models\n"]
        for model_name, class_name in models.items():
            model_lines.append(
                f"\nclass {class_name}(models.Model):\n"
                f'    _name = "{model_name}"\n'
                f'    _description = "{class_name}"\n'
            )
        (module / "models" / "demo.py").write_text("".join(model_lines))
        (module / "security" / "ir.access.csv").write_text(csv_content)
        return module

    def test_odoo_20_ir_access_csv_covers_permission_rows(self):
        csv_content = (
            "id,name,model_id,group_id/id,operation,domain\n"
            "access_demo_acl_user,demo.acl.user,demo.acl,base.group_user,cru,\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module_20(tmp, csv_content)
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(payload["summary"]["success"], payload)
            covered = [
                model for model in payload["models"] if model["model"] == "demo.acl"
            ]
            self.assertTrue(covered and covered[0]["has_acl"], payload)

    def test_odoo_20_restriction_row_alone_does_not_cover_model(self):
        csv_content = (
            "id,name,model_id,group_id/id,operation,domain\n"
            'demo_acl_company,demo.acl company,demo.acl,,crud,'
            '"[(\'company_id\', \'in\', company_ids)]"\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module_20(tmp, csv_content)
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 1)
            missing = [
                error
                for error in payload["errors"]
                if "demo.acl" in error and "ir.access.csv" in error
            ]
            self.assertTrue(missing, payload)

    def test_odoo_20_legacy_acl_csv_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module_20(tmp, "")
            (module / "security" / "ir.access.csv").unlink()
            (module / "security" / "ir.model.access.csv").write_text(
                ACL_HEADER
                + "access_demo_acl_user,demo.acl.user,model_demo_acl,base.group_user,1,1,1,0\n"
            )
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 1)
            joined = "\n".join(payload["errors"])
            self.assertIn("ir.access.csv", joined)
            self.assertNotIn("Traceback", joined)

    def test_odoo_20_cud_for_everyone_is_error(self):
        csv_content = (
            "id,name,model_id,group_id/id,operation,domain\n"
            "access_demo_acl_everyone,demo.acl.everyone,demo.acl,"
            "base.group_everyone,cru,\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module_20(tmp, csv_content)
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 1, payload)
            joined = "\n".join(payload["errors"])
            self.assertIn("group_everyone", joined)

    def test_odoo_18_write_for_portal_is_error(self):
        csv_content = (
            ACL_HEADER
            + "access_demo_acl_portal,demo.acl.portal,model_demo_acl,"
            "base.group_portal,1,1,0,0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, csv_content)
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 1, payload)
            joined = "\n".join(payload["errors"])
            self.assertIn("group_portal", joined)

    def test_odoo_18_read_only_portal_is_allowed(self):
        csv_content = (
            ACL_HEADER
            + "access_demo_acl_user,demo.acl.user,model_demo_acl,"
            "base.group_user,1,1,1,0\n"
            "access_demo_acl_portal,demo.acl.portal,model_demo_acl,"
            "base.group_portal,1,0,0,0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, csv_content)
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 0, payload)
            self.assertTrue(payload["summary"]["success"], payload)

    def test_json_file_is_relative_to_module_and_exists(self):
        csv_content = (
            ACL_HEADER
            + "access_demo_acl_user,demo.acl.user,model_demo_acl,base.group_user,1,1,1,0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, csv_content)
            result = self._run_checker(module, "--json")
            self._assert_no_traceback(result)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["models"], payload)
            for model in payload["models"]:
                file_path = model["file"]
                self.assertTrue(
                    file_path.startswith("models/"),
                    file_path,
                )
                self.assertNotIn("..", Path(file_path).parts)
                self.assertFalse(Path(file_path).is_absolute(), file_path)
                self.assertTrue((module / file_path).is_file(), file_path)
