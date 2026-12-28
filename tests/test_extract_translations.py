"""Translation extractor: _(), self.env._(), XML string=, and POT header."""

import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRACTOR = ROOT / "scripts" / "extract_translations.py"
SCAFFOLD = ROOT / "scripts" / "scaffold_module.py"

UNLINK_20 = "Cannot delete record %(name)s in state %(state)s."
UNLINK_16 = "Cannot delete record '%s' in state '%s'."


def scaffold(version, output):
    subprocess.run(
        [
            sys.executable,
            str(SCAFFOLD),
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


def run_extract(module):
    return subprocess.run(
        [sys.executable, str(EXTRACTOR), str(module)],
        capture_output=True,
        text=True,
    )


def write_module(tmp, files, version="20.0.1.0.0"):
    module = Path(tmp) / "demo_i18n"
    module.mkdir()
    (module / "__init__.py").write_text("")
    if version is None:
        (module / "__manifest__.py").write_text(
            "{'name': 'Demo I18n', 'depends': ['base']}\n"
        )
    else:
        (module / "__manifest__.py").write_text(
            "{'name': 'Demo I18n', 'version': '%s', 'depends': ['base']}\n" % version
        )
    for rel_path, content in files.items():
        path = module / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return module


def pot_text(module):
    return (module / "i18n" / f"{module.name}.pot").read_text(encoding="utf-8")


class TestExtractTranslations(unittest.TestCase):
    def test_extracts_self_env_underscore(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                {
                    "models/demo.py": (
                        "from odoo import models\n"
                        "from odoo.exceptions import UserError\n"
                        "\n"
                        "class Demo(models.Model):\n"
                        "    _name = 'demo.i18n'\n"
                        "\n"
                        "    def ping(self):\n"
                        "        raise UserError(self.env._('Hello from env'))\n"
                    ),
                },
            )
            result = run_extract(module)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('msgid "Hello from env"', pot_text(module))

    def test_extracts_legacy_underscore(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                {
                    "models/demo.py": (
                        "from odoo import models, _\n"
                        "from odoo.exceptions import UserError\n"
                        "\n"
                        "class Demo(models.Model):\n"
                        "    _name = 'demo.i18n'\n"
                        "\n"
                        "    def ping(self):\n"
                        "        raise UserError(_('Hello from gettext'))\n"
                    ),
                },
                version="16.0.1.0.0",
            )
            result = run_extract(module)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('msgid "Hello from gettext"', pot_text(module))

    def test_scaffold_20_pot_contains_unlink_env_string(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold("20.0", tmp)
            result = run_extract(module)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f'msgid "{UNLINK_20}"', pot_text(module))

    def test_scaffold_16_pot_contains_unlink_underscore(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = scaffold("16.0", tmp)
            result = run_extract(module)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f'msgid "{UNLINK_16}"', pot_text(module))

    def test_extracts_xml_string_attributes(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(
                tmp,
                {
                    "views/demo.xml": (
                        '<?xml version="1.0" encoding="UTF-8"?>\n'
                        "<odoo>\n"
                        '    <list string="Demo Label"/>\n'
                        "</odoo>\n"
                    ),
                },
            )
            result = run_extract(module)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('msgid "Demo Label"', pot_text(module))

    def test_pot_header_uses_manifest_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, {}, version="20.0.1.0.0")
            result = run_extract(module)
            self.assertEqual(result.returncode, 0, result.stderr)
            header = pot_text(module)
            self.assertIn("Project-Id-Version: Odoo Server 20.0", header)
            self.assertNotIn("Odoo Server 17.0", header)

    def test_pot_header_does_not_invent_17_when_version_undetectable(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, {}, version=None)
            result = run_extract(module)
            self.assertEqual(result.returncode, 0, result.stderr)
            header = pot_text(module)
            self.assertNotIn("Odoo Server 17.0", header)
            self.assertNotIn("2026-07-02", header)

    def test_pot_header_uses_utc_execution_date(self):
        # Stable rule documented here: POT-Creation-Date uses the UTC calendar
        # day of the extraction run, formatted as YYYY-MM-DD 00:00+0000.
        utc_day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        expected = f"POT-Creation-Date: {utc_day} 00:00+0000"
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, {}, version="18.0.1.0.0")
            result = run_extract(module)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(expected, pot_text(module))
            self.assertNotIn("2026-07-02", pot_text(module))

    def test_hidden_parent_directory_still_extracts_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            hidden_parent = Path(tmp) / ".hidden_i18n_probe"
            hidden_parent.mkdir()
            module = write_module(
                hidden_parent,
                {
                    "models/demo.py": (
                        "from odoo import models, _\n"
                        "from odoo.exceptions import UserError\n"
                        "\n"
                        "class Demo(models.Model):\n"
                        "    _name = 'demo.i18n'\n"
                        "\n"
                        "    def ping(self):\n"
                        "        raise UserError(_('Hidden parent gettext'))\n"
                        "        raise UserError(self.env._('Hidden parent env'))\n"
                    ),
                },
            )
            result = run_extract(module)
            self.assertEqual(result.returncode, 0, result.stderr)
            pot = pot_text(module)
            self.assertIn('msgid "Hidden parent gettext"', pot)
            self.assertIn('msgid "Hidden parent env"', pot)
