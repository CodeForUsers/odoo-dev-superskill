import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "detect_odoo_version.py"
FIXTURE = ROOT / "tests" / "fixtures" / "coverage_sample"


def run_detect(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
    )


class TestDetectOdooVersionJson(unittest.TestCase):
    def test_fixture_json_reports_version_16(self):
        result = run_detect("--json", str(FIXTURE))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload, {"version": "16.0"})
        self.assertEqual(result.stdout.strip(), json.dumps(payload))

    def test_empty_directory_json_reports_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_detect("--json", tmp)
        self.assertEqual(result.returncode, 1, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload, {"version": None})
        self.assertEqual(result.stdout.strip(), json.dumps(payload))

    def test_help_still_works(self):
        result = run_detect("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage:", (result.stdout + result.stderr).lower())

    def test_human_output_without_json_is_unchanged(self):
        result = run_detect(str(FIXTURE))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Detected Odoo version: 16.0", result.stdout)
        with self.assertRaises(json.JSONDecodeError):
            json.loads(result.stdout)
