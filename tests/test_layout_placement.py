"""Tests for the placement artifact, its checker and its renderer.

The artifacts under ``examples/sky130_ldo_01v8/placement`` are the LDO
baseline; the synthetic cases below prove that the checker rejects bad geometry
instead of trusting the producer.
"""
import hashlib
import json
import unittest
from dataclasses import replace
from pathlib import Path

from a2l.layout.placement import (
    Box,
    Placement,
    PlacementError,
    placement_from_white_line,
    rules_from_white_line_input,
)
from a2l.layout.placement_checks import check_placement
from a2l.layout.placement_svg import render_placement_svg

ROOT = Path(__file__).resolve().parent.parent
LDO = ROOT / "examples/sky130_ldo_01v8"
MANIFEST = LDO / "white-line-manifest.json"
CONSTRAINTS = LDO / "white-line-input.json"
LIBRARY = LDO / "banks/bank-library.json"
PLACEMENT = LDO / "placement/placement.json"
CHECK = LDO / "placement/placement-check.json"
SVG = LDO / "placement/placement.svg"


def build() -> Placement:
    manifest = json.loads(MANIFEST.read_text())
    constraints = json.loads(CONSTRAINTS.read_text())
    return placement_from_white_line(
        manifest,
        source={"kind": "white-line-manifest", "path": "white-line-manifest.json"},
        rules=rules_from_white_line_input(constraints),
    )


class PlacementArtifactTest(unittest.TestCase):
    def setUp(self):
        self.placement = build()
        self.by_id = self.placement.by_id()

    def test_boxes_and_counts(self):
        counts = self.placement.count_by_kind()
        self.assertEqual(self.placement.module, "sky130_ldo_01v8")
        self.assertEqual(len(self.placement.boxes), 21)
        self.assertEqual(counts, {"blackbox": 2, "dnw": 2, "pass_bank": 1, "passive": 5, "well": 11})

    def test_existing_arrangement_is_envelope_and_metrics(self):
        envelope = self.placement.envelope()
        self.assertAlmostEqual(envelope.w, 129.2, places=6)
        self.assertAlmostEqual(envelope.h, 110.7, places=6)
        self.assertEqual(self.placement.metrics["bbox_um"], [129.2, 110.7])
        self.assertAlmostEqual(self.placement.metrics["area_um2"], 129.2 * 110.7, places=3)
        self.assertAlmostEqual(
            self.placement.metrics["utilization"],
            self.placement.metrics["effective_um2"] / self.placement.metrics["area_um2"],
            places=6,
        )

    def test_hierarchy_and_members(self):
        self.assertIsNone(self.by_id["DNW1"].parent)
        self.assertEqual(self.by_id["DNW2"].parent, "PASS_XM61")
        self.assertEqual(self.by_id["PASS_XM61"].members, ("XM61",))
        self.assertEqual(self.by_id["PMOS_1X7_BANK_NW"].parent, "DNW1")
        self.assertEqual(len(self.by_id["PMOS_1X7_BANK_NW"].members), 6)
        self.assertEqual(self.by_id["XR4"].kind, "passive")
        self.assertEqual(self.by_id["x1"].kind, "blackbox")

    def test_schema_round_trip(self):
        again = Placement.from_dict(json.loads(self.placement.to_json()))
        self.assertEqual(again.to_dict(), self.placement.to_dict())
        self.assertEqual(again.validate_schema(), [])

    def test_deterministic_serialisation(self):
        self.assertEqual(build().to_json(), self.placement.to_json())
        self.assertEqual(render_placement_svg(build()), render_placement_svg(self.placement))

    def test_assembly_is_blocked_while_boxes_are_draft(self):
        self.assertFalse(self.placement.assembly["ready"])
        self.assertFalse(self.placement.is_assembly_ready())
        self.assertTrue(self.placement.assembly["blocked_by"])

    def test_source_hash_is_checked_by_the_committed_artifact(self):
        if not PLACEMENT.exists():
            self.skipTest("placement artifact not generated")
        data = json.loads(PLACEMENT.read_text())
        digest = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
        self.assertEqual(data["source"]["sha256"], digest)
        self.assertEqual(data["units"], "um")

    def test_schema_rejects_duplicate_ids_and_unknown_parent(self):
        duplicate = self.placement.with_boxes(self.placement.boxes + (self.placement.boxes[3],))
        errors = duplicate.validate_schema()
        self.assertTrue(any("duplicate box id" in error for error in errors))

        broken = self.placement.with_boxes(
            tuple(
                replace(box, parent="NO_SUCH_BOX") if box.id == "XR4" else box
                for box in self.placement.boxes
            )
        )
        self.assertTrue(any("unknown parent" in error for error in broken.validate_schema()))

    def test_from_dict_rejects_bad_documents(self):
        with self.assertRaises(PlacementError):
            Placement.from_dict({"module": "x", "units": "mm", "boxes": []})
        with self.assertRaises(PlacementError):
            Placement.from_dict({"module": "x", "format": "a2l-placement/0.1", "units": "um", "boxes": [{"id": "a", "kind": "well"}]})


class PlacementCheckTest(unittest.TestCase):
    def setUp(self):
        self.placement = build()
        self.library = json.loads(LIBRARY.read_text())

    def test_baseline_passes_with_declared_warnings(self):
        report = check_placement(self.placement, library_geometry=self.library)
        self.assertTrue(report.ok, [finding.message for finding in report.errors])
        self.assertEqual(len(report.errors), 0)
        self.assertEqual(sum(f.code == "P010" for f in report.warnings), 18)
        conflicts = [f.boxes for f in report.warnings if f.code == "P030"]
        self.assertEqual(len(conflicts), 12)
        self.assertIn(("PASS_XM61",), conflicts)
        self.assertTrue(any(f.code == "P031" for f in report.infos))

    def test_secondary_geometry_by_box_id(self):
        boxes = self.placement.by_id()
        names = ("PASS_XM61", "XR4", "x1")
        library = [{"bank": key, "outer_um": [boxes[key].box.w, boxes[key].box.h]}
                   for key in names]
        library.extend({"bank": key, "outer_um": [1, 1]} for key in ("FB", "PASS", "DNW2"))
        report = check_placement(self.placement, library_geometry=library)
        self.assertFalse(any(f.code == "P030" for f in report.warnings))
        for entry in library:
            entry["outer_um"][1] += 1
        report = check_placement(self.placement, library_geometry=library)
        self.assertCountEqual([f.boxes for f in report.warnings if f.code == "P030"],
                              [(name,) for name in names])

    def test_overlap_is_an_error(self):
        boxes = tuple(
            replace(box, box=Box(box.box.x, 10.0, box.box.w, 30.0)) if box.id == "NMOS_1X9_BANK_PW" else box
            for box in self.placement.boxes
        )
        report = check_placement(self.placement.with_boxes(boxes))
        self.assertFalse(report.ok)
        self.assertTrue(any(f.code == "P005" for f in report.errors))

    def test_child_outside_parent_is_an_error(self):
        boxes = tuple(
            replace(box, box=Box(39.0, box.box.y, 4.0, box.box.h)) if box.id == "XR4" else box
            for box in self.placement.boxes
        )
        report = check_placement(self.placement.with_boxes(boxes))
        self.assertFalse(report.ok)
        self.assertTrue(any(f.code == "P004" for f in report.errors))

    def test_bbox_mismatch_is_an_error(self):
        placement = replace(self.placement, metrics={**self.placement.metrics, "bbox_um": [1.0, 1.0]})
        report = check_placement(placement)
        self.assertFalse(report.ok)
        self.assertTrue(any(f.code == "P020" for f in report.errors))

    def test_area_and_utilization_are_recomputed(self):
        placement = replace(self.placement, metrics={**self.placement.metrics, "area_um2": 1.0})
        report = check_placement(placement)
        self.assertTrue(any(f.code == "P021" for f in report.errors))

        placement = replace(self.placement, metrics={**self.placement.metrics, "utilization": 0.5})
        report = check_placement(placement)
        self.assertTrue(any("utilization" in f.message for f in report.errors))

    def test_cells_bbox_area_is_recomputed(self):
        placement = replace(self.placement, metrics={**self.placement.metrics, "cells_bbox_um2": 1.0})
        report = check_placement(placement)
        self.assertTrue(any("cells bbox" in f.message for f in report.errors))

    def test_invalid_rectangle_is_an_error(self):
        boxes = tuple(
            replace(box, box=Box(box.box.x, box.box.y, 0.0, box.box.h)) if box.id == "XR4" else box
            for box in self.placement.boxes
        )
        report = check_placement(self.placement.with_boxes(boxes))
        self.assertFalse(report.ok)
        self.assertTrue(any(f.code in ("P000", "P002") for f in report.errors))

    def test_declared_min_gap_can_be_raised(self):
        report = check_placement(self.placement, min_gap_um=500.0)
        self.assertTrue(any(f.code == "P010" for f in report.warnings))
        self.assertGreater(len([f for f in report.warnings if f.code == "P010"]), 50)

    def test_report_serialises_and_renders(self):
        report = check_placement(self.placement, library_geometry=self.library)
        data = json.loads(json.dumps(report.to_dict()))
        self.assertEqual(data["format"], "a2l-placement-check/0.1")
        self.assertTrue(data["ok"])
        self.assertIn("| severity | code | finding |", report.to_markdown())


class PlacementRendererTest(unittest.TestCase):
    def test_svg_contains_boxes_and_no_bad_numbers(self):
        svg = render_placement_svg(build())
        self.assertIn("<svg", svg)
        self.assertIn("sky130_ldo_01v8", svg)
        for name in ("DNW1", "PASS_XM61", "NMOS_1X9", "XR4", "PLACED BOXES"):
            self.assertIn(name, svg)
        for bad in ("NaN", "Infinity", '="nan"', '="inf"'):
            self.assertNotIn(bad, svg)

    def test_committed_svg_matches_the_renderer(self):
        if not SVG.exists():
            self.skipTest("placement SVG not generated")
        self.assertEqual(SVG.read_text(encoding="utf-8"), render_placement_svg(build()))

    def test_committed_check_report_matches_the_checker(self):
        if not CHECK.exists():
            self.skipTest("placement check not generated")
        placement = Placement.load(PLACEMENT)
        report = check_placement(placement, library_geometry=json.loads(LIBRARY.read_text()))
        self.assertEqual(json.loads(CHECK.read_text()), report.to_dict())


if __name__ == "__main__":
    unittest.main()
