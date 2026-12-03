"""A1 input acceptance: checks, lock and packet.

The LDO case is the real target; the mutations below prove the checker rejects
broken input instead of trusting the contract.
"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from a2l.a1 import (
    A1Context,
    build_input_lock,
    evaluate,
    load_target,
    packet_html,
    run_a1,
    validate_json_schema,
    write_acceptance,
)

ROOT = Path(__file__).resolve().parent.parent
LDO = ROOT / "examples/sky130_ldo_01v8"


def status_of(acceptance, check_id):
    for check in acceptance.checks:
        if check.id == check_id:
            return check.status
    return None


class LdoA1BaselineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.ctx = load_target(LDO, root=ROOT)
        cls.acceptance = evaluate(cls.data, cls.ctx)

    def test_stage_is_conditional_not_accepted(self):
        self.assertEqual(self.acceptance.recommendation, "CONDITIONAL_PASS")
        self.assertEqual(self.acceptance.input_status, "pending_owner_acceptance")

    def test_no_blocking_failure(self):
        self.assertEqual(self.acceptance.blocking, [])
        self.assertEqual(self.acceptance.failures, [])

    def test_counts_match_the_a1_baseline(self):
        for key, expected in (
            ("devices", 41),
            ("banks", 12),
            ("passives", 5),
            ("blackboxes", 2),
            ("groups", 9),
        ):
            self.assertEqual(self.acceptance.counts[key], expected, key)

    def test_expected_findings_are_reported(self):
        findings = {check.id for check in self.acceptance.warnings}
        self.assertIn("source.semantic_status", findings)
        self.assertIn("ledger.unknowns", findings)
        self.assertIn("ledger.decisions", findings)
        self.assertIn("semantics.match_mapping", findings)
        self.assertIn("geometry.ports_pending", findings)

    def test_bank_alias_is_explicit(self):
        check = next(c for c in self.acceptance.checks if c.id == "coverage.banks")
        self.assertEqual(check.status, "PASS")
        self.assertIn("NMOS_5X0.5_BANK", check.evidence)
        self.assertIn("PASS_XM61", check.evidence)

    def test_evaluation_is_deterministic(self):
        again = evaluate(self.data, self.ctx)
        self.assertEqual(self.acceptance.to_dict(), again.to_dict())


class MutationTest(unittest.TestCase):
    """Each mutation must surface as a FAIL on the named check."""

    @classmethod
    def setUpClass(cls):
        cls.data, cls.ctx = load_target(LDO, root=ROOT)

    def _evaluate(self, data=None, ctx=None):
        return evaluate(data or self.data, ctx or self.ctx)

    def _mutate(self):
        return copy.deepcopy(self.data)

    def test_duplicate_device_name_fails(self):
        data = self._mutate()
        data["devices"].append(copy.deepcopy(data["devices"][0]))
        self.assertEqual(status_of(self._evaluate(data), "parse.unique_names"), "FAIL")

    def test_fingers_mismatch_fails(self):
        data = self._mutate()
        data["devices"][0]["fingers"] += 1
        self.assertEqual(status_of(self._evaluate(data), "parse.fingers"), "FAIL")

    def test_non_positive_width_fails(self):
        data = self._mutate()
        data["devices"][0]["W_um"] = 0
        self.assertEqual(status_of(self._evaluate(data), "parse.wl_positive"), "FAIL")

    def test_unknown_role_fails(self):
        data = self._mutate()
        data["devices"][0]["role"] = "unknown"
        self.assertEqual(status_of(self._evaluate(data), "coverage.roles"), "FAIL")

    def test_device_outside_group_fails(self):
        data = self._mutate()
        victim = data["devices"][0]["name"]
        data["groups"][0]["members"].remove(victim)
        self.assertEqual(status_of(self._evaluate(data), "coverage.groups"), "FAIL")

    def test_device_in_two_groups_fails(self):
        data = self._mutate()
        victim = data["groups"][0]["members"][0]
        data["groups"][1]["members"].append(victim)
        self.assertEqual(status_of(self._evaluate(data), "coverage.groups"), "FAIL")

    def test_missing_bank_fails(self):
        data = self._mutate()
        data["devices"][0]["bank"] = ""
        self.assertEqual(status_of(self._evaluate(data), "coverage.banks"), "FAIL")

    def test_wrong_well_for_model_fails(self):
        data = self._mutate()
        data["devices"][0]["well"] = "PW" if data["devices"][0]["well"] == "NW" else "NW"
        self.assertEqual(status_of(self._evaluate(data), "semantics.model_well"), "FAIL")

    def test_passive_without_status_fails(self):
        data = self._mutate()
        data["passives"][0]["review_status"] = ""
        self.assertEqual(status_of(self._evaluate(data), "passives.status"), "FAIL")

    def test_missing_passive_footprint_fails(self):
        data = self._mutate()
        data["passives"][0].pop("footprint_um", None)
        data["passives"][0].pop("array", None)
        self.assertEqual(status_of(self._evaluate(data), "passives.footprint"), "FAIL")

    def test_overlay_hash_mismatch_fails(self):
        ctx = copy.copy(self.ctx)
        ctx.overlay_sha256 = "0" * 64
        acceptance = self._evaluate(ctx=ctx)
        self.assertEqual(status_of(acceptance, "source.overlay_hash"), "FAIL")
        self.assertEqual(acceptance.recommendation, "FAIL")

    def test_missing_required_source_blocks(self):
        ctx = copy.copy(self.ctx)
        lock = copy.deepcopy(ctx.lock)
        lock["sources"][0]["exists"] = False
        ctx.lock = lock
        acceptance = self._evaluate(ctx=ctx)
        self.assertEqual(status_of(acceptance, "source.lock"), "FAIL")
        self.assertEqual(acceptance.recommendation, "BLOCKED")

    def test_input_drift_from_source_fails(self):
        data = self._mutate()
        data["devices"][0]["L_um"] = data["devices"][0]["L_um"] + 1
        self.assertEqual(status_of(self._evaluate(data), "parse.input_matches_source"), "FAIL")

    def test_non_layout_device_fails(self):
        data = self._mutate()
        data["devices"][0]["name"] = "CL"
        self.assertEqual(status_of(self._evaluate(data), "testbench.excluded"), "FAIL")


class InputLockTest(unittest.TestCase):
    def test_lock_hashes_every_source(self):
        lock = build_input_lock(LDO, root=ROOT, owner="tester", date="2026-12-03")
        self.assertEqual(lock["format"], "a2l-input-lock/1")
        self.assertEqual(lock["status"], "locked")
        ids = {source["id"] for source in lock["sources"]}
        for required in ("netlist", "overlay", "white_line_input", "bank_specs", "pdk_facts"):
            self.assertIn(required, ids)
        for source in lock["sources"]:
            if source["exists"]:
                self.assertEqual(len(source["sha256"]), 64, source["id"])

    def test_lock_matches_its_schema(self):
        schema = json.loads((ROOT / "schemas/input_lock.schema.json").read_text(encoding="utf-8"))
        lock = build_input_lock(LDO, root=ROOT, owner="tester", date="2026-12-03")
        self.assertEqual(validate_json_schema(lock, schema), [])

    def test_lock_schema_requires_sources(self):
        schema = json.loads((ROOT / "schemas/input_lock.schema.json").read_text(encoding="utf-8"))
        errors = validate_json_schema({"format": "a2l-input-lock/1"}, schema)
        self.assertTrue(errors)


class PacketTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.ctx = load_target(LDO, root=ROOT)
        cls.acceptance = evaluate(cls.data, cls.ctx)
        cls.html = packet_html(cls.acceptance, cls.ctx.lock)

    def test_packet_sections(self):
        for needle in (
            "A1 输入验收",
            "推荐结论",
            "Source identity",
            "Blocking",
            "Unknowns",
            "Decision cards",
            "Owner 签字",
            "Checks",
        ):
            self.assertIn(needle, self.html)

    def test_packet_is_self_contained(self):
        self.assertNotIn("<script", self.html.lower())
        self.assertNotIn("http://", self.html)
        self.assertNotIn("https://", self.html)

    def test_packet_escapes_evidence(self):
        broken = copy.deepcopy(self.data)
        broken["devices"][0]["name"] = "<script>alert(1)</script>"
        acceptance = evaluate(broken, self.ctx)
        html = packet_html(acceptance, self.ctx.lock)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)


class ToolTest(unittest.TestCase):
    def test_check_mode_accepts_current_artifacts(self):
        result = subprocess.run(
            [sys.executable, "tools/check_a1_input.py", "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("A1 CHECK:", result.stdout)

    def test_write_mode_emits_all_artifacts(self):
        acceptance, lock = run_a1(LDO, root=ROOT, owner="tester", date="2026-12-03")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            paths = write_acceptance(
                acceptance, lock, out_dir=out, packet_path=out / "a1-review-packet.html"
            )
            for key in ("json", "markdown", "lock", "packet"):
                self.assertTrue(paths[key].is_file(), key)
            written = json.loads(paths["json"].read_text(encoding="utf-8"))
            self.assertEqual(written["checks"], acceptance.to_dict()["checks"])
            self.assertEqual(written["recommendation"], "CONDITIONAL_PASS")
            self.assertEqual(len(written["artifacts"]["packet_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
