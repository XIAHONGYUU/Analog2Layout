"""Compare the draft scheme C geometry to locked sources and placement."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

from examples.sky130_ldo_01v8 import make_bank_library as library
from tools.build_placement import build


class SchemeCTest(unittest.TestCase):
    def test_generated_library(self):
        with TemporaryDirectory() as tmp, patch.object(library, "OUT", Path(tmp)):
            library.main()
            path = Path(tmp) / "bank-library.json"
            records = json.loads(path.read_text())
            specs = json.loads(library.SPEC.read_text())["banks"]
            self.assertEqual(len(records), 12)
            for record in records:
                name = record["bank"]
                self.assertEqual(record["outer_um"], specs[name]["outer_um"])
                ElementTree.parse(Path(tmp) / f"{name}.svg")
            placement, report = build(library.MANIFEST, library.INPUT, path)
            self.assertTrue(report.ok)
            self.assertEqual([f.code for f in report.warnings], ["P010"] * 18)
            self.assertEqual(placement.metrics["bbox_um"], [129.2, 110.7])
            with self.assertRaises(ValueError):
                library.validate_coverage(placement, records[:-1])

    def test_pass_preserves_total_width(self):
        data = json.loads(library.INPUT.read_text())
        devices = {d["name"]: d for d in data["devices"]}
        bank = json.loads(library.SPEC.read_text())["banks"]["PASS_XM61"]
        recipe = library.MosRecipe.from_rules(data["rules"])
        result = library.calculate("PASS_XM61", bank, devices, recipe)
        self.assertEqual(result["arrangement"], [3, 2])
        self.assertAlmostEqual(result["W"] * 6 * 34, 5000)
        self.assertAlmostEqual(result["outer_um"][1], 107.3294117647059)
        bank["sub_banks"]["arrangement"] = [2, 3]
        with self.assertRaisesRegex(ValueError, "DNW mismatch"):
            library.calculate("PASS_XM61", bank, devices, recipe)
