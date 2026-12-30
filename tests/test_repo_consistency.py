import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestRecipePaths(unittest.TestCase):
    def test_every_recipe_path_exists(self):
        recipes = json.loads((ROOT / "references" / "error-recipes.json").read_text())
        missing = []
        for recipe in recipes["recipes"]:
            for key in ("guide", "template"):
                rel = recipe[key]
                if not (ROOT / rel).exists():
                    missing.append(rel)
        self.assertEqual(missing, [])

    def test_docs_do_not_claim_outdated_version_rules(self):
        frontend = (ROOT / "references" / "frontend-ui-rules.md").read_text()
        migrations = (ROOT / "references" / "migrations-and-versions.md").read_text()
        backend = (ROOT / "references" / "backend-rules.md").read_text()
        cheatsheet = (ROOT / "references" / "cheatsheet-agent.md").read_text()
        skill = (ROOT / "SKILL.md").read_text()
        self.assertNotIn("Starting from Odoo 16.0+", frontend)
        self.assertIn("Odoo 16.0", frontend)
        self.assertIn("Odoo 14.0", frontend)
        self.assertIn("attrs", frontend)
        self.assertIn("Odoo 19.0", migrations)
        self.assertNotIn("name_search()` is deprecated", migrations)
        self.assertNotIn("18.0 - 20.0), combine domains using `odoo.fields.Domain`", backend)
        self.assertIn("20.0", cheatsheet)
        self.assertNotIn("v16-19", skill)
        self.assertIn("ir.access.csv", skill)
        self.assertIn("ir.access.csv", cheatsheet)
        self.assertIn("ir.access.csv", backend)
        self.assertIn("github.com/OCA/oca-skills", skill)
        self.assertIn("github.com/odoo/odoo", skill)
        self.assertIn("odoo-git", skill)
        self.assertIn("odoo-stable-policy", skill)
        odoo_skills = (ROOT / "references" / "odoo-skills.md").read_text()
        for name in (
            "odoo-guidelines",
            "odoo-review",
            "odoo-security",
            "odoo-web-guidelines",
            "odoo-git",
            "odoo-stable-policy",
        ):
            self.assertIn(name, odoo_skills)
        self.assertIn("Command.create", backend)
        testing = (ROOT / "references" / "testing.md").read_text()
        self.assertIn("mock_datetime_and_now", testing)
        self.assertIn("invalidate_all", testing)
        self.assertIn("make_jsonrpc_request", testing)
        self.assertIn("role=\"img\"", frontend)
        self.assertIn("aria-hidden", frontend)

    def test_templates_cover_odoo_20(self):
        leftovers = []
        for path in (ROOT / "templates").rglob("*.tpl"):
            text = path.read_text()
            if "16.0–19.0" in text or "16.0-19.0" in text:
                leftovers.append(str(path.relative_to(ROOT)))
        self.assertEqual(leftovers, [])

    def test_tree_template_documents_odoo_16_attrs(self):
        text = (ROOT / "templates" / "views" / "tree_view_16_17.xml.tpl").read_text()
        self.assertIn("16.0", text)
        self.assertIn("14.0", text)
        self.assertIn("attrs=", text)
