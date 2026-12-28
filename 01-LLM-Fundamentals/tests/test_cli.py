import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class CLITests(unittest.TestCase):
    def run_cli(self, model, output, gate):
        return subprocess.run(
            [sys.executable, "-m", "llm_benchmark", "--model", model,
             "--repeats", "5", "--output", str(output), "--min-pass-rate", str(gate)],
            capture_output=True, text=True, check=False,
        )

    def test_stable_gate_succeeds_and_writes_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            result = self.run_cli("stable", path, 0.9)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(path.read_text())["summary"]["passed"], 40)

    def test_flaky_gate_fails_but_retains_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            result = self.run_cli("flaky", path, 0.9)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(path.read_text())["summary"]["passed"], 26)
