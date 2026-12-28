import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WHEEL_140 = (
    "https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/"
    "v1.4.0/odoo_superskill-1.4.0-py3-none-any.whl"
)
WHEEL_131 = (
    "https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/"
    "v1.3.1/odoo_superskill-1.3.1-py3-none-any.whl"
)
GIT_INSTALL = "pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git"
README_COMMANDS = (
    "odoo-superskill audit",
    "odoo-superskill test",
    "odoo-superskill generate-tests",
    "odoo-superskill i18n-check",
)


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _version_fields():
    pyproject = _read("pyproject.toml")
    py_match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.MULTILINE)
    skill = _read("SKILL.md")
    skill_front = re.search(r"^version:\s*(\S+)\s*$", skill, re.MULTILINE)
    skill_body = re.search(r"Skill version:\s*\*\*([^*]+)\*\*", skill)
    readme = _read("README.md")
    readme_header = re.search(r"version\s+(\d+\.\d+\.\d+)", readme)
    readme_ships = re.search(r"Version\s+(\d+\.\d+\.\d+)\s+ships", readme)
    readme_cli = re.search(r"package metadata \(CLI\s+(\d+\.\d+\.\d+)\)", readme)
    init_py = _read("src/odoo_superskill/__init__.py")
    init_match = re.search(r'__version__\s*=\s*"([^"]+)"', init_py)
    return {
        "pyproject.toml": py_match.group(1) if py_match else None,
        "package.json": json.loads(_read("package.json")).get("version"),
        "SKILL.md:frontmatter": skill_front.group(1) if skill_front else None,
        "SKILL.md:body": skill_body.group(1) if skill_body else None,
        "skill-manifest.json": json.loads(_read("skill-manifest.json")).get("version"),
        "src/odoo_superskill/__init__.py": init_match.group(1) if init_match else None,
        "README.md:header": readme_header.group(1) if readme_header else None,
        "README.md:ships": readme_ships.group(1) if readme_ships else None,
        "README.md:cli": readme_cli.group(1) if readme_cli else None,
    }


class TestVersion140(unittest.TestCase):
    def test_six_metadata_files_declare_140(self):
        fields = _version_fields()
        for name, value in fields.items():
            self.assertEqual(value, "1.4.0", f"{name} version field is {value!r}")

    def test_six_metadata_version_fields_are_not_131(self):
        fields = _version_fields()
        leftovers = [name for name, value in fields.items() if value == "1.3.1"]
        self.assertEqual(leftovers, [], f"version fields still 1.3.1: {leftovers}")

    def test_public_docs_point_at_v140_wheel(self):
        for rel in ("README.md", "SKILL.md", "skill-manifest.json"):
            self.assertIn(WHEEL_140, _read(rel), rel)

    def test_public_docs_do_not_point_at_v131_wheel(self):
        for rel in ("README.md", "SKILL.md", "skill-manifest.json"):
            self.assertNotIn(WHEEL_131, _read(rel), rel)

    def test_public_docs_keep_git_install(self):
        for rel in ("README.md", "SKILL.md", "skill-manifest.json"):
            self.assertIn(GIT_INSTALL, _read(rel), rel)

    def test_readme_documents_140_cli_commands(self):
        readme = _read("README.md")
        for command in README_COMMANDS:
            self.assertIn(command, readme, command)
