"""GitHub Actions workflows for CI and wheel release."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / ".github" / "workflows" / "ci.yml"
RELEASE = ROOT / ".github" / "workflows" / "release.yml"
ACTION = ROOT / ".github" / "actions" / "odoo-superskill-check" / "action.yml"
TEMPLATE = ROOT / "templates" / "infra" / "github_actions_test.yml.tpl"
README = ROOT / "README.md"

AUDIT_SMOKE = "odoo-superskill audit /tmp/scaffold20/demo_skill --json"
GIT_INSTALL = "pipx install git+https://github.com/CodeForUsers/odoo-dev-superskill.git"
ACTION_REF = (
    "CodeForUsers/odoo-dev-superskill/.github/actions/odoo-superskill-check@main"
)
WHEEL_145 = (
    "https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/"
    "v1.4.5/odoo_superskill-1.4.5-py3-none-any.whl"
)
WHEEL_140 = (
    "https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/"
    "v1.4.0/odoo_superskill-1.4.0-py3-none-any.whl"
)
WHEEL_131 = (
    "https://github.com/CodeForUsers/odoo-dev-superskill/releases/download/"
    "v1.3.1/odoo_superskill-1.3.1-py3-none-any.whl"
)


class TestWorkflows(unittest.TestCase):
    def test_ci_uses_current_action_pins_and_node_24(self):
        text = CI.read_text()
        self.assertIn("actions/checkout@v5", text)
        self.assertIn("actions/setup-python@v6", text)
        self.assertIn("actions/setup-node@v5", text)
        self.assertRegex(text, r'node-version:\s*["\']?24["\']?')

    def test_ci_drops_old_action_pins_and_node_20(self):
        text = CI.read_text()
        self.assertNotIn("actions/checkout@v4", text)
        self.assertNotIn("actions/setup-python@v5", text)
        self.assertNotIn("actions/setup-node@v4", text)
        self.assertNotRegex(text, r'node-version:\s*["\']?20["\']?')

    def test_ci_includes_exact_audit_smoke_command(self):
        text = CI.read_text()
        self.assertIn(AUDIT_SMOKE, text)

    def test_release_workflow_builds_and_publishes_wheel_on_version_tags(self):
        self.assertTrue(RELEASE.is_file(), "release.yml is missing")
        text = RELEASE.read_text()
        self.assertRegex(
            text,
            r"""tags:\s*(?:\[\s*)?(?:\n\s*-\s*)?["']?v\*["']?""",
        )
        self.assertIn("python3 -m build", text)
        self.assertIn("softprops/action-gh-release@v2", text)
        self.assertIn("dist/*.whl", text)
        self.assertIn("dist/*.tar.gz", text)


class TestOdooSuperskillCheckAction(unittest.TestCase):
    def test_action_yml_exists(self):
        self.assertTrue(ACTION.is_file(), "action.yml is missing")

    def test_action_declares_required_inputs(self):
        self.assertTrue(ACTION.is_file(), "action.yml is missing")
        text = ACTION.read_text()
        self.assertIn("module-path:", text)
        self.assertIn("odoo-version:", text)
        self.assertRegex(
            text,
            r"module-path:[\s\S]*?required:\s*true",
        )
        self.assertRegex(
            text,
            r"odoo-version:[\s\S]*?required:\s*true",
        )

    def test_action_installs_cli_from_git_until_140(self):
        self.assertTrue(ACTION.is_file(), "action.yml is missing")
        text = ACTION.read_text()
        self.assertIn(GIT_INSTALL, text)
        self.assertIn("pipx", text)
        self.assertRegex(text, r"GITHUB_PATH|PATH")

    def test_action_sets_private_pipx_dirs_and_path(self):
        self.assertTrue(ACTION.is_file(), "action.yml is missing")
        text = ACTION.read_text()
        self.assertIn("PIPX_HOME", text)
        self.assertIn("PIPX_BIN_DIR", text)
        self.assertIn("PIPX_MAN_DIR", text)
        self.assertIn("RUNNER_TEMP", text)
        self.assertIn("GITHUB_ENV", text)
        self.assertRegex(text, r"mktemp")
        self.assertRegex(
            text,
            r'echo ["\']?\$\{?(?:PIPX_BIN_DIR|pipx_bin(?:_dir)?)\}?["\']?\s*>>\s*["\']?\$\{?GITHUB_PATH\}?',
        )
        self.assertNotIn("/opt/pipx", text)

    def test_action_installs_pipx_only_when_missing(self):
        self.assertTrue(ACTION.is_file(), "action.yml is missing")
        text = ACTION.read_text()
        self.assertRegex(text, r"command -v pipx")
        self.assertIn("python3 -m pip install --user pipx", text)

    def test_action_runs_check_and_audit_with_inputs(self):
        self.assertTrue(ACTION.is_file(), "action.yml is missing")
        text = ACTION.read_text()
        self.assertIn("odoo-superskill check", text)
        self.assertIn("odoo-superskill audit", text)
        self.assertIn("--json", text)
        self.assertIn("${{ inputs.module-path }}", text)
        self.assertIn("${{ inputs.odoo-version }}", text)
        self.assertNotIn("/tmp/scaffold20/demo_skill", text)

    def test_module_workflow_template_calls_action_and_keeps_odoo_tests(self):
        text = TEMPLATE.read_text()
        self.assertIn(ACTION_REF, text)
        self.assertIn("module-path:", text)
        self.assertIn("odoo-version:", text)
        self.assertIn("odoo -i module --test-enable --stop-after-init", text)

    def test_readme_documents_action_and_public_145_install(self):
        text = README.read_text()
        self.assertIn("odoo-superskill-check", text)
        self.assertIn("module-path", text)
        self.assertIn("odoo-version", text)
        self.assertIn(GIT_INSTALL, text)
        self.assertIn(WHEEL_145, text)
        self.assertNotIn(WHEEL_140, text)
        self.assertNotIn(WHEEL_131, text)
        self.assertIn(
            "pipx install https://github.com/CodeForUsers/odoo-dev-superskill/"
            "releases/download/v1.4.5/odoo_superskill-1.4.5-py3-none-any.whl",
            text,
        )
