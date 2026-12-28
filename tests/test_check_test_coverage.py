import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "coverage_sample"


class TestCoverageScript(unittest.TestCase):
    def test_transaction_case_does_not_crash(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "check_test_coverage.py"), str(FIXTURE)],
            capture_output=True,
            text=True,
        )
        self.assertNotIn("AttributeError", result.stderr)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
