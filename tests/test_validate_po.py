"""odoo-superskill i18n-check: validate module PO/POT files."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_po.py"

HEADER_PO = (
    'msgid ""\n'
    'msgstr ""\n'
    '"Content-Type: text/plain; charset=UTF-8\\n"\n'
    "\n"
)

PAIRED_PO = (
    HEADER_PO
    + 'msgid "Hello"\n'
    + 'msgstr "Hola"\n'
)

PAIRED_POT = (
    HEADER_PO
    + 'msgid "Hello"\n'
    + 'msgstr ""\n'
)

TRANSLATION_MODEL = (
    "from odoo import models\n"
    "\n"
    "class Demo(models.Model):\n"
    "    _name = 'demo.i18n.check'\n"
    "\n"
    "    def ping(self):\n"
    "        return _('Hello')\n"
)

ENV_TRANSLATION_MODEL = (
    "from odoo import models\n"
    "\n"
    "class Demo(models.Model):\n"
    "    _name = 'demo.i18n.check'\n"
    "\n"
    "    def ping(self):\n"
    "        return self.env._('Hello')\n"
)

BARE_ENV_TRANSLATION_MODEL = (
    "from odoo import models\n"
    "\n"
    "class Demo(models.Model):\n"
    "    _name = 'demo.i18n.check'\n"
    "\n"
    "    def ping(self):\n"
    "        env = self.env\n"
    "        return env._('Hello')\n"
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


def write_module(tmp, name="demo_i18n_check", files=None):
    module = Path(tmp) / name
    module.mkdir()
    (module / "__init__.py").write_text("")
    (module / "__manifest__.py").write_text(
        "{'name': 'Demo I18n Check', 'version': '18.0.1.0.0', 'depends': ['base']}\n"
    )
    for rel_path, content in (files or {}).items():
        path = module / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return module


class TestValidatePo(unittest.TestCase):
    def test_script_and_cli_help_list_path(self):
        self.assertTrue(SCRIPT.is_file(), f"missing {SCRIPT}")
        script_help = run_script("--help")
        script_output = script_help.stdout + script_help.stderr
        self.assertEqual(script_help.returncode, 0, script_output)
        self.assertIn("path", script_output)

        root_help = run_cli("--help")
        root_output = root_help.stdout + root_help.stderr
        self.assertEqual(root_help.returncode, 0, root_output)
        self.assertIn("i18n-check", root_output)

        cli_help = run_cli("i18n-check", "--help")
        cli_output = cli_help.stdout + cli_help.stderr
        self.assertEqual(cli_help.returncode, 0, cli_output)
        self.assertNotIn("invalid choice", cli_output)
        self.assertIn("path", cli_output)

    def test_path_without_manifest_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_script(tmp)
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)

    def test_cli_path_without_manifest_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("i18n-check", tmp)
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)

    def test_unpaired_msgid_without_msgstr_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={
                    "i18n/demo_i18n_check.pot": PAIRED_POT,
                    "i18n/es.po": (
                        HEADER_PO
                        + 'msgid "Hello"\n'
                        + 'msgid "World"\n'
                        + 'msgstr "Mundo"\n'
                    ),
                },
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            self.assertIn("ERROR", output)
            self.assertIn("es.po", output)

    def test_unpaired_msgid_at_eof_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={
                    "i18n/demo_i18n_check.pot": (
                        HEADER_PO + 'msgid "Hello"\n'
                    ),
                },
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            self.assertIn("ERROR", output)
            self.assertIn("demo_i18n_check.pot", output)

    def test_continued_quoted_strings_are_paired(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={
                    "i18n/demo_i18n_check.pot": (
                        HEADER_PO
                        + 'msgid ""\n'
                        + '"Hello "\n'
                        + '"world"\n'
                        + 'msgstr ""\n'
                    ),
                    "i18n/es.po": (
                        HEADER_PO
                        + 'msgid ""\n'
                        + '"Hello "\n'
                        + '"world"\n'
                        + 'msgstr ""\n'
                        + '"Hola "\n'
                        + '"mundo"\n'
                    ),
                },
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertNotIn("ERROR", output)

    def test_missing_pot_with_underscore_call_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={"models/demo.py": TRANSLATION_MODEL},
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            self.assertIn("ERROR", output)
            self.assertIn("demo_i18n_check.pot", output)

    def test_missing_pot_with_self_env_underscore_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={"models/demo.py": ENV_TRANSLATION_MODEL},
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            self.assertIn("ERROR", output)
            self.assertIn("demo_i18n_check.pot", output)

    def test_missing_pot_with_env_underscore_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={"models/demo.py": BARE_ENV_TRANSLATION_MODEL},
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            self.assertIn("ERROR", output)
            self.assertIn("demo_i18n_check.pot", output)

    def test_missing_pot_without_translation_calls_exits_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={
                    "models/demo.py": (
                        "from odoo import models\n"
                        "\n"
                        "class Demo(models.Model):\n"
                        "    _name = 'demo.i18n.check'\n"
                    ),
                },
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertNotIn("ERROR", output)

    def test_empty_non_header_msgstr_in_language_po_warns_and_exits_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={
                    "i18n/demo_i18n_check.pot": PAIRED_POT,
                    "i18n/es.po": (
                        HEADER_PO
                        + 'msgid "Hello"\n'
                        + 'msgstr ""\n'
                    ),
                },
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertIn("WARNING", output)
            self.assertIn("es.po", output)
            self.assertNotIn("ERROR", output)

    def test_empty_msgstr_in_pot_is_not_a_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={"i18n/demo_i18n_check.pot": PAIRED_POT},
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertNotIn("WARNING", output)
            self.assertNotIn("ERROR", output)

    def test_valid_paired_po_and_existing_pot_exits_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={
                    "models/demo.py": TRANSLATION_MODEL,
                    "i18n/demo_i18n_check.pot": PAIRED_POT,
                    "i18n/es.po": PAIRED_PO,
                },
            )
            result = run_cli("i18n-check", str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertNotIn("ERROR", output)
            self.assertNotIn("WARNING", output)

    def test_default_path_is_current_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={
                    "i18n/demo_i18n_check.pot": PAIRED_POT,
                    "i18n/es.po": PAIRED_PO,
                },
            )
            result = run_script(cwd=str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)

    def test_ignores_po_files_outside_i18n(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                files={
                    "i18n/demo_i18n_check.pot": PAIRED_POT,
                    "i18n/es.po": PAIRED_PO,
                    "other/broken.po": 'msgid "Hello"\n',
                },
            )
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertNotIn("broken.po", output)

    def test_docs_and_manifest_list_i18n_check(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("odoo-superskill i18n-check", skill)
        self.assertIn("scripts/validate_po.py", skill)
        manifest = json.loads((ROOT / "skill-manifest.json").read_text(encoding="utf-8"))
        command = manifest["cli"]["commands"]["i18n-check"]
        self.assertEqual(command["command"], "odoo-superskill i18n-check")
        self.assertEqual(command["fallback"], "scripts/validate_po.py")
        self.assertIn("path", command["args"])
        scripts = manifest["automation_scripts"]
        validate = next(
            item for item in scripts.values() if item.get("path") == "scripts/validate_po.py"
        )
        self.assertEqual(validate["cli"], "odoo-superskill i18n-check")
        self.assertEqual(validate["path"], "scripts/validate_po.py")


if __name__ == "__main__":
    unittest.main()
