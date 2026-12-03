"""A1 input acceptance: source lock, independent checks and review packet.

A1 is the gate between the annotated netlist/overlay and any white-line
geometry.  It answers one question: *is this input complete, traceable and
approvable enough to enter structural/geometric work?*

The checker is deliberately independent of ``make_white_line_input.py``: it
re-parses the overlay netlist with :mod:`a2l.netlist` and compares the result
with the contract.  It never regenerates geometry, never edits the input and
never approves the stage -- only the owner can set
``input_status=accepted_for_geometry``.

Not DRC/LVS/PEX.  Rule values are read from the contract, never invented.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .netlist import Netlist, parse_file, validate_netlist
from .roles import ROLES, get_role

A1_FORMAT = "a2l-a1-acceptance/1"
INPUT_LOCK_FORMAT = "a2l-input-lock/1"

#: A1 baseline from ``docs/15-a1-input-acceptance.md`` §A1.3.  A deliberate
#: change to the LDO input must update this table and the document together.
EXPECTED_COUNTS = {
    "devices": 41,
    "banks": 12,
    "passives": 5,
    "blackboxes": 2,
    "groups": 9,
}

#: Files locked by A1.1.  ``required`` files missing => stage BLOCKED.
SOURCE_FILES = (
    ("netlist", "ldo.sp", "raw SKY130 netlist", True),
    ("overlay", "netlistlabel-overlay/ldo.annotated.sp", "semantic overlay", True),
    ("annotation", "netlistlabel-overlay/annotation.json", "machine-readable overlay", True),
    ("overlay_eval", "netlistlabel-overlay/eval/eval.json", "sampled review evaluation", True),
    ("overlay_provenance", "netlistlabel-overlay/provenance.json", "overlay provenance", False),
    ("white_line_input", "white-line-input.json", "geometry/constraint contract", True),
    ("bank_specs", "bank-specs.json", "bank map contract", True),
    ("bank_library", "banks/bank-library.json", "bank drawing geometry", False),
    ("matching_review", "matching-review.md", "owner match review packet", False),
    ("decision_ledger", "../../DECISIONS.md", "durable decisions", False),
    ("pdk_facts", "../../pdk/sky130/facts.json", "SKY130 facts + provenance", True),
    ("input_schema", "../../schemas/white_line_input.schema.json", "input contract schema", True),
)

REVIEW_STATUSES = {
    "user_confirmed",
    "user_confirmed_placeholder",
    "sampled_reviewed",
    "proposal",
    "placeholder",
    "draft",
    "estimated",
}

SD_MODES = {"shared", "separate", "mixed"}
WELLS = {"NW", "PW"}
DNW_CLASSES = {"DNW1", "DNW2", None, ""}
NON_LAYOUT_ROLES = {"supply", "testbench", "ideal_source", "port"}


# ---------------------------------------------------------------------------
# hashing / io
# ---------------------------------------------------------------------------


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _repo_relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


# ---------------------------------------------------------------------------
# minimal JSON-schema subset (no third-party dependency)
# ---------------------------------------------------------------------------


def validate_json_schema(instance: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate ``instance`` against the JSON-Schema subset used in ``schemas/``.

    Supports type, const, enum, minimum, maximum, exclusiveMinimum, minLength,
    required, properties, additionalProperties, items, prefixItems, minItems and
    maxItems.  It is intentionally small; the schemas in this repository stay
    inside that subset.
    """

    errors: list[str] = []
    _validate(instance, schema, path, errors)
    return errors


def _type_ok(value: Any, name: str) -> bool:
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    return True


def _validate(value: Any, schema: Any, path: str, errors: list[str]) -> None:
    if not isinstance(schema, dict):
        return
    expected_type = schema.get("type")
    if expected_type and not _type_ok(value, expected_type):
        errors.append(f"{path}: expected {expected_type}, got {type(value).__name__}")
        return
    if "oneOf" in schema:
        matches = 0
        for branch in schema["oneOf"]:
            branch_errors: list[str] = []
            _validate(value, branch, path, branch_errors)
            if not branch_errors:
                matches += 1
        if matches != 1:
            errors.append(f"{path}: matches {matches} oneOf branches (expected 1)")
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} is not one of {schema['enum']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")
        if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
            errors.append(f"{path}: {value} <= exclusiveMinimum {schema['exclusiveMinimum']}")
    if isinstance(value, str) and "minLength" in schema and len(value) < schema["minLength"]:
        errors.append(f"{path}: shorter than minLength {schema['minLength']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required property {key!r}")
        properties = schema.get("properties", {})
        for key, sub in properties.items():
            if key in value:
                _validate(value[key], sub, f"{path}.{key}", errors)
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    errors.append(f"{path}: unexpected property {key!r}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: fewer than minItems {schema['minItems']}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: more than maxItems {schema['maxItems']}")
        prefix = schema.get("prefixItems", [])
        for index, sub in enumerate(prefix):
            if index < len(value):
                _validate(value[index], sub, f"{path}[{index}]", errors)
        items = schema.get("items")
        if isinstance(items, dict):
            start = len(prefix) if prefix else 0
            for index in range(start, len(value)):
                _validate(value[index], items, f"{path}[{index}]", errors)


# ---------------------------------------------------------------------------
# result model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Check:
    id: str
    status: str  # PASS / FAIL / WARN / WAIVED / INFO
    evidence: str
    blocking: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "blocking": self.blocking,
            "evidence": self.evidence,
        }


@dataclass
class Acceptance:
    target: str
    stage: str = "A1"
    counts: dict[str, int] = field(default_factory=dict)
    expected: dict[str, int] = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    recommendation: str = "BLOCKED"
    input_status: str = "pending_owner_acceptance"
    artifacts: dict[str, str] = field(default_factory=dict)
    signed_by: dict[str, Any] = field(default_factory=dict)
    status_counts: dict[str, dict[str, int]] = field(default_factory=dict)

    @property
    def blocking(self) -> list[Check]:
        return [c for c in self.checks if c.blocking and c.status == "FAIL"]

    @property
    def warnings(self) -> list[Check]:
        return [c for c in self.checks if c.status == "WARN"]

    @property
    def failures(self) -> list[Check]:
        return [c for c in self.checks if c.status in {"FAIL", "BLOCKED"}]

    def status_of(self, check_id: str) -> str | None:
        for check in self.checks:
            if check.id == check_id:
                return check.status
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": A1_FORMAT,
            "stage": self.stage,
            "target": self.target,
            "recommendation": self.recommendation,
            "input_status": self.input_status,
            "counts": dict(self.counts),
            "expected": dict(self.expected),
            "checks": [c.to_dict() for c in self.checks],
            "blocking": [c.id for c in self.blocking],
            "warnings": [c.id for c in self.warnings],
            "unknowns": list(self.unknowns),
            "assumptions": list(self.assumptions),
            "artifacts": dict(self.artifacts),
            "signed_by": dict(self.signed_by),
            "status_counts": {k: dict(v) for k, v in self.status_counts.items()},
        }


def _recommend(checks: list[Check], *, blocked: bool) -> str:
    if blocked:
        return "BLOCKED"
    if any(c.blocking and c.status == "FAIL" for c in checks):
        return "FAIL"
    if any(c.status == "WARN" for c in checks):
        return "CONDITIONAL_PASS"
    return "PASS"


# ---------------------------------------------------------------------------
# source lock (A1.1)
# ---------------------------------------------------------------------------


def build_input_lock(
    target_dir: str | Path,
    *,
    root: str | Path,
    owner: str = "unassigned",
    date: str = "",
    files: tuple[tuple[str, str, str, bool], ...] = SOURCE_FILES,
) -> dict[str, Any]:
    """Hash every A1 source.  Missing optional files are recorded, not fatal."""

    target = Path(target_dir)
    repo = Path(root)
    sources: list[dict[str, Any]] = []
    for file_id, relative, role, required in files:
        path = target / relative
        entry: dict[str, Any] = {
            "id": file_id,
            "path": _repo_relative(path, repo),
            "role": role,
            "required": required,
            "exists": path.is_file(),
        }
        if path.is_file():
            entry["sha256"] = sha256_file(path)
        sources.append(entry)
    return {
        "format": INPUT_LOCK_FORMAT,
        "stage": "A1",
        "target": _repo_relative(target, repo),
        "owner": owner,
        "date": date,
        "status": "locked" if all(s["exists"] for s in sources if s["required"]) else "incomplete",
        "sources": sources,
        "notes": "A1 source lock; hashes are recomputed by tools/check_a1_input.py --check.",
    }


# ---------------------------------------------------------------------------
# independent checks (A1.2-A1.6)
# ---------------------------------------------------------------------------


@dataclass
class A1Context:
    """Inputs the checker needs besides the contract itself."""

    target: str
    overlay_sha256: str
    lock: dict[str, Any]
    bank_specs: dict[str, Any] | None = None
    schema: dict[str, Any] | None = None
    netlist: Netlist | None = None
    raw_netlist: Netlist | None = None
    annotation: dict[str, Any] | None = None
    eval_report: dict[str, Any] | None = None
    annotation_sha256: str = ""
    eval_sha256: str = ""
    overlay_lines: tuple[str, ...] = ()


def _device_refs(data: dict[str, Any]) -> set[str]:
    return (
        {d["name"] for d in data.get("devices", [])}
        | {p["name"] for p in data.get("passives", [])}
        | {b["name"] for b in data.get("blackboxes", [])}
    )


_STATUS_BUCKETS = ("proposal", "sampled", "confirmed", "placeholder")


def _status_bucket(status: Any) -> str:
    """Collapse review statuses into the four buckets docs/15 §A1.7 asks for."""

    text = str(status or "").strip().lower()
    if "placeholder" in text or text in {"placeholder", "estimated"}:
        return "placeholder"
    if text.startswith("sampled"):
        return "sampled"
    if text.startswith("user_confirmed"):
        return "confirmed"
    return "proposal"  # proposal / draft / unset


def _bucket_counts(items: list[dict[str, Any]]) -> dict[str, int]:
    counts = {bucket: 0 for bucket in _STATUS_BUCKETS}
    for item in items:
        counts[_status_bucket(item.get("review_status") or item.get("status"))] += 1
    return counts


def evaluate(
    data: dict[str, Any],
    ctx: A1Context,
    *,
    expected: dict[str, int] | None = None,
) -> Acceptance:
    """Run every A1 check against ``data``.  Pure function: no file writes."""

    expected = dict(expected or EXPECTED_COUNTS)
    checks: list[Check] = []

    def add(check_id: str, status: str, evidence: str, blocking: bool = False) -> None:
        checks.append(Check(check_id, status, evidence, blocking))

    devices = list(data.get("devices", []))
    groups = list(data.get("groups", []))
    passives = list(data.get("passives", []))
    blackboxes = list(data.get("blackboxes", []))
    rules = data.get("rules", {}) or {}
    names = [d.get("name", "") for d in devices]
    banks = Counter(d.get("bank") for d in devices)

    # -- A1.1 source lock ------------------------------------------------
    locked = ctx.lock.get("sources", [])
    locked_required = [s for s in locked if s.get("required")]
    missing_required = [s["id"] for s in locked_required if not s.get("exists")]
    missing_optional = [s["id"] for s in locked if not s.get("required") and not s.get("exists")]
    if missing_required:
        add(
            "source.lock",
            "FAIL",
            f"missing required sources: {', '.join(missing_required)}",
            blocking=True,
        )
    else:
        note = f"{len(locked_required)} required sources locked"
        if missing_optional:
            note += f"; optional missing: {', '.join(missing_optional)}"
        add("source.lock", "PASS", note, blocking=True)
    add(
        "source.overlay_hash",
        "PASS" if (data.get("semantic_source") or {}).get("sha256") == ctx.overlay_sha256 else "FAIL",
        f"contract {str((data.get('semantic_source') or {}).get('sha256'))[:16]}… "
        f"vs overlay {ctx.overlay_sha256[:16]}…",
        blocking=True,
    )
    semantic = data.get("semantic_source") or {}
    for check_id, declared, computed, label in (
        ("source.annotation_hash", semantic.get("annotation_sha256"), ctx.annotation_sha256, "annotation.json"),
        ("source.eval_hash", semantic.get("eval_sha256"), ctx.eval_sha256, "eval/eval.json"),
    ):
        add(
            check_id,
            "PASS" if declared and declared == computed else "FAIL",
            f"contract {str(declared)[:16]}… vs {label} {computed[:16]}…",
            blocking=True,
        )

    connectivity = semantic.get("connectivity")
    lock_by_path = {source.get("path"): source for source in locked}
    connectivity_entry = lock_by_path.get(connectivity)
    add(
        "source.connectivity",
        "PASS" if connectivity_entry and connectivity_entry.get("exists") else "FAIL",
        f"connectivity source {connectivity}" if connectivity_entry and connectivity_entry.get("exists")
        else f"connectivity source is not one of the locked files: {connectivity!r}",
        blocking=True,
    )

    # -- A1.2 parse / structure -----------------------------------------
    if ctx.schema is None:
        add("input.schema", "FAIL", "white_line_input.schema.json not loaded", blocking=True)
    else:
        schema_errors = validate_json_schema(data, ctx.schema)
        add(
            "input.schema",
            "PASS" if not schema_errors else "FAIL",
            "schema PASS" if not schema_errors else "; ".join(schema_errors[:5]),
            blocking=True,
        )

    netlist = ctx.netlist
    if netlist is None:
        add("parse.netlist", "FAIL", "overlay netlist not parsed", blocking=True)
        overlay = {}
        net_errors: list[str] = []
        net_warnings: list[str] = []
    else:
        net_errors, net_warnings = validate_netlist(netlist)
        overlay = {d.name: d for d in netlist.devices if d.kind == "mos"}
        add(
            "parse.netlist",
            "PASS" if not net_errors else "FAIL",
            f"{len(overlay)} MOS parsed, {len(net_errors)} errors"
            + (f": {net_errors[0]}" if net_errors else ""),
            blocking=True,
        )
        add(
            "parse.warnings",
            "INFO" if net_warnings else "PASS",
            f"{len(net_warnings)} annotation warnings"
            + (f": {net_warnings[0]}" if net_warnings else ""),
        )

    duplicate_names = sorted({n for n, c in Counter(names).items() if c > 1 and n})
    duplicate_overlay = sorted(
        {n for n, c in Counter(d.name for d in (netlist.devices if netlist else [])).items() if c > 1}
    )
    add(
        "parse.unique_names",
        "PASS" if not duplicate_names and not duplicate_overlay else "FAIL",
        "device names unique"
        if not duplicate_names and not duplicate_overlay
        else f"duplicates: {', '.join(duplicate_names + duplicate_overlay)}",
        blocking=True,
    )

    bad_wl = [
        d.get("name", "?")
        for d in devices
        if not _positive(d.get("W_um")) or not _positive(d.get("L_um"))
    ]
    add(
        "parse.wl_positive",
        "PASS" if not bad_wl else "FAIL",
        "all W/L > 0" if not bad_wl else f"non-positive W/L: {', '.join(bad_wl)}",
        blocking=True,
    )

    bad_fingers = [
        d.get("name", "?")
        for d in devices
        if d.get("fingers") != _int(d.get("nf"), 1) * _int(d.get("m"), 1)
    ]
    add(
        "parse.fingers",
        "PASS" if not bad_fingers else "FAIL",
        "fingers == nf × m" if not bad_fingers else f"mismatch: {', '.join(bad_fingers)}",
        blocking=True,
    )

    mismatched_wl: list[str] = []
    for d in devices:
        device = overlay.get(d.get("name"))
        if device is None:
            continue
        if (
            abs(device.w_um - float(d.get("W_um") or 0)) > 1e-9
            or abs(device.l_um - float(d.get("L_um") or 0)) > 1e-9
            or device.nf != _int(d.get("nf"), 1)
            or device.m != _int(d.get("m"), 1)
        ):
            mismatched_wl.append(d["name"])
    add(
        "parse.input_matches_source",
        "PASS" if not mismatched_wl else "FAIL",
        "contract W/L/nf/m matches overlay"
        if not mismatched_wl
        else f"drift: {', '.join(mismatched_wl[:8])}",
        blocking=True,
    )

    missing_in_overlay = sorted(set(names) - set(overlay))
    extra_in_overlay = sorted(set(overlay) - set(names))
    add(
        "parse.device_set",
        "PASS" if not missing_in_overlay and not extra_in_overlay else "FAIL",
        f"{len(names)} MOS in contract, {len(overlay)} in overlay"
        if not missing_in_overlay and not extra_in_overlay
        else f"only in contract: {missing_in_overlay[:6]}; only in overlay: {extra_in_overlay[:6]}",
        blocking=True,
    )

    stale_lines = []
    for obj in devices + passives + blackboxes:
        line_no = obj.get("source_line")
        if not isinstance(line_no, int) or not (1 <= line_no <= len(ctx.overlay_lines)):
            stale_lines.append(f"{obj.get('name')}: line {line_no!r}")
            continue
        first = ctx.overlay_lines[line_no - 1].split()
        if not first or first[0] != obj.get("name"):
            stale_lines.append(f"{obj.get('name')}: line {line_no} starts with {first[:1]}")
    add(
        "parse.source_lines",
        "PASS" if not stale_lines else "FAIL",
        f"{len(devices) + len(passives) + len(blackboxes)} source_line refs point at their instance"
        if not stale_lines
        else f"stale/incorrect: {', '.join(stale_lines[:5])}",
        blocking=True,
    )

    # raw netlist must agree with the overlay it was annotated from
    if ctx.raw_netlist is None:
        add("parse.raw_netlist", "FAIL", "raw netlist not parsed", blocking=True)
    else:
        raw = {d.name: d for d in ctx.raw_netlist.devices if d.kind == "mos"}
        raw_missing = sorted(set(raw) - set(overlay))
        raw_extra = sorted(set(overlay) - set(raw))
        raw_drift = sorted(
            name
            for name in set(raw) & set(overlay)
            if (
                abs(raw[name].w_um - overlay[name].w_um) > 1e-9
                or abs(raw[name].l_um - overlay[name].l_um) > 1e-9
                or raw[name].nf != overlay[name].nf
                or raw[name].m != overlay[name].m
            )
        )
        raw_ok = not raw_missing and not raw_extra and not raw_drift
        add(
            "parse.raw_netlist",
            "PASS" if raw_ok else "FAIL",
            f"raw netlist agrees with the overlay ({len(raw)} MOS, same W/L/nf/m)"
            if raw_ok
            else f"raw-only: {raw_missing[:5]}; overlay-only: {raw_extra[:5]}; drift: {raw_drift[:5]}",
            blocking=True,
        )

    # non-MOS devices in the source must be declared in the contract
    source_passives = sorted(d.name for d in (netlist.devices if netlist else []) if d.kind != "mos")
    declared_objects = {p.get("name") for p in passives} | {b.get("name") for b in blackboxes}
    undeclared = [name for name in source_passives if name not in declared_objects]
    add(
        "parse.passive_devices",
        "PASS" if not undeclared else "FAIL",
        f"{len(source_passives)} non-MOS source devices declared in the contract"
        if not undeclared
        else f"source devices with no passive/blackbox entry: {', '.join(undeclared)}",
        blocking=True,
    )

    # -- counts (A1.3 baseline) ------------------------------------------
    counts = {
        "devices": len(devices),
        "banks": len([b for b in banks if b]),
        "passives": len(passives),
        "blackboxes": len(blackboxes),
        "groups": len(groups),
    }
    count_drift = {k: (counts[k], expected[k]) for k in expected if counts.get(k) != expected[k]}
    add(
        "counts.baseline",
        "PASS" if not count_drift else "FAIL",
        " / ".join(f"{counts[k]} {k}" for k in ("devices", "banks", "passives", "blackboxes", "groups"))
        + " match the A1 baseline"
        if not count_drift
        else "; ".join(f"{k}: {have} vs expected {want}" for k, (have, want) in count_drift.items()),
        blocking=True,
    )

    # -- A1.3 semantic coverage ------------------------------------------
    unknown_roles = sorted(
        d.get("name", "?") for d in devices if get_role(d.get("role")).id == "unknown"
    )
    invalid_roles = sorted(
        f"{d.get('name', '?')}={d.get('role')!r}"
        for d in devices
        if str(d.get("role") or "").strip().lower() not in ROLES
    )
    add(
        "coverage.roles",
        "PASS" if not unknown_roles and not invalid_roles else "FAIL",
        "all devices have a known role"
        if not unknown_roles and not invalid_roles
        else f"unknown: {', '.join(unknown_roles[:6])}; invalid: {', '.join(invalid_roles[:6])}",
        blocking=True,
    )

    membership = Counter(m for g in groups for m in g.get("members", []))
    refs = _device_refs(data)
    twice = sorted(n for n, c in membership.items() if c > 1)
    absent = sorted(refs - set(membership))
    dangling = sorted(set(membership) - refs)
    duplicate_groups = sorted(n for n, c in Counter(g.get("name") for g in groups).items() if c > 1)
    group_problems = []
    if twice:
        group_problems.append(f"in >1 group: {', '.join(twice[:6])}")
    if absent:
        group_problems.append(f"no group: {', '.join(absent[:6])}")
    if dangling:
        group_problems.append(f"unknown member: {', '.join(dangling[:6])}")
    if duplicate_groups:
        group_problems.append(f"duplicate group names: {', '.join(duplicate_groups)}")
    add(
        "coverage.groups",
        "PASS" if not group_problems else "FAIL",
        "every device/passive/blackbox is in exactly one group"
        if not group_problems
        else "; ".join(group_problems),
        blocking=True,
    )

    semantic_drift = []
    for d in devices:
        device = overlay.get(d.get("name"))
        if device is None:
            continue
        if (device.role or "") != d.get("role"):
            semantic_drift.append(f"{d['name']}: role {device.role!r} → {d.get('role')!r}")
        if (device.group or "") != d.get("group"):
            semantic_drift.append(f"{d['name']}: group {device.group!r} → {d.get('group')!r}")
    add(
        "coverage.semantics_source",
        "PASS" if not semantic_drift else "FAIL",
        "contract role/group equal the overlay"
        if not semantic_drift
        else f"{len(semantic_drift)} drift(s): " + "; ".join(semantic_drift[:5]),
        blocking=True,
    )

    annotation_devices = (
        {d["name"]: d for d in (ctx.annotation or {}).get("devices", [])}
        if ctx.annotation
        else {}
    )
    source_matches = {
        name: device.get("match")
        for name, device in annotation_devices.items()
        if device.get("match")
    }
    contract_matches = {
        obj["name"]: obj.get("match_group")
        for obj in devices + passives + blackboxes
        if obj.get("match_group")
    }
    lost = sorted(set(source_matches) - set(contract_matches))
    changed = sorted(
        name
        for name in set(source_matches) & set(contract_matches)
        if source_matches[name] != contract_matches[name]
    )
    add(
        "coverage.match_group",
        "PASS" if not lost and not changed else "FAIL",
        f"all {len(source_matches)} functional match groups carried as match_group"
        if not lost and not changed
        else f"lost: {lost[:6]}; changed: {changed[:6]}",
        blocking=True,
    )
    bank_mismatch = sorted(
        d["name"] for d in devices if d.get("match") and d.get("bank") and d["match"] != d["bank"]
    )
    add(
        "semantics.match_is_bank",
        "PASS" if not bank_mismatch else "WARN",
        "contract match= mirrors the layout bank"
        if not bank_mismatch
        else f"match= differs from bank for {len(bank_mismatch)} devices",
    )

    no_bank = sorted(d.get("name", "?") for d in devices if not d.get("bank"))
    spec_banks = (ctx.bank_specs or {}).get("banks", {}) if ctx.bank_specs else {}
    spec_members = {
        key: tuple(sorted(value.get("members", []))) for key, value in spec_banks.items()
    }
    unmapped = sorted(b for b in banks if b and b not in spec_banks)
    aliases: list[str] = []
    alias_map: dict[str, str] = {}
    unresolved = []
    for bank in unmapped:
        members = tuple(sorted(d["name"] for d in devices if d.get("bank") == bank))
        match = [key for key, value in spec_members.items() if value == members]
        if match:
            aliases.append(f"{bank} → {match[0]}")
            alias_map[bank] = match[0]
        else:
            unresolved.append(bank)
    alias_targets = set(alias_map.values())
    unused = sorted(set(spec_banks) - set(banks) - alias_targets)
    members_by_bank: dict[str, list[str]] = {}
    for d in devices:
        if d.get("bank"):
            members_by_bank.setdefault(d["bank"], []).append(d["name"])
    member_drift = []
    for bank, members in members_by_bank.items():
        spec = spec_banks.get(bank)
        if spec is None:
            continue
        expected_members = sorted(spec.get("members", []))
        if expected_members and expected_members != sorted(members):
            member_drift.append(
                f"{bank}: bank-specs {expected_members} vs contract {sorted(members)}"
            )
    bank_problems = []
    if no_bank:
        bank_problems.append(f"MOS without bank: {', '.join(no_bank[:6])}")
    if unresolved:
        bank_problems.append(f"bank not in bank-specs: {', '.join(unresolved)}")
    if member_drift:
        bank_problems.append("member drift: " + "; ".join(member_drift[:4]))
    if unresolved or no_bank or member_drift:
        add("coverage.banks", "FAIL", "; ".join(bank_problems), blocking=True)
    else:
        add(
            "coverage.banks",
            "PASS",
            f"{counts['banks']} banks, all mapped to bank-specs"
            + (f"; aliases: {'; '.join(aliases)}" if aliases else ""),
            blocking=True,
        )
    if unused:
        add("coverage.banks_unused", "WARN", f"bank-specs has unmatched keys: {', '.join(unused)}")

    ann_ports = (ctx.annotation or {}).get("ports", []) if ctx.annotation else []
    contract_ports = data.get("ports") or []
    ann_by_name = {p.get("original_name"): p for p in ann_ports}
    con_by_name = {p.get("name"): p for p in contract_ports}
    port_missing = sorted(set(ann_by_name) - set(con_by_name))
    port_extra = sorted(set(con_by_name) - set(ann_by_name))
    port_direction = sorted(
        name
        for name in set(ann_by_name) & set(con_by_name)
        if ann_by_name[name].get("direction") != con_by_name[name].get("direction")
    )
    add(
        "ports.coverage",
        "PASS" if not port_missing and not port_extra and not port_direction else "FAIL",
        f"{len(ann_ports)} module ports carried with matching direction"
        if not port_missing and not port_extra and not port_direction
        else f"missing: {port_missing}; extra: {port_extra}; direction: {port_direction}",
        blocking=True,
    )

    matched_without_group = sorted(
        d.get("name", "?") for d in devices if d.get("matched") and not d.get("match")
    )
    add(
        "coverage.match",
        "PASS" if not matched_without_group else "FAIL",
        "matched devices carry a match group"
        if not matched_without_group
        else f"matched without match=: {', '.join(matched_without_group[:6])}",
        blocking=True,
    )
    singleton_banks = sorted(bank for bank, count in banks.items() if bank and count == 1)
    undeclared_singletons = []
    for bank in singleton_banks:
        spec = spec_banks.get(bank) or spec_banks.get(alias_map.get(bank, ""), {})
        if spec.get("kind") != "output_bank" and not spec.get("singleton"):
            undeclared_singletons.append(bank)
    if undeclared_singletons:
        add(
            "coverage.bank_singleton",
            "WARN",
            f"single-device banks are not marked singleton in bank-specs: "
            f"{', '.join(undeclared_singletons)}",
        )

    # -- A1.3 / A1.6 semantics -------------------------------------------
    well_problems = []
    for d in devices:
        device = overlay.get(d.get("name"))
        if device is None:
            continue
        kind = _model_type(device.model)
        if kind is None:
            well_problems.append(f"{d['name']}: model {device.model!r} has no nfet/pfet token")
        elif kind == "nmos" and d.get("well") != "PW":
            well_problems.append(f"{d['name']}: nmos with well={d.get('well')}")
        elif kind == "pmos" and d.get("well") != "NW":
            well_problems.append(f"{d['name']}: pmos with well={d.get('well')}")
    add(
        "semantics.model_well",
        "PASS" if not well_problems else "FAIL",
        "nmos→PW / pmos→NW for all devices (type from the model, not the name)"
        if not well_problems
        else "; ".join(well_problems[:6]),
        blocking=True,
    )

    sd_bad = sorted(d.get("name", "?") for d in devices if d.get("sd_mode") not in SD_MODES)
    add(
        "semantics.sd_mode",
        "PASS" if not sd_bad else "FAIL",
        "explicit sd_mode on every device"
        if not sd_bad
        else f"missing/invalid: {', '.join(sd_bad[:6])}",
        blocking=True,
    )

    dnw_bad = sorted(d.get("name", "?") for d in devices if d.get("dnw") not in DNW_CLASSES)
    add(
        "semantics.dnw_class",
        "PASS" if not dnw_bad else "WARN",
        "DNW class in {DNW1, DNW2, none}"
        if not dnw_bad
        else f"unknown DNW class: {', '.join(dnw_bad[:6])}",
    )

    passive_missing_status = [
        p.get("name", "?") for p in passives if p.get("review_status") not in REVIEW_STATUSES
    ]
    add(
        "passives.status",
        "PASS" if not passive_missing_status else "FAIL",
        "every passive has a review status"
        if not passive_missing_status
        else f"missing status: {', '.join(passive_missing_status)}",
        blocking=True,
    )
    passive_no_footprint = [
        p.get("name", "?") for p in passives if not p.get("footprint_um") and not p.get("array")
    ]
    add(
        "passives.footprint",
        "PASS" if not passive_no_footprint else "FAIL",
        "every passive has footprint_um or array geometry"
        if not passive_no_footprint
        else f"no footprint: {', '.join(passive_no_footprint)}",
        blocking=True,
    )

    bb_missing = [
        b.get("name", "?")
        for b in blackboxes
        if not b.get("review_status") or not b.get("footprint_um2")
    ]
    add(
        "blackboxes.status",
        "PASS" if not bb_missing else "FAIL",
        "blackboxes carry footprint_um2 + review_status"
        if not bb_missing
        else f"incomplete: {', '.join(bb_missing)}",
        blocking=True,
    )
    placeholders = sorted(b.get("name", "?") for b in blackboxes if b.get("review_status") == "user_confirmed_placeholder")
    if placeholders:
        add(
            "blackboxes.placeholder",
            "WARN",
            f"{', '.join(placeholders)} are user-confirmed placeholders, not LEF/GDS",
        )

    # -- A1.4 ledger ------------------------------------------------------
    unknowns = list(data.get("unknowns") or [])
    assumptions = list(data.get("assumptions") or [])
    prose = [u for u in unknowns if isinstance(u, str)]
    structured = [u for u in unknowns if isinstance(u, dict)]
    malformed = [
        u
        for u in structured
        if not u.get("id") or not u.get("owner") or not u.get("verification")
    ]
    if not unknowns:
        add("ledger.unknowns", "FAIL", "unknowns ledger is empty", blocking=True)
    elif prose or malformed or len(structured) != len(unknowns):
        add(
            "ledger.unknowns",
            "WARN",
            f"{len(prose)} prose / {len(malformed)} malformed entries; "
            "A1.4 asks for U-id + owner + blocking + verification",
        )
    else:
        add("ledger.unknowns", "PASS", f"{len(structured)} structured unknowns")
    open_blocking = [
        u for u in structured if u.get("blocking") and u.get("status") != "closed"
    ]
    if open_blocking:
        add(
            "ledger.blocking_unknowns",
            "FAIL",
            f"{len(open_blocking)} open blocking unknown(s): "
            f"{', '.join(str(u.get('id')) for u in open_blocking)}; "
            "A1 exit requires them closed",
            blocking=True,
        )
    elif any(u.get("blocking") for u in structured):
        add("ledger.blocking_unknowns", "PASS", "all blocking unknowns are closed")
    else:
        add("ledger.blocking_unknowns", "PASS", "no blocking unknowns")
    no_plan = [
        u for u in structured if u.get("blocking") and not u.get("verification")
    ]
    if no_plan:
        add(
            "ledger.blocking_unknowns_plan",
            "FAIL",
            f"{len(no_plan)} blocking unknowns lack a verification plan",
            blocking=True,
        )
    add(
        "ledger.assumptions",
        "PASS" if assumptions else "WARN",
        f"{len(assumptions)} assumptions recorded" if assumptions else "no assumptions recorded",
    )
    decision_refs = [
        ref for ref in (data.get("decision_refs") or []) if isinstance(ref, dict) and ref.get("id")
    ]
    ledger_ids = set()
    root = Path(__file__).resolve().parents[1]
    decisions_file = root / "DECISIONS.md"
    if decisions_file.is_file():
        ledger_ids = set(re.findall(r"^## (D-\d{3})", decisions_file.read_text(encoding="utf-8"), re.M))
    referenced = [ref["id"] for ref in decision_refs]
    unknown_refs = sorted(set(referenced) - ledger_ids) if ledger_ids else []
    if not referenced:
        add(
            "ledger.decisions",
            "WARN",
            "contract references no D-xxx decision; generator choices are not traceable "
            "(docs/15 §A1.4)",
        )
    elif unknown_refs:
        add(
            "ledger.decisions",
            "FAIL",
            f"decision_refs point at ids missing from DECISIONS.md: {', '.join(unknown_refs)}",
            blocking=True,
        )
    else:
        add(
            "ledger.decisions",
            "PASS",
            f"{len(referenced)} decision refs resolved: {', '.join(sorted(set(referenced)))}",
        )

    # -- source review queue ----------------------------------------------
    queue = (ctx.annotation or {}).get("review_queue", []) if ctx.annotation else []
    resolution = {
        entry.get("item"): entry
        for entry in (data.get("review_resolution") or [])
        if isinstance(entry, dict)
    }
    queue_missing = [f"{q.get('kind')}:{q.get('name')}" for q in queue if f"{q.get('kind')}:{q.get('name')}" not in resolution]
    pending = [
        item
        for item, entry in resolution.items()
        if entry.get("status") in {"pending", "", None}
    ]
    if queue_missing:
        add(
            "review.queue",
            "FAIL",
            f"source review items with no resolution entry: {', '.join(queue_missing[:6])}",
            blocking=True,
        )
    elif pending:
        add(
            "review.queue",
            "WARN",
            f"{len(pending)}/{len(resolution)} source review items still pending: "
            f"{', '.join(sorted(pending)[:6])}",
        )
    else:
        add("review.queue", "PASS", f"all {len(resolution)} source review items resolved")

    # -- rules ------------------------------------------------------------
    rule_problems = [k for k in ("source", "source_version") if not rules.get(k)]
    add(
        "rules.provenance",
        "PASS" if not rule_problems else "FAIL",
        f"{rules.get('source')} · {rules.get('source_version')}"
        if not rule_problems
        else f"missing: {', '.join(rule_problems)}",
        blocking=True,
    )
    graded = [k for k in ("grade", "provenance", "confidence") if k in rules]
    if graded:
        add("rules.heuristic_split", "PASS", f"per-rule grade field present: {', '.join(graded)}")
    else:
        add(
            "rules.heuristic_split",
            "WARN",
            "no per-rule grade field; ring/pass_ring values mix PDK facts and heuristics "
            "(docs/14 §, D-021)",
        )

    # -- testbench / non-layout devices -----------------------------------
    leaked = sorted(n for n in names if n.upper() in {"I_BIAS", "CL", "VDD", "VSS"})
    leaked += sorted(d.get("name", "?") for d in devices if d.get("role") in NON_LAYOUT_ROLES)
    add(
        "testbench.excluded",
        "PASS" if not leaked else "FAIL",
        "no supplies, ideal sources or testbench loads in the layout contract"
        if not leaked
        else f"non-layout devices present: {', '.join(sorted(set(leaked)))}",
        blocking=True,
    )

    # -- non-blocking project state (docs/15 §6.2) ------------------------
    semantic = data.get("semantic_source") or {}
    if "PROPOSAL" in str(semantic.get("status", "")).upper():
        add(
            "source.semantic_status",
            "WARN",
            f"overlay is {semantic.get('status')!r}; review is {semantic.get('review')!r}",
        )
    spec_passives = (ctx.bank_specs or {}).get("passives", []) if ctx.bank_specs else []
    draft_passives = sorted(
        p.get("name", "?") for p in spec_passives if str(p.get("status", "")).startswith("draft")
    )
    if draft_passives:
        add(
            "geometry.passive_status",
            "WARN",
            f"{len(draft_passives)}/{len(spec_passives)} passive blocks are draft in bank-specs "
            f"({', '.join(draft_passives)}); the XR_GROUP freeze lives in "
            "passive-banks/XR_GROUP_FROZEN.md, not in bank-specs",
        )
    pending_ports = sorted(
        key
        for key, value in spec_banks.items()
        if ((value.get("ports") or {}).get("status") == "pending")
    )
    if pending_ports:
        add(
            "geometry.ports_pending",
            "WARN",
            f"ports pending for {len(pending_ports)}/{len(spec_banks)} banks; "
            "deferred explicitly, blocking for routing (not A1)",
        )

    status_counts = {
        "mos": _bucket_counts(devices),
        "passive": _bucket_counts(passives),
        "blackbox": _bucket_counts(blackboxes),
    }

    # -- verdict ----------------------------------------------------------
    blocked = bool(missing_required)
    recommendation = _recommend(checks, blocked=blocked)
    input_status = "rejected" if recommendation in {"FAIL", "BLOCKED"} else "pending_owner_acceptance"

    return Acceptance(
        target=ctx.target,
        counts=counts,
        expected=expected,
        checks=checks,
        unknowns=unknowns,
        assumptions=assumptions,
        recommendation=recommendation,
        input_status=input_status,
        status_counts=status_counts,
    )


def _positive(value: Any) -> bool:
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _model_type(model: str | None) -> str | None:
    """Device type from the model name.

    ``Device.mos_type`` only recognises bare ``nmos``/``pmos`` models; SKY130
    uses ``sky130_fd_pr__pfet_g5v0d10v5`` / ``..._nfet_...``.  A1 must compare
    the type that the netlist actually declares, not the instance name.
    """

    name = (model or "").lower()
    if "pfet" in name or "pmos" in name or "pch" in name:
        return "pmos"
    if "nfet" in name or "nmos" in name or "nch" in name:
        return "nmos"
    return None


# ---------------------------------------------------------------------------
# load helpers
# ---------------------------------------------------------------------------


def load_target(
    target_dir: str | Path,
    *,
    root: str | Path,
    owner: str = "unassigned",
    date: str = "",
) -> tuple[dict[str, Any], A1Context]:
    """Load the contract, overlay, bank map and schema for a target directory."""

    target = Path(target_dir)
    repo = Path(root)
    data = json.loads((target / "white-line-input.json").read_text(encoding="utf-8"))
    overlay_path = target / "netlistlabel-overlay/ldo.annotated.sp"
    bank_specs_path = target / "bank-specs.json"
    schema_path = repo / "schemas/white_line_input.schema.json"

    netlist = parse_file(overlay_path) if overlay_path.is_file() else None
    raw_path = target / "ldo.sp"
    raw_netlist = parse_file(raw_path) if raw_path.is_file() else None
    annotation_path = target / "netlistlabel-overlay/annotation.json"
    eval_path = target / "netlistlabel-overlay/eval/eval.json"
    lock = build_input_lock(target, root=repo, owner=owner, date=date)
    ctx = A1Context(
        target=_repo_relative(target, repo),
        overlay_sha256=sha256_file(overlay_path) if overlay_path.is_file() else "",
        lock=lock,
        bank_specs=json.loads(bank_specs_path.read_text(encoding="utf-8"))
        if bank_specs_path.is_file()
        else None,
        schema=json.loads(schema_path.read_text(encoding="utf-8")) if schema_path.is_file() else None,
        netlist=netlist,
        raw_netlist=raw_netlist,
        annotation=json.loads(annotation_path.read_text(encoding="utf-8"))
        if annotation_path.is_file()
        else None,
        eval_report=json.loads(eval_path.read_text(encoding="utf-8"))
        if eval_path.is_file()
        else None,
        annotation_sha256=sha256_file(annotation_path) if annotation_path.is_file() else "",
        eval_sha256=sha256_file(eval_path) if eval_path.is_file() else "",
        overlay_lines=tuple(overlay_path.read_text(encoding="utf-8").splitlines())
        if overlay_path.is_file()
        else (),
    )
    return data, ctx


def run_a1(
    target_dir: str | Path,
    *,
    root: str | Path,
    owner: str = "unassigned",
    date: str = "",
    expected: dict[str, int] | None = None,
) -> tuple[Acceptance, dict[str, Any]]:
    data, ctx = load_target(target_dir, root=root, owner=owner, date=date)
    return evaluate(data, ctx, expected=expected), ctx.lock


# ---------------------------------------------------------------------------
# reports
# ---------------------------------------------------------------------------


def acceptance_markdown(acceptance: Acceptance) -> str:
    counts = acceptance.counts
    lines = [
        f"# A1 input acceptance — {acceptance.target}",
        "",
        f"- stage: **{acceptance.stage}**",
        f"- recommendation: **{acceptance.recommendation}**",
        f"- input_status: `{acceptance.input_status}`",
        f"- counts: {counts.get('devices', 0)} MOS · {counts.get('banks', 0)} banks · "
        f"{counts.get('passives', 0)} passives · {counts.get('blackboxes', 0)} blackboxes · "
        f"{counts.get('groups', 0)} groups",
        "",
    ]
    if acceptance.signed_by:
        signature = acceptance.signed_by
        lines.append(
            f"- signed: **{signature.get('owner')}** on {signature.get('date')} "
            f"(lock `{str(signature.get('lock_sha256', ''))[:16]}…`; "
            f"open items: {', '.join(signature.get('open_items') or []) or 'none'})"
        )
    labels = {"mos": "MOS", "passive": "Passive", "blackbox": "Blackbox"}
    lines += [
        "",
        "## Review status",
        "",
        "| object | proposal | sampled | confirmed | placeholder |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for key in ("mos", "passive", "blackbox"):
        row = acceptance.status_counts.get(key, {})
        lines.append(
            f"| {labels[key]} | "
            + " | ".join(str(row.get(bucket, 0)) for bucket in _STATUS_BUCKETS)
            + " |"
        )
    lines += [
        "",
        "## Checks",
        "",
        "| id | status | blocking | evidence |",
        "| --- | --- | --- | --- |",
    ]
    for check in acceptance.checks:
        lines.append(
            f"| `{check.id}` | {check.status} | {'yes' if check.blocking else 'no'} | "
            f"{check.evidence.replace('|', '/')} |"
        )
    lines += ["", "## Blocking", ""]
    lines += [f"- `{c.id}`: {c.evidence}" for c in acceptance.blocking] or ["- none"]
    lines += ["", "## Warnings (non-blocking)", ""]
    lines += [f"- `{c.id}`: {c.evidence}" for c in acceptance.warnings] or ["- none"]
    lines += ["", "## Unknowns", ""]
    lines += [f"- {u}" for u in acceptance.unknowns] or ["- none"]
    lines += ["", "## Assumptions", ""]
    lines += [f"- {a}" for a in acceptance.assumptions] or ["- none"]
    lines += [
        "",
        "## Not claimed",
        "",
        "- not DRC/LVS/PEX; A1 checks input completeness, not manufacturing legality;",
        "- checker cannot approve the gate: only the owner sets `accepted_for_geometry`.",
        "",
    ]
    return "\n".join(lines)


_STATUS_CLASS = {
    "PASS": "ok",
    "INFO": "muted",
    "WARN": "warn",
    "WAIVED": "muted",
    "FAIL": "bad",
    "BLOCKED": "bad",
}


def _esc(text: Any) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("|", "/")
    )


def packet_html(acceptance: Acceptance, lock: dict[str, Any]) -> str:
    """One-page review packet (docs/15 §A1.7).  Self-contained, no scripts."""

    counts = acceptance.counts
    expected = acceptance.expected
    verdict = acceptance.recommendation
    verdict_class = {"PASS": "ok", "CONDITIONAL_PASS": "warn"}.get(verdict, "bad")

    check_rows = "\n".join(
        f"<tr><td><code>{_esc(c.id)}</code></td>"
        f'<td><span class="pill {_STATUS_CLASS.get(c.status, "muted")}">{c.status}</span></td>'
        f"<td>{'yes' if c.blocking else 'no'}</td><td>{_esc(c.evidence)}</td></tr>"
        for c in acceptance.checks
    )
    count_rows = "\n".join(
        f"<tr><td>{_esc(key)}</td><td class='num'>{counts.get(key, 0)}</td>"
        f"<td class='num'>{expected.get(key, '—')}</td></tr>"
        for key in ("devices", "banks", "passives", "blackboxes", "groups")
    )
    source_rows = "\n".join(
        f"<tr><td><code>{_esc(s['id'])}</code></td><td>{_esc(s['path'])}</td>"
        f"<td><code>{_esc((s.get('sha256') or 'missing')[:16])}…</code></td>"
        f"<td>{'required' if s['required'] else 'optional'}</td></tr>"
        for s in lock.get("sources", [])
    )
    unknown_items = "".join(f"<li>{_esc(u)}</li>" for u in acceptance.unknowns) or "<li>none</li>"
    assumption_items = (
        "".join(f"<li>{_esc(a)}</li>" for a in acceptance.assumptions) or "<li>none</li>"
    )
    blocking_items = (
        "".join(f"<li><code>{_esc(c.id)}</code> — {_esc(c.evidence)}</li>" for c in acceptance.blocking)
        or "<li>none</li>"
    )
    warning_items = (
        "".join(f"<li><code>{_esc(c.id)}</code> — {_esc(c.evidence)}</li>" for c in acceptance.warnings)
        or "<li>none</li>"
    )
    decisions = sorted({m for c in acceptance.checks for m in re.findall(r"D-\d{3}", c.evidence)})
    labels = {"mos": "MOS", "passive": "Passive", "blackbox": "Blackbox"}
    status_rows = "\n".join(
        f"<tr><td>{labels[key]}</td>"
        + "".join(
            f"<td class='num'>{acceptance.status_counts.get(key, {}).get(bucket, 0)}</td>"
            for bucket in _STATUS_BUCKETS
        )
        + "</tr>"
        for key in ("mos", "passive", "blackbox")
    )
    signature = acceptance.signed_by or {}
    if signature:
        open_items = signature.get("open_items") or []
        owner_note = (
            f"<b>已签字：accepted_for_geometry</b> · owner {_esc(signature.get('owner', '?'))}"
            f" · date {_esc(signature.get('date', '?'))}"
            f" · open items: {_esc(', '.join(open_items) or 'none')}"
            f"<br><span class=\"sub\">lock sha256 {_esc(str(signature.get('lock_sha256', ''))[:16])}…"
            " · 签字只覆盖 A1 输入，不覆盖几何或 DRC/LVS/PEX</span>"
        )
        decision_request = "阶段门已由 owner 签署；如输入变化，`--check` 会失败并需要重跑。"
        signature_block = (
            f"<b>Owner 签字</b>：{_esc(signature.get('owner', ''))}"
            f" · {_esc(signature.get('date', ''))}"
            f" · input_status <code>{_esc(acceptance.input_status)}</code>"
        )
    else:
        owner_note = (
            "<b>推荐结论：" + _esc(verdict) + "</b>"
            + f" · input_status <code>{_esc(acceptance.input_status)}</code><br>"
            + '<span class="sub">待 owner 决定：accept / conditional accept / reject。'
            "检查器只给证据，不签阶段门。</span>"
        )
        decision_request = "待决：accept / conditional accept / reject。"
        signature_block = (
            "<b>Owner 签字</b>：<br>"
            "accept <span></span> conditional accept <span></span> reject <span></span><br>"
            "owner <span></span> date <span></span>"
        )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>A1 输入验收 — {_esc(acceptance.target)}</title>
<style>
  :root {{ --paper:#fff; --muted:#64748b; --line:#e2e8f0; --ink:#0f172a; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:#f8fafc; color:var(--ink);
    font:15px/1.55 system-ui,-apple-system,"Segoe UI","Noto Sans SC",sans-serif; }}
  main {{ max-width:1100px; margin:0 auto; padding:32px 24px 56px; }}
  h1 {{ font-size:26px; margin:0 0 6px; letter-spacing:-.01em; }}
  h2 {{ font-size:17px; margin:30px 0 10px; }}
  .sub {{ color:var(--muted); margin:0; }}
  .banner {{ border-radius:12px; padding:14px 18px; margin:18px 0 8px; border:1px solid var(--line); background:var(--paper); }}
  .banner.ok {{ background:#ecfdf5; border-color:#a7f3d0; }}
  .banner.warn {{ background:#fffbeb; border-color:#fde68a; }}
  .banner.bad {{ background:#fef2f2; border-color:#fecaca; }}
  .banner b {{ font-size:18px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; }}
  .card {{ background:var(--paper); border:1px solid var(--line); border-radius:12px; padding:12px 14px; }}
  .card .k {{ color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.06em; }}
  .card .v {{ font-size:19px; font-weight:650; margin-top:2px; }}
  .panel {{ background:var(--paper); border:1px solid var(--line); border-radius:12px; padding:6px 14px; overflow:auto; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th,td {{ text-align:left; padding:7px 9px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.04em; }}
  td.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  code {{ font:12px ui-monospace,Menlo,monospace; background:#f1f5f9; padding:1px 5px; border-radius:4px; }}
  .pill {{ display:inline-block; font:11px/1.6 ui-monospace,monospace; padding:0 7px; border-radius:999px; border:1px solid var(--line); }}
  .pill.ok {{ background:#ecfdf5; border-color:#a7f3d0; color:#065f46; }}
  .pill.warn {{ background:#fffbeb; border-color:#fde68a; color:#92400e; }}
  .pill.bad {{ background:#fef2f2; border-color:#fecaca; color:#991b1b; }}
  .pill.muted {{ background:#f8fafc; color:#475569; }}
  .cols {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
  .sign {{ margin-top:18px; border:1px dashed #cbd5e1; border-radius:12px; padding:14px 18px; }}
  .sign span {{ display:inline-block; min-width:220px; border-bottom:1px solid #94a3b8; margin:0 8px; }}
  ul {{ margin:6px 0 6px 20px; padding:0; }}
  li {{ margin:3px 0; }}
  footer {{ margin-top:36px; color:var(--muted); font-size:12px; border-top:1px solid var(--line); padding-top:10px; }}
  @media (max-width:800px) {{ .cols {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<main>
<h1>A1 输入验收 — {_esc(acceptance.target)}</h1>
<p class="sub">阶段门 A1 · 目标 {_esc(acceptance.target)} · owner {_esc(lock.get('owner', 'unassigned'))} · date {_esc(lock.get('date', ''))} · 检查器版本 {A1_FORMAT}</p>

<div class="banner {verdict_class}">
  {owner_note}
</div>

<div class="grid">
  <div class="card"><div class="k">MOS</div><div class="v">{counts.get('devices', 0)} / {expected.get('devices', '—')}</div></div>
  <div class="card"><div class="k">Banks</div><div class="v">{counts.get('banks', 0)} / {expected.get('banks', '—')}</div></div>
  <div class="card"><div class="k">Passives</div><div class="v">{counts.get('passives', 0)} / {expected.get('passives', '—')}</div></div>
  <div class="card"><div class="k">Blackboxes</div><div class="v">{counts.get('blackboxes', 0)} / {expected.get('blackboxes', '—')}</div></div>
  <div class="card"><div class="k">Groups</div><div class="v">{counts.get('groups', 0)} / {expected.get('groups', '—')}</div></div>
</div>

<h2>覆盖计数</h2>
<div class="panel"><table>
  <thead><tr><th>Item</th><th class="num">当前</th><th class="num">A1 基线</th></tr></thead>
  <tbody>{count_rows}</tbody>
</table></div>

<h2>状态表</h2>
<div class="panel"><table>
  <thead><tr><th>对象</th><th class="num">proposal</th><th class="num">sampled</th><th class="num">confirmed</th><th class="num">placeholder</th></tr></thead>
  <tbody>{status_rows}</tbody>
</table></div>
<p class="note">{decision_request}</p>

<h2>Source identity</h2>
<div class="panel"><table>
  <thead><tr><th>ID</th><th>Path</th><th>sha256</th><th>Gate</th></tr></thead>
  <tbody>{source_rows}</tbody>
</table></div>

<div class="cols">
  <section>
    <h2>Blocking</h2>
    <div class="panel"><ul>{blocking_items}</ul></div>
  </section>
  <section>
    <h2>Non-blocking / warnings</h2>
    <div class="panel"><ul>{warning_items}</ul></div>
  </section>
</div>

<div class="cols">
  <section>
    <h2>Unknowns</h2>
    <div class="panel"><ul>{unknown_items}</ul></div>
  </section>
  <section>
    <h2>Assumptions</h2>
    <div class="panel"><ul>{assumption_items}</ul></div>
  </section>
</div>

<h2>Decision cards</h2>
<div class="panel"><p>
  {('引用：' + ', '.join(decisions)) if decisions else '本契约未引用 D-xxx；§A1.4 要求生成器中的非事实选择可追溯。'}
  完整决策见 <a href="../../DECISIONS.md">DECISIONS.md</a>；阶段门见 <a href="../../docs/15-a1-input-acceptance.md">docs/15</a>。
</p></div>

<h2>Checks</h2>
<div class="panel"><table>
  <thead><tr><th>ID</th><th>Status</th><th>Blocking</th><th>Evidence</th></tr></thead>
  <tbody>{check_rows}</tbody>
</table></div>

<div class="sign">
  {signature_block}
</div>

<footer>
由 <code>tools/check_a1_input.py</code> 生成（{A1_FORMAT}）。A1 只检查输入完整性，不生成几何，不是 DRC/LVS/PEX。
</footer>
</main>
</body>
</html>
"""


def write_acceptance(
    acceptance: Acceptance,
    lock: dict[str, Any],
    *,
    out_dir: str | Path,
    packet_path: str | Path,
) -> dict[str, Path]:
    """Write acceptance JSON/MD and the HTML packet.  Returns the paths."""

    out = Path(out_dir)
    packet = Path(packet_path)
    out.mkdir(parents=True, exist_ok=True)
    packet.parent.mkdir(parents=True, exist_ok=True)
    html = packet_html(acceptance, lock)
    packet.write_text(html, encoding="utf-8")
    acceptance.artifacts = {"packet_sha256": sha256_bytes(html.encode("utf-8"))}

    json_path = out / "annotation-acceptance.json"
    md_path = out / "annotation-acceptance.md"
    lock_path = out / "input-lock.json"
    json_path.write_text(
        json.dumps(acceptance.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    md_path.write_text(acceptance_markdown(acceptance), encoding="utf-8")
    lock_path.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"json": json_path, "markdown": md_path, "lock": lock_path, "packet": packet}


def verify_artifacts(
    acceptance: Acceptance,
    lock: dict[str, Any],
    *,
    out_dir: str | Path,
    packet_path: str | Path,
) -> list[str]:
    """Recompute the acceptance artifacts and report every drift.

    Covers what ``--check`` must not trust: the check list, the markdown, the
    packet bytes and the lock hashes.  A signed acceptance is re-signed from the
    committed ``signed_by`` block before comparing, so a signature is not drift.
    """

    out = Path(out_dir)
    packet = Path(packet_path)
    json_path = out / "annotation-acceptance.json"
    md_path = out / "annotation-acceptance.md"
    lock_path = out / "input-lock.json"
    problems: list[str] = []

    for path, label in (
        (json_path, "annotation-acceptance.json"),
        (md_path, "annotation-acceptance.md"),
        (lock_path, "input-lock.json"),
        (packet, "a1-review-packet.html"),
    ):
        if not path.is_file():
            problems.append(f"missing {label}")
    if problems:
        return problems

    committed = json.loads(json_path.read_text(encoding="utf-8"))
    if committed.get("signed_by"):
        acceptance = copy.copy(acceptance)
        acceptance.signed_by = dict(committed["signed_by"])
        acceptance.input_status = committed.get("input_status", acceptance.input_status)
    elif committed.get("input_status") != acceptance.input_status:
        problems.append(
            f"input_status drifted: {committed.get('input_status')} vs {acceptance.input_status}"
        )

    recomputed = acceptance.to_dict()
    for key in ("counts", "recommendation", "checks", "status_counts"):
        if committed.get(key) != recomputed.get(key):
            problems.append(f"annotation-acceptance.json drifted at {key!r}")
    if committed.get("input_status") != acceptance.input_status:
        problems.append("annotation-acceptance.json input_status is stale")
    if committed.get("signed_by") != acceptance.signed_by:
        problems.append("annotation-acceptance.json signed_by is stale")

    committed_lock = json.loads(lock_path.read_text(encoding="utf-8"))
    committed_sources = {
        (s.get("id"), s.get("path"), s.get("sha256")) for s in committed_lock.get("sources", [])
    }
    current_sources = {
        (s.get("id"), s.get("path"), s.get("sha256")) for s in lock.get("sources", [])
    }
    if committed_sources != current_sources:
        problems.append("input-lock.json source hashes are stale")

    expected_packet = packet_html(acceptance, committed_lock).encode("utf-8")
    if packet.read_bytes() != expected_packet:
        problems.append("a1-review-packet.html does not match the current renderer/inputs")
    stored_packet = (committed.get("artifacts") or {}).get("packet_sha256")
    if stored_packet and stored_packet != sha256_bytes(expected_packet):
        problems.append("annotation-acceptance.json packet_sha256 is stale")

    expected_markdown = acceptance_markdown(acceptance)
    if md_path.read_text(encoding="utf-8") != expected_markdown:
        problems.append("annotation-acceptance.md is stale")

    return problems
