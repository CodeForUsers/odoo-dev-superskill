import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class TestPortAddonDryRun(unittest.TestCase):
    def test_default_mode_does_not_invoke_real_port(self):
        with patch("subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "usage: oca-port"
            run.return_value.stderr = ""
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "port_addon", ROOT / "scripts" / "port_addon.py"
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            with patch.object(sys, "argv", [
                "port_addon.py",
                "--source", "origin/16.0",
                "--target", "origin/18.0",
                "--module", "demo_skill",
            ]):
                with self.assertRaises(SystemExit):
                    module.main()
            invoked = [" ".join(call.args[0]) for call in run.call_args_list if call.args]
            real_calls = [cmd for cmd in invoked if cmd.startswith("oca-port origin/")]
            self.assertEqual(real_calls, [])
