"""Regression cases for the draft A2 structural checks."""
import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from a2l.layout.structure import StructureError, apply_metadata, check_structure
from tools.check_a2_structure import a1_problems


class A2Preflight(unittest.TestCase):
    def setUp(self):
        target = Path(__file__).resolve().parents[1] / "examples/sky130_ldo_01v8"
        self.target = target
        self.structure = json.loads((target / "a2-structure.json").read_text())
        self.placement = json.loads((target / "placement/placement.json").read_text())
        self.assertTrue(self.report().ok)

    def report(self):
        return check_structure(self.structure, placement=self.placement)

    def rejects(self, code):
        self.assertIn(code, [issue.code for issue in self.report().errors])

    def test_duplicate_parent(self):
        blocks = {b["id"]: b for b in self.structure["blocks"]}
        blocks["PASS_XM61_BLOCK"]["banks"].append(blocks["DNW1"]["banks"][0])
        self.rejects("structure.block_members")

    def test_missing_passives(self):
        self.structure["passives"] = []
        for block in self.structure["blocks"]:
            block["passives"] = []
        self.rejects("structure.placement_consistency")

    def test_missing_dnw2(self):
        boxes = self.placement["boxes"]
        boxes[:] = [box for box in boxes if box["id"] != "DNW2"]
        self.rejects("structure.placement_consistency")

    def test_dangling_alias(self):
        self.structure["aliases"]["orphan"] = "missing"
        self.rejects("structure.alias")

    def test_duplicate_member(self):
        members = self.structure["banks"][0]["members"]
        members.append(members[0])
        self.rejects("structure.device_bank_coverage")

    def test_forged_singleton_count(self):
        bank = next(b for b in self.structure["banks"] if b["singleton"])
        bank["singleton"] = bank["singleton_expected"] = False
        self.rejects("structure.singleton")

    def test_missing_dnw1(self):
        self.placement["boxes"] = [b for b in self.placement["boxes"] if b["id"] != "DNW1"]
        self.rejects("structure.placement_consistency")

    def test_unsigned_override(self):
        target = self.target
        source = target / "white-line-input.json"
        signed = target / "bank-specs.json"
        self.assertEqual([], a1_problems(target, source, signed))
        with TemporaryDirectory() as tmp:
            changed = Path(tmp) / signed.name
            changed.write_bytes(signed.read_bytes() + b" ")
            self.assertIn("bank-specs.json differs from signed input",
                          a1_problems(target, source, changed))

    def test_metadata_rejects_overrides(self):
        for change in ({"members": []}, {"state": "frozen_structural"},
                       {"w": 1}, {"aliases": ["PASS_XM61"]}):
            with self.subTest(change=change):
                specs = json.loads((self.target / "bank-specs.json").read_text())
                meta = json.loads((self.target / "a2-metadata.json").read_text())
                meta["banks"]["PASS_XM61"].update(change)
                with self.assertRaises(StructureError):
                    apply_metadata(specs, meta)
