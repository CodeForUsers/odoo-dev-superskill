"""odoo-superskill generate-tests: create missing model test files."""

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "generate_tests.py"
COVERAGE = ROOT / "scripts" / "check_test_coverage.py"

CREATE_RE = re.compile(r"test_\w*create\w*", re.IGNORECASE)
READ_RE = re.compile(r"test_\w*read\w*|test_\w*get\w*|test_\w*search\w*", re.IGNORECASE)
WRITE_RE = re.compile(r"test_\w*write\w*|test_\w*update\w*", re.IGNORECASE)
UNLINK_RE = re.compile(r"test_\w*unlink\w*|test_\w*delete\w*", re.IGNORECASE)
COMPUTE_RE = re.compile(r"test_\w*comput\w*|test_\w*calc\w*", re.IGNORECASE)
CONSTRAINT_RE = re.compile(
    r"test_\w*constrain\w*|test_\w*valid\w*|test_\w*check\w*",
    re.IGNORECASE,
)
CRUD_WARNING_RE = re.compile(
    r"No test found for '(create|read|write|unlink)'",
)


def _cli_command():
    script = Path(sys.executable).resolve().parent / "odoo-superskill"
    if script.is_file():
        return [str(script)]
    return [sys.executable, "-m", "odoo_superskill"]


def run_script(*args, cwd=None, env=None):
    command_env = os.environ.copy()
    if env:
        command_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=cwd,
        env=command_env,
    )


def run_cli(*args, cwd=None, env=None):
    command_env = os.environ.copy()
    command_env.pop("ODOO_SUPERSKILL_HOME", None)
    if env:
        command_env.update(env)
    return subprocess.run(
        [*_cli_command(), *args],
        capture_output=True,
        text=True,
        cwd=cwd,
        env=command_env,
    )


def write_module(tmp, name="demo_skill", model_source=None, with_models_dir=True):
    module = Path(tmp) / name
    module.mkdir()
    (module / "__init__.py").write_text("")
    (module / "__manifest__.py").write_text(
        "{'name': 'Demo Skill', 'version': '18.0.1.0.0', 'depends': ['base']}\n"
    )
    source = model_source or (
        "from odoo import fields, models\n"
        "\n"
        "class DemoSkillRecord(models.Model):\n"
        '    _name = "demo.skill.record"\n'
        '    _description = "Demo Skill Record"\n'
        "    name = fields.Char(required=True)\n"
    )
    if with_models_dir:
        (module / "models").mkdir()
        (module / "models" / "__init__.py").write_text("from . import demo\n")
        (module / "models" / "demo.py").write_text(source)
    else:
        (module / "demo.py").write_text(source)
    return module


def generated_test_methods(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    methods = []
    bases = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for base in node.bases:
                if isinstance(base, ast.Name):
                    bases.append(base.id)
                elif isinstance(base, ast.Attribute):
                    bases.append(base.attr)
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                    methods.append(item.name)
    return bases, methods


def create_call_keys(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    keys = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr == "create" and node.args:
            arg = node.args[0]
            if isinstance(arg, ast.Dict):
                for key in arg.keys:
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        keys.add(key.value)
    return keys


class TestGenerateTests(unittest.TestCase):
    def test_script_and_cli_help_list_path_and_dry_run(self):
        self.assertTrue(SCRIPT.is_file(), f"missing {SCRIPT}")
        script_help = run_script("--help")
        script_output = script_help.stdout + script_help.stderr
        self.assertEqual(script_help.returncode, 0, script_output)
        for token in ("path", "--dry-run"):
            self.assertIn(token, script_output)

        root_help = run_cli("--help")
        root_output = root_help.stdout + root_help.stderr
        self.assertEqual(root_help.returncode, 0, root_output)
        self.assertIn("generate-tests", root_output)

        cli_help = run_cli("generate-tests", "--help")
        cli_output = cli_help.stdout + cli_help.stderr
        self.assertEqual(cli_help.returncode, 0, cli_output)
        self.assertNotIn("invalid choice", cli_output)
        for token in ("path", "--dry-run"):
            self.assertIn(token, cli_output)

    def test_path_without_manifest_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_script(tmp)
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            self.assertFalse((Path(tmp) / "tests").exists())

    def test_cli_path_without_manifest_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("generate-tests", tmp)
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)

    def test_default_path_is_current_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            result = run_script(cwd=str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertTrue((module / "tests" / "test_demo_skill_record.py").is_file())

    def test_dry_run_prints_paths_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            result = run_script(str(module), "--dry-run")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertIn("tests/test_demo_skill_record.py", output.replace("\\", "/"))
            self.assertFalse((module / "tests").exists())

    def test_generates_named_file_crud_methods_and_init(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)

            test_file = module / "tests" / "test_demo_skill_record.py"
            self.assertTrue(test_file.is_file(), output)
            self.assertFalse((module / "tests" / "test_demo.skill.record.py").exists())
            init_text = (module / "tests" / "__init__.py").read_text(encoding="utf-8")
            self.assertIn("from . import test_demo_skill_record", init_text)

            bases, methods = generated_test_methods(test_file)
            self.assertIn("TransactionCase", bases)

    def test_odoo_20_generates_base_common(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            (module / "__manifest__.py").write_text(
                "{'name': 'Demo Skill', 'version': '20.0.1.0.0', 'depends': ['base']}\n"
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            test_file = module / "tests" / "test_demo_skill_record.py"
            bases, methods = generated_test_methods(test_file)
            self.assertIn("BaseCommon", bases)
            self.assertIn(
                "odoo.addons.base.tests.common",
                test_file.read_text(encoding="utf-8"),
            )
            self.assertGreaterEqual(len(methods), 3, methods)
            self.assertGreaterEqual(len(methods), 3, methods)
            joined = " ".join(methods)
            self.assertRegex(joined, CREATE_RE)
            self.assertRegex(joined, READ_RE)
            self.assertRegex(joined, WRITE_RE)
            self.assertRegex(joined, UNLINK_RE)
            self.assertIn('"name"', test_file.read_text(encoding="utf-8"))
            self.assertIn('"Test"', test_file.read_text(encoding="utf-8"))

    def test_cli_forwards_and_generates(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            result = run_cli("generate-tests", str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertTrue((module / "tests" / "test_demo_skill_record.py").is_file())

    def test_coverage_passes_without_crud_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            generated = run_script(str(module))
            self.assertEqual(generated.returncode, 0, generated.stdout + generated.stderr)
            coverage = subprocess.run(
                [sys.executable, str(COVERAGE), str(module)],
                capture_output=True,
                text=True,
            )
            output = coverage.stdout + coverage.stderr
            self.assertEqual(coverage.returncode, 0, output)
            self.assertIsNone(CRUD_WARNING_RE.search(output), output)

    def test_second_run_leaves_existing_files_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            first = run_script(str(module))
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            test_file = module / "tests" / "test_demo_skill_record.py"
            init_file = module / "tests" / "__init__.py"
            original_test = test_file.read_bytes()
            original_init = init_file.read_bytes()

            second = run_script(str(module))
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertEqual(test_file.read_bytes(), original_test)
            self.assertEqual(init_file.read_bytes(), original_init)

    def test_never_modifies_existing_test_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            tests_dir = module / "tests"
            tests_dir.mkdir()
            existing = tests_dir / "test_demo_skill_record.py"
            existing.write_text("# keep me\n", encoding="utf-8")
            (tests_dir / "__init__.py").write_text(
                "from . import test_other\n",
                encoding="utf-8",
            )
            result = run_script(str(module))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(existing.read_text(encoding="utf-8"), "# keep me\n")
            init_text = (tests_dir / "__init__.py").read_text(encoding="utf-8")
            self.assertIn("from . import test_other", init_text)
            self.assertNotIn("from . import test_demo_skill_record", init_text)

    def test_appends_missing_import_when_creating_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            tests_dir = module / "tests"
            tests_dir.mkdir()
            (tests_dir / "__init__.py").write_text(
                "from . import test_other\n",
                encoding="utf-8",
            )
            result = run_script(str(module))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            init_text = (tests_dir / "__init__.py").read_text(encoding="utf-8")
            self.assertIn("from . import test_other", init_text)
            self.assertIn("from . import test_demo_skill_record", init_text)

    def test_discovers_models_at_module_root_when_models_dir_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, with_models_dir=False)
            (module / "__hidden.py").write_text(
                "from odoo import models\n"
                "class Hidden(models.Model):\n"
                '    _name = "hidden.model"\n'
            )
            result = run_script(str(module))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((module / "tests" / "test_demo_skill_record.py").is_file())
            self.assertFalse((module / "tests" / "test_hidden_model.py").exists())

    def test_compute_and_constraint_methods_when_model_needs_them(self):
        source = (
            "from odoo import api, fields, models\n"
            "\n"
            "class DemoSkillRecord(models.Model):\n"
            '    _name = "demo.skill.record"\n'
            '    _description = "Demo Skill Record"\n'
            "    name = fields.Char(required=True)\n"
            "    amount = fields.Integer(required=True)\n"
            "    active = fields.Boolean(required=True)\n"
            "    rate = fields.Float(required=True)\n"
            '    note = fields.Text(required=True)\n'
            '    partner_id = fields.Many2one("res.partner", required=True)\n'
            '    display = fields.Char(compute="_compute_display")\n'
            "\n"
            "    @api.depends('name')\n"
            "    def _compute_display(self):\n"
            "        for rec in self:\n"
            "            rec.display = rec.name\n"
            "\n"
            "    @api.constrains('amount')\n"
            "    def _check_amount(self):\n"
            "        return\n"
            "\n"
            "    _sql_constraints = [\n"
            "        ('name_uniq', 'unique(name)', 'Name must be unique'),\n"
            "    ]\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, model_source=source)
            result = run_script(str(module))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            test_file = module / "tests" / "test_demo_skill_record.py"
            _bases, methods = generated_test_methods(test_file)
            joined = " ".join(methods)
            self.assertRegex(joined, COMPUTE_RE)
            self.assertRegex(joined, CONSTRAINT_RE)
            keys = create_call_keys(test_file)
            self.assertEqual(
                keys,
                {"name", "amount", "active", "rate", "note"},
            )
            text = test_file.read_text(encoding="utf-8")
            self.assertIn('"Test"', text)
            self.assertIn("1", text)
            self.assertIn("True", text)
            self.assertIn("1.0", text)
            self.assertNotIn("partner_id", keys)

    def test_constraint_from_models_constraint_and_unique_index(self):
        source = (
            "from odoo import fields, models\n"
            "\n"
            "class DemoSkillRecord(models.Model):\n"
            '    _name = "demo.skill.record"\n'
            '    _description = "Demo Skill Record"\n'
            "    name = fields.Char()\n"
            "    _name_uniq = models.Constraint('unique(name)', 'unique name')\n"
            "    _name_idx = models.UniqueIndex('(name)')\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, model_source=source)
            result = run_script(str(module))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            _bases, methods = generated_test_methods(
                module / "tests" / "test_demo_skill_record.py"
            )
            self.assertRegex(" ".join(methods), CONSTRAINT_RE)

    def test_prefix_import_does_not_hide_sale_order_import(self):
        source = (
            "from odoo import fields, models\n"
            "\n"
            "class SaleOrder(models.Model):\n"
            '    _name = "sale.order"\n'
            '    _description = "Sale Order"\n'
            "    name = fields.Char(required=True)\n"
            "\n"
            "class SaleOrderLine(models.Model):\n"
            '    _name = "sale.order.line"\n'
            '    _description = "Sale Order Line"\n'
            "    name = fields.Char(required=True)\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, name="sale_custom", model_source=source)
            tests_dir = module / "tests"
            tests_dir.mkdir()
            existing_line = tests_dir / "test_sale_order_line.py"
            existing_line.write_text("# keep line tests\n", encoding="utf-8")
            (tests_dir / "__init__.py").write_text(
                "from . import test_sale_order_line\n",
                encoding="utf-8",
            )

            dry = run_script(str(module), "--dry-run")
            dry_output = (dry.stdout + dry.stderr).replace("\\", "/")
            self.assertEqual(dry.returncode, 0, dry_output)
            self.assertIn("tests/test_sale_order.py", dry_output)
            self.assertIn("tests/__init__.py", dry_output)
            self.assertFalse((tests_dir / "test_sale_order.py").exists())
            self.assertEqual(
                (tests_dir / "__init__.py").read_text(encoding="utf-8"),
                "from . import test_sale_order_line\n",
            )

            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertTrue((tests_dir / "test_sale_order.py").is_file(), output)
            self.assertEqual(
                existing_line.read_text(encoding="utf-8"),
                "# keep line tests\n",
            )
            init_lines = [
                line.strip()
                for line in (tests_dir / "__init__.py").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertIn("from . import test_sale_order_line", init_lines)
            self.assertIn("from . import test_sale_order", init_lines)

    def test_creates_missing_init_when_generated_files_already_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            tests_dir = module / "tests"
            tests_dir.mkdir()
            existing = tests_dir / "test_demo_skill_record.py"
            existing.write_text("# keep existing generated tests\n", encoding="utf-8")

            dry = run_script(str(module), "--dry-run")
            dry_output = (dry.stdout + dry.stderr).replace("\\", "/")
            self.assertEqual(dry.returncode, 0, dry_output)
            self.assertIn("tests/__init__.py", dry_output)
            self.assertFalse((tests_dir / "__init__.py").exists())
            self.assertEqual(
                existing.read_text(encoding="utf-8"),
                "# keep existing generated tests\n",
            )

            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertEqual(
                existing.read_text(encoding="utf-8"),
                "# keep existing generated tests\n",
            )
            init_path = tests_dir / "__init__.py"
            self.assertTrue(init_path.is_file(), output)
            init_lines = [
                line.strip()
                for line in init_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(init_lines, ["from . import test_demo_skill_record"])

    def test_docs_and_manifest_list_generate_tests(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("odoo-superskill generate-tests", skill)
        self.assertIn("scripts/generate_tests.py", skill)
        manifest = json.loads((ROOT / "skill-manifest.json").read_text(encoding="utf-8"))
        command = manifest["cli"]["commands"]["generate-tests"]
        self.assertEqual(command["command"], "odoo-superskill generate-tests")
        self.assertEqual(command["fallback"], "scripts/generate_tests.py")
        self.assertIn("path", command["args"])
        self.assertIn("--dry-run", command["args"])
        scripts = manifest["automation_scripts"]
        generate = next(
            item for item in scripts.values() if item.get("path") == "scripts/generate_tests.py"
        )
        self.assertEqual(generate["cli"], "odoo-superskill generate-tests")
        self.assertEqual(generate["path"], "scripts/generate_tests.py")


if __name__ == "__main__":
    unittest.main()
