import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestAutofixXml(unittest.TestCase):
    def test_converts_view_mode_and_xpath(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "views.xml"
            xml.write_text(
                '<odoo>'
                '<record id="x" model="ir.ui.view">'
                '<field name="view_mode">tree,form</field>'
                '<xpath expr="//tree" position="inside"/>'
                '<field name="name" attrs="{\'invisible\': [(\'state\', \'=\', \'draft\')]}"/>'
                '</record></odoo>'
            )
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "autofix_xml.py"),
                 "--version", "18.0", tmp],
                check=True,
            )
            text = xml.read_text()
            self.assertIn("list,form", text)
            self.assertIn("//list", text)
            self.assertIn('invisible="state == \'draft\'"', text)