"""Controller route checker: auth, CSRF on public JSON, and public prefixes."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_controllers.py"
SCAFFOLD = ROOT / "scripts" / "scaffold_module.py"


class TestCheckControllers(unittest.TestCase):
    def _write_module(
        self, tmp, controller_src, extra_files=None, filename="main.py", version="18.0"
    ):
        module = Path(tmp) / "demo_controllers"
        (module / "controllers").mkdir(parents=True)
        (module / "__init__.py").write_text("from . import controllers\n")
        (module / "__manifest__.py").write_text(
            "{'name': 'Demo Controllers', 'version': '%s.1.0.0', 'depends': ['base']}\n"
            % version
        )
        (module / "controllers" / "__init__.py").write_text("from . import main\n")
        (module / "controllers" / filename).write_text(controller_src)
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
        self.assertIn("controllers", payload)
        self.assertIn("summary", payload)
        return result, payload

    def _findings(self, payload, severity=None, needle=None, route=None):
        findings = payload["controllers"]
        if severity:
            findings = [item for item in findings if item["severity"] == severity]
        if needle:
            findings = [
                item
                for item in findings
                if needle.lower() in item["message"].lower()
            ]
        if route:
            findings = [item for item in findings if item.get("route") == route]
        return findings

    def test_missing_auth_is_error(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo', type='http')\n"
            "    def demo(self):\n"
            "        return 'ok'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="auth")
            self.assertTrue(errors, payload)
            self.assertEqual(errors[0].get("file"), "controllers/main.py")
            self.assertEqual(errors[0].get("route"), "/demo")
            self.assertEqual(result.returncode, 1)
            self.assertFalse(payload["summary"]["success"])
            self.assertGreaterEqual(payload["summary"]["errors"], 1)
            self.assertEqual(
                payload["summary"]["errors"],
                len(self._findings(payload, severity="ERROR")),
            )

    def test_public_json_without_csrf_is_error(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo/api', type='json', auth='public')\n"
            "    def api(self):\n"
            "        return {}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="csrf")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(payload["summary"]["success"])

    def test_public_http_outside_web_or_my_is_warning(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo/hook', type='http', auth='none', csrf=False)\n"
            "    def hook(self):\n"
            "        return 'ok'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            warnings = self._findings(payload, severity="WARNING", route="/demo/hook")
            self.assertTrue(warnings, payload)
            self.assertEqual(self._findings(payload, severity="ERROR"), [])
            self.assertEqual(result.returncode, 0)
            self.assertTrue(payload["summary"]["success"])
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertGreaterEqual(payload["summary"]["warnings"], 1)

    def test_public_routes_under_web_or_my_are_allowed(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/my/home', type='http', auth='public')\n"
            "    def portal(self):\n"
            "        return 'ok'\n\n"
            "    @http.route('/web/login', type='http', auth='none')\n"
            "    def login(self):\n"
            "        return 'ok'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            self.assertEqual(self._findings(payload, severity="WARNING"), [])
            self.assertEqual(self._findings(payload, severity="ERROR"), [])
            self.assertEqual(result.returncode, 0)
            self.assertTrue(payload["summary"]["success"])

    def test_scaffold_empty_controllers_passes(self):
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
            self.assertEqual(payload["summary"]["warnings"], 0)
            self.assertEqual(self._findings(payload, severity="ERROR"), [])
            self.assertEqual(self._findings(payload, severity="WARNING"), [])

    def test_jsonrpc_none_without_csrf_is_error(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo/rpc', type='jsonrpc', auth='none')\n"
            "    def rpc(self):\n"
            "        return {}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="csrf")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_declared_csrf_false_skips_json_csrf_error(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo/api', type='json', auth='public', csrf=False)\n"
            "    def api(self):\n"
            "        return {}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            self.assertEqual(self._findings(payload, severity="ERROR"), [])
            warnings = self._findings(payload, severity="WARNING", route="/demo/api")
            self.assertTrue(warnings, payload)
            self.assertEqual(result.returncode, 0)

    def test_website_prefix_is_not_treated_as_web(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/website/info', type='http', auth='public')\n"
            "    def info(self):\n"
            "        return 'ok'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            warnings = self._findings(payload, severity="WARNING", route="/website/info")
            self.assertTrue(warnings, payload)
            self.assertEqual(result.returncode, 0)

    def test_route_list_warns_when_any_path_is_outside_prefixes(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route(['/web/demo', '/demo/public'], type='http', auth='public')\n"
            "    def mixed(self):\n"
            "        return 'ok'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            warnings = self._findings(payload, severity="WARNING", route="/demo/public")
            self.assertTrue(warnings, payload)
            self.assertEqual(result.returncode, 0)

    def test_imported_route_and_odoo_http_route_are_detected(self):
        src = (
            "import odoo\n"
            "from odoo.http import route\n\n"
            "class DemoController:\n"
            "    @route('/demo/imported', type='http')\n"
            "    def imported(self):\n"
            "        return 'ok'\n\n"
            "    @odoo.http.route('/demo/qualified', type='http', auth='user')\n"
            "    def qualified(self):\n"
            "        return 'ok'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            errors = self._findings(
                payload, severity="ERROR", needle="auth", route="/demo/imported"
            )
            self.assertTrue(errors, payload)
            self.assertEqual(
                self._findings(payload, severity="ERROR", route="/demo/qualified"),
                [],
            )
            self.assertEqual(result.returncode, 1)

    def test_same_decorator_can_emit_error_and_warning(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo/open', type='json', auth='public')\n"
            "    def open_api(self):\n"
            "        return {}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            self.assertTrue(self._findings(payload, severity="ERROR", needle="csrf"))
            self.assertTrue(
                self._findings(payload, severity="WARNING", route="/demo/open")
            )
            self.assertEqual(result.returncode, 1)

    def test_malformed_python_warns_without_traceback(self):
        src = "class Broken(\n"
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            self.assertGreaterEqual(payload["summary"]["warnings"], 1)
            self.assertTrue(self._findings(payload, severity="WARNING"), payload)
            self.assertEqual(
                result.returncode, 0 if payload["summary"]["errors"] == 0 else 1
            )

    def test_routes_in_tests_directory_are_ignored(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo/ok', type='http', auth='user')\n"
            "    def ok(self):\n"
            "        return 'ok'\n"
        )
        ignored = (
            "from odoo import http\n\n"
            "class Ignored(http.Controller):\n"
            "    @http.route('/demo/ignored', type='http')\n"
            "    def ignored(self):\n"
            "        return 'nope'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp, src, extra_files={"tests/test_routes.py": ignored}
            )
            result, payload = self._json_report(module)
            self.assertEqual(self._findings(payload, severity="ERROR"), [])
            self.assertEqual(result.returncode, 0)

    def test_bare_route_decorator_without_path_is_not_missing_auth(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route()\n"
            "    def demo(self):\n"
            "        return 'ok'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="auth")
            self.assertFalse(errors, payload)
            self.assertEqual(result.returncode, 0)
            self.assertTrue(payload["summary"]["success"])

    def test_declared_route_without_auth_is_still_error(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo', type='http')\n"
            "    def demo(self):\n"
            "        return 'ok'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src)
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="auth")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_public_json2_without_csrf_is_error(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo/api2', type='json2', auth='public')\n"
            "    def api2(self):\n"
            "        return {}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src, version="20.0")
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="csrf")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_json_type_is_deprecated_on_19(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo/rpc', type='json', auth='user')\n"
            "    def rpc(self):\n"
            "        return {}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src, version="19.0")
            result, payload = self._json_report(module)
            warnings = self._findings(payload, severity="WARNING", needle="jsonrpc")
            self.assertTrue(warnings, payload)
            self.assertEqual(self._findings(payload, severity="ERROR"), [])
            self.assertEqual(result.returncode, 0)

    def test_bearer_without_scope_is_error_on_20(self):
        src = (
            "from odoo import http\n\n"
            "class DemoController(http.Controller):\n"
            "    @http.route('/demo/token', type='http', auth='bearer')\n"
            "    def token(self):\n"
            "        return 'ok'\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(tmp, src, version="20.0")
            result, payload = self._json_report(module)
            errors = self._findings(payload, severity="ERROR", needle="bearer_scope")
            self.assertTrue(errors, payload)
            self.assertEqual(result.returncode, 1)

    def test_unknown_flag_exits_with_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = self._write_module(
                tmp,
                "from odoo import http\n",
            )
            result = self._run_checker(module, "--not-a-real-flag")
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stdout + result.stderr)
