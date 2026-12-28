import json
from pathlib import Path
import tempfile
import unittest

from tool_calling.dataset import load_dataset


class DatasetTests(unittest.TestCase):
    def test_valid_dataset_and_hash(self):
        cases, digest = load_dataset(Path("datasets/golden.json"))
        self.assertEqual(len(cases), 13)
        self.assertEqual(len(digest), 64)

    def test_duplicate_case_ids(self):
        row = json.loads(Path("datasets/golden.json").read_text())[0]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            path.write_text(json.dumps([row, row]))
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load_dataset(path)

    def test_missing_oracle_rejected(self):
        row = json.loads(Path("datasets/golden.json").read_text())[0]
        row["expected_codes"] = []
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            path.write_text(json.dumps([row]))
            with self.assertRaises(ValueError):
                load_dataset(path)
