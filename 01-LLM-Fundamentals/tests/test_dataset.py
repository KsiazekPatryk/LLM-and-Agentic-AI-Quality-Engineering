import json
from pathlib import Path
import tempfile
import unittest

from llm_benchmark.dataset import load_dataset


class DatasetTests(unittest.TestCase):
    def test_golden_dataset(self):
        cases, digest = load_dataset(Path("datasets/golden.json"))
        self.assertEqual(len(cases), 8)
        self.assertEqual(len(digest), 64)
        self.assertEqual(len({case.id for case in cases}), len(cases))

    def test_duplicate_ids_rejected(self):
        row = {
            "id": "T1", "category": "format", "instructions": "Only answer",
            "prompt": "Say yes", "rule": {"type": "exact", "expected": "yes"}
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text(json.dumps([row, row]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load_dataset(path)

    def test_invalid_rule_rejected(self):
        row = {
            "id": "T1", "category": "format", "instructions": "Only answer",
            "prompt": "Say yes", "rule": {"type": "contains", "required": [], "forbidden": []}
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.json"
            path.write_text(json.dumps([row]), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_dataset(path)
