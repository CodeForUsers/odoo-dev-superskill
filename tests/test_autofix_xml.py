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

    def test_converts_implicit_and_domain(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "views.xml"
            xml.write_text(
                '<odoo>'
                '<field name="name" attrs="{\'invisible\': [(\'state\', \'=\', \'draft\'), (\'active\', \'=\', True)]}"/>'
                '</odoo>'
            )
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "autofix_xml.py"),
                 "--version", "18.0", tmp],
                check=True,
            )
            text = xml.read_text()
            self.assertIn(
                'invisible="state == \'draft\' and active == True"',
                text,
            )

    def test_converts_prefix_or_domain(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "views.xml"
            xml.write_text(
                '<odoo>'
                '<field name="name" attrs="{\'readonly\': [\'|\', (\'state\', \'=\', \'done\'), (\'state\', \'=\', \'cancel\')]}"/>'
                '</odoo>'
            )
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "autofix_xml.py"),
                 "--version", "18.0", tmp],
                check=True,
            )
            text = xml.read_text()
            self.assertIn(
                'readonly="state == \'done\' or state == \'cancel\'"',
                text,
            )
            self.assertNotIn('readonly="or ', text)

    def test_converts_xml_escaped_prefix_and_domain(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "views.xml"
            xml.write_text(
                '<odoo>'
                '<field name="name" attrs="{\'invisible\': [\'&amp;\', '
                '(\'state\', \'=\', \'draft\'), (\'active\', \'=\', True)]}"/>'
                '</odoo>'
            )
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "autofix_xml.py"),
                 "--version", "18.0", tmp],
                check=True,
            )
            text = xml.read_text()
            self.assertNotIn("&amp;", text)
            self.assertNotIn("invisible=\"['", text)
            self.assertIn(
                'invisible="state == \'draft\' and active == True"',
                text,
            )

    def test_unconvertible_escaped_domain_keeps_attrs(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "views.xml"
            original = (
                '<odoo>'
                '<field name="name" attrs="{\'invisible\': [\'&amp;\', '
                '(\'state\', \'=\', \'draft\'), not_a_domain]}"/>'
                '</odoo>'
            )
            xml.write_text(original)
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "autofix_xml.py"),
                 "--version", "18.0", tmp],
                check=True,
            )
            text = xml.read_text()
            self.assertIn("attrs=", text)
            self.assertNotIn('invisible="[', text)
            self.assertNotIn("invisible='[", text)