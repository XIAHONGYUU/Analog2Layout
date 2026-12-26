"""Independent bank checks and unsigned A1 rehearsal."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.sky130_ldo_01v8 import make_bank_library
from tools.review_scheme_c import TARGET, inspect_banks, review


class BankReviewTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        with patch.object(make_bank_library, "OUT", self.path):
            make_bank_library.main()
        self.records = json.loads((self.path / "bank-library.json").read_text())

    def test_unsigned_rehearsal(self):
        original = [TARGET / name for name in (
            "input-lock.json", "annotation-acceptance.json", "banks/bank-library.json")]
        before = [p.read_bytes() for p in original]
        out = self.path / "preview"
        result = review(self.path, out)
        self.assertEqual(result.input_status, "pending_owner_acceptance")
        self.assertFalse(result.signed_by)
        self.assertEqual(result.recommendation, "CONDITIONAL_PASS")
        self.assertIn("0.090 µm", (out / "review.md").read_text())
        self.assertEqual(before, [p.read_bytes() for p in original])

    def test_corrupt_device_label(self):
        path = self.path / "NMOS_2X0.5_BANK.svg"
        path.write_text(path.read_text().replace("XM52", "XM53"))
        with self.assertRaisesRegex(ValueError, "sequence"):
            inspect_banks(self.records, self.path)

    def test_wrong_pass_width(self):
        record = next(r for r in self.records if r["bank"] == "PASS_XM61")
        record["W"] = 5
        with self.assertRaisesRegex(ValueError, "total width"):
            inspect_banks(self.records, self.path)

    def test_duplicate_bank(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            inspect_banks(self.records + self.records[:1], self.path)
