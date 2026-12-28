import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class CLITests(unittest.TestCase):
    def run_profile(self, model, expected_code):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            result = subprocess.run([sys.executable, "-m", "tool_calling", "--model", model, "--repeats", "2",
                                     "--min-pass-rate", "0.9", "--output", str(path)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, expected_code, result.stderr)
            return json.loads(path.read_text())

    def test_stable_passes_gate(self):
        self.assertEqual(self.run_profile("stable", 0)["summary"]["passed"], 26)

    def test_faulty_fails_gate_and_preserves_report(self):
        self.assertEqual(self.run_profile("faulty", 1)["summary"]["passed"], 13)
