"""Tests for scripts/check_controllers.py."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_controllers.py"
SCAFFOLD = ROOT / "scripts" / "scaffold_module.py"


def run_checker(module_path, *extra):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(module_path), *extra],
        capture_output=True,
        text=True,
    )


def write_module(tmp, controller_source, filename="main.py"):
    root = Path(tmp) / "demo_ctrl"
    controllers = root / "controllers"
    controllers.mkdir(parents=True)
    (root / "__manifest__.py").write_text(
        "{'name': 'Demo Ctrl', 'version': '18.0.1.0.0', 'depends': ['base']}\n",
        encoding="utf-8",
    )
    (controllers / "__init__.py").write_text(
        "from . import main\n" if filename == "main.py" else f"from . import {filename[:-3]}\n",
        encoding="utf-8",
    )
    (controllers / filename).write_text(controller_source, encoding="utf-8")
    return root


class TestControllerChecker(unittest.TestCase):
    def test_help_exits_0(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--help"],
            capture_output=True,
            text=True,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("usage:", output.lower())

    def test_unknown_flag_exits_2(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--not-a-flag"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_scaffold_empty_controllers_pass(self):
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
            init_py = module / "controllers" / "__init__.py"
            self.assertTrue(init_py.is_file())
            self.assertEqual(
                [path.name for path in (module / "controllers").iterdir() if path.suffix == ".py"],
                ["__init__.py"],
            )

            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertEqual(payload["summary"]["warnings"], 0)

    def test_missing_auth_is_error(self):
        source = '''
from odoo import http

class Demo(http.Controller):
    @http.route("/demo/items", type="http")
    def items(self, **kwargs):
        return "ok"
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertFalse(payload["summary"]["success"])
            self.assertGreaterEqual(payload["summary"]["errors"], 1)
            messages = " ".join(item["message"] for item in payload["findings"])
            self.assertIn("auth", messages.lower())

    def test_json_public_without_csrf_is_error(self):
        source = '''
from odoo import http

class Demo(http.Controller):
    @http.route("/web/demo", type="json", auth="public")
    def demo(self, **kwargs):
        return {}
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            messages = " ".join(item["message"] for item in payload["findings"])
            self.assertIn("csrf", messages.lower())

    def test_jsonrpc_none_without_csrf_is_error(self):
        source = '''
from odoo import http

class Demo(http.Controller):
    @http.route("/my/hook", type="jsonrpc", auth="none")
    def hook(self, **kwargs):
        return {}
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            messages = " ".join(item["message"] for item in payload["findings"])
            self.assertIn("csrf", messages.lower())

    def test_json_public_with_csrf_declared_has_no_csrf_error(self):
        source = '''
from odoo import http

class Demo(http.Controller):
    @http.route("/web/demo", type="json", auth="public", csrf=False)
    def demo(self, **kwargs):
        return {}
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertEqual(payload["summary"]["warnings"], 0)

    def test_public_route_outside_web_or_my_is_warning(self):
        source = '''
from odoo import http

class Demo(http.Controller):
    @http.route("/demo/public", type="http", auth="public")
    def public_page(self, **kwargs):
        return "ok"
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertGreaterEqual(payload["summary"]["warnings"], 1)
            warning_findings = [
                item for item in payload["findings"] if item["severity"] == "WARNING"
            ]
            self.assertTrue(warning_findings)
            self.assertIn("public", warning_findings[0]["message"].lower())

    def test_none_auth_outside_web_or_my_is_warning(self):
        source = '''
from odoo import http

class Demo(http.Controller):
    @http.route("/demo/webhook", type="http", auth="none", csrf=False)
    def webhook(self, **kwargs):
        return "ok"
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertGreaterEqual(payload["summary"]["warnings"], 1)

    def test_public_web_and_my_routes_have_no_warning(self):
        source = '''
from odoo import http

class Demo(http.Controller):
    @http.route(["/web/demo", "/my/demo"], type="http", auth="public")
    def portal(self, **kwargs):
        return "ok"
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertEqual(payload["summary"]["warnings"], 0)

    def test_user_auth_route_passes(self):
        source = '''
from odoo import http

class Demo(http.Controller):
    @http.route("/demo/private", type="json", auth="user")
    def private(self, **kwargs):
        return {}
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertEqual(payload["summary"]["warnings"], 0)

    def test_http_public_without_csrf_is_not_csrf_error(self):
        source = '''
from odoo import http

class Demo(http.Controller):
    @http.route("/web/page", type="http", auth="public")
    def page(self, **kwargs):
        return "ok"
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertEqual(payload["summary"]["warnings"], 0)

    def test_positional_route_and_odoo_http_decorator(self):
        source = '''
import odoo.http

class Demo(odoo.http.Controller):
    @odoo.http.route("/demo/open", auth="none")
    def open_route(self, **kwargs):
        return "ok"
'''
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, source)
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertGreaterEqual(payload["summary"]["warnings"], 1)

    def test_missing_controllers_directory_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "no_ctrl"
            module.mkdir()
            (module / "__manifest__.py").write_text(
                "{'name': 'No Ctrl', 'version': '18.0.1.0.0'}\n",
                encoding="utf-8",
            )
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["summary"]["success"])

    def test_syntax_error_is_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, "def broken(:\n")
            result = run_checker(module, "--json")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertFalse(payload["summary"]["success"])
