import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "coverage_sample"
CHECKER = ROOT / "scripts" / "check_test_coverage.py"


class TestCoverageScript(unittest.TestCase):
    def test_transaction_case_does_not_crash(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "check_test_coverage.py"), str(FIXTURE)],
            capture_output=True,
            text=True,
        )
        self.assertNotIn("AttributeError", result.stderr)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_json_file_paths_are_relative_to_module_and_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "demo_coverage"
            (module / "models").mkdir(parents=True)
            (module / "tests").mkdir()
            (module / "__init__.py").write_text("")
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo Coverage', 'version': '18.0.1.0.0', 'depends': ['base']}\n"
            )
            (module / "models" / "demo.py").write_text(
                "from odoo import models\n"
                "\n"
                "class DemoCoverage(models.Model):\n"
                '    _name = "demo.coverage"\n'
                '    _description = "Demo Coverage"\n'
            )
            (module / "tests" / "__init__.py").write_text(
                "from . import test_demo\n"
            )
            (module / "tests" / "test_demo.py").write_text(
                "from odoo.tests import TransactionCase\n"
                "\n"
                "class TestDemoCoverage(TransactionCase):\n"
                "    def test_create_demo_coverage(self):\n"
                "        self.assertTrue(True)\n"
                "\n"
                "    def test_read_demo_coverage(self):\n"
                "        self.assertTrue(True)\n"
                "\n"
                "    def test_write_demo_coverage(self):\n"
                "        self.assertTrue(True)\n"
                "\n"
                "    def test_unlink_demo_coverage(self):\n"
                "        self.assertTrue(True)\n"
            )
            result = subprocess.run(
                [sys.executable, str(CHECKER), str(module), "--json"],
                capture_output=True,
                text=True,
            )
            self.assertNotIn("Traceback", result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["models"], payload)
            self.assertTrue(payload["test_classes"], payload)
            for item in payload["models"] + payload["test_classes"]:
                file_path = item["file"]
                self.assertFalse(Path(file_path).is_absolute(), file_path)
                self.assertNotIn("..", Path(file_path).parts)
                self.assertTrue((module / file_path).is_file(), file_path)

    def test_base_common_class_counts_as_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "demo_coverage"
            (module / "models").mkdir(parents=True)
            (module / "tests").mkdir()
            (module / "__init__.py").write_text("")
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo Coverage', 'version': '20.0.1.0.0', 'depends': ['base']}\n"
            )
            (module / "models" / "demo.py").write_text(
                "from odoo import models\n"
                "\n"
                "class DemoCoverage(models.Model):\n"
                '    _name = "demo.coverage"\n'
                '    _description = "Demo Coverage"\n'
            )
            (module / "tests" / "__init__.py").write_text(
                "from . import test_demo\n"
            )
            (module / "tests" / "test_demo.py").write_text(
                "from odoo.addons.base.tests.common import BaseCommon\n"
                "\n"
                "class TestDemoCoverage(BaseCommon):\n"
                "    def test_create_demo_coverage(self):\n"
                "        self.assertTrue(True)\n"
                "\n"
                "    def test_read_demo_coverage(self):\n"
                "        self.assertTrue(True)\n"
                "\n"
                "    def test_write_demo_coverage(self):\n"
                "        self.assertTrue(True)\n"
                "\n"
                "    def test_unlink_demo_coverage(self):\n"
                "        self.assertTrue(True)\n"
            )
            result = subprocess.run(
                [sys.executable, str(CHECKER), str(module), "--json"],
                capture_output=True,
                text=True,
            )
            self.assertNotIn("Traceback", result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 0, payload)
            self.assertTrue(payload["test_classes"], payload)
            self.assertEqual(payload["test_classes"][0]["base"], "BaseCommon")
