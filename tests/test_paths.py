import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from odoo_superskill.paths import data_root


REQUIRED_RELATIVE_PATHS = (
    Path("scripts") / "scaffold_module.py",
    Path("templates"),
    Path("references"),
    Path("SKILL.md"),
)


class TestDataRoot(unittest.TestCase):
    def setUp(self):
        self._previous_home = os.environ.get("ODOO_SUPERSKILL_HOME")
        os.environ.pop("ODOO_SUPERSKILL_HOME", None)

    def tearDown(self):
        if self._previous_home is None:
            os.environ.pop("ODOO_SUPERSKILL_HOME", None)
        else:
            os.environ["ODOO_SUPERSKILL_HOME"] = self._previous_home

    def test_data_root_returns_directory_with_required_skill_paths(self):
        root = data_root()
        self.assertIsInstance(root, Path)
        self.assertTrue(root.is_dir(), f"data_root() is not a directory: {root}")
        self.assertTrue((root / "scripts" / "scaffold_module.py").is_file())
        self.assertTrue((root / "templates").is_dir())
        self.assertTrue((root / "references").is_dir())
        self.assertTrue((root / "SKILL.md").is_file())

    def test_data_root_points_at_repository_when_developing_from_clone(self):
        root = data_root().resolve()
        self.assertEqual(root, ROOT.resolve())
        for relative in REQUIRED_RELATIVE_PATHS:
            self.assertTrue((root / relative).exists(), f"missing {relative}")

    def test_env_home_is_used_when_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "scripts").mkdir()
            (home / "scripts" / "scaffold_module.py").write_text("# stub\n", encoding="utf-8")
            (home / "templates").mkdir()
            (home / "references").mkdir()
            (home / "SKILL.md").write_text("# stub\n", encoding="utf-8")
            os.environ["ODOO_SUPERSKILL_HOME"] = str(home)
            root = data_root().resolve()
            self.assertEqual(root, home.resolve())
            self.assertTrue((root / "scripts" / "scaffold_module.py").is_file())
            self.assertTrue((root / "templates").is_dir())
            self.assertTrue((root / "references").is_dir())
            self.assertTrue((root / "SKILL.md").is_file())

    def test_invalid_env_home_falls_through_to_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["ODOO_SUPERSKILL_HOME"] = tmp
            root = data_root().resolve()
            self.assertEqual(root, ROOT.resolve())
            self.assertTrue((root / "scripts" / "scaffold_module.py").is_file())
            self.assertTrue((root / "templates").is_dir())
            self.assertTrue((root / "references").is_dir())
            self.assertTrue((root / "SKILL.md").is_file())
