"""odoo-superskill test: usage checks and argv forwarding without a real Odoo."""

import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_odoo_tests.py"
MISSING_BIN = "Error: odoo-bin is not installed"


def _cli_command():
    script = Path(sys.executable).resolve().parent / "odoo-superskill"
    if script.is_file():
        return [str(script)]
    return [sys.executable, "-m", "odoo_superskill"]


def write_module(tmp, name="demo_odoo_test"):
    module = Path(tmp) / name
    module.mkdir()
    (module / "__init__.py").write_text("")
    (module / "__manifest__.py").write_text(
        "{'name': 'Demo Odoo Test', 'version': '18.0.1.0.0', 'depends': ['base']}\n"
    )
    return module


def write_fake_odoo_bin(directory, record_path, exit_code=0):
    fake = Path(directory) / "fake-odoo-bin"
    fake.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "from pathlib import Path\n"
        f"Path({str(record_path)!r}).write_text(' '.join(sys.argv[1:]), encoding='utf-8')\n"
        f"sys.exit({int(exit_code)})\n",
        encoding="utf-8",
    )
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    return fake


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


class TestRunOdooTests(unittest.TestCase):
    def test_missing_database_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            result = run_script(str(module))
            output = result.stdout + result.stderr
            self.assertTrue(SCRIPT.is_file(), output)
            self.assertIn("--database", output)
            self.assertEqual(result.returncode, 2, output)

    def test_cli_missing_database_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            result = run_cli("test", str(module))
            output = result.stdout + result.stderr
            self.assertNotIn("invalid choice", output)
            self.assertIn("--database", output)
            self.assertEqual(result.returncode, 2, output)

    def test_missing_binary_exits_1_with_exact_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            missing = Path(tmp) / "no-such-odoo-bin"
            result = run_script(
                str(module),
                "--database",
                "testdb",
                "--odoo-bin",
                str(missing),
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            self.assertIn(MISSING_BIN, output)

    def test_cli_missing_binary_exits_1_with_exact_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            result = run_cli(
                "test",
                str(module),
                "--database",
                "testdb",
                "--odoo-bin",
                "definitely-missing-odoo-bin",
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)
            self.assertIn(MISSING_BIN, output)

    def test_fake_odoo_bin_receives_exact_argv(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, name="sale_custom")
            record = Path(tmp) / "argv.txt"
            fake = write_fake_odoo_bin(tmp, record)
            result = run_script(
                str(module),
                "--database",
                "testdb",
                "--odoo-bin",
                str(fake),
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertEqual(
                record.read_text(encoding="utf-8"),
                "-d testdb -i sale_custom --test-enable --stop-after-init --test-tags /sale_custom",
            )

    def test_cli_forwards_to_script_and_fake_bin(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, name="sale_custom")
            record = Path(tmp) / "argv.txt"
            fake = write_fake_odoo_bin(tmp, record)
            result = run_cli(
                "test",
                str(module),
                "--database",
                "testdb",
                "--odoo-bin",
                str(fake),
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertEqual(
                record.read_text(encoding="utf-8"),
                "-d testdb -i sale_custom --test-enable --stop-after-init --test-tags /sale_custom",
            )

    def test_forwards_odoo_bin_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp)
            record = Path(tmp) / "argv.txt"
            fake = write_fake_odoo_bin(tmp, record, exit_code=7)
            result = run_script(
                str(module),
                "--database",
                "testdb",
                "--odoo-bin",
                str(fake),
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 7, output)

    def test_path_without_manifest_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_script(tmp, "--database", "testdb", "--odoo-bin", "odoo-bin")
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, output)

    def test_default_path_is_current_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, name="cwd_module")
            record = Path(tmp) / "argv.txt"
            fake = write_fake_odoo_bin(tmp, record)
            result = run_script(
                "--database",
                "testdb",
                "--odoo-bin",
                str(fake),
                cwd=str(module),
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertEqual(
                record.read_text(encoding="utf-8"),
                "-d testdb -i cwd_module --test-enable --stop-after-init --test-tags /cwd_module",
            )

    def test_bare_odoo_bin_name_is_resolved_on_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = write_module(tmp, name="path_module")
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            record = Path(tmp) / "argv.txt"
            fake = write_fake_odoo_bin(bindir, record)
            fake.rename(bindir / "odoo-bin")
            env_path = str(bindir) + os.pathsep + os.environ.get("PATH", "")
            result = run_script(
                str(module),
                "--database",
                "testdb",
                env={"PATH": env_path},
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertEqual(
                record.read_text(encoding="utf-8"),
                "-d testdb -i path_module --test-enable --stop-after-init --test-tags /path_module",
            )

    def test_cli_root_help_lists_test_subcommand(self):
        result = run_cli("--help")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertRegex(output, r"(?m)^\s+test\s+")

    def test_cli_help_lists_test_flags(self):
        result = run_cli("test", "--help")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        for token in ("path", "--database", "--odoo-bin"):
            self.assertIn(token, output)

    def test_script_help_lists_test_flags(self):
        result = run_script("--help")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        for token in ("path", "--database", "--odoo-bin"):
            self.assertIn(token, output)


if __name__ == "__main__":
    unittest.main()
