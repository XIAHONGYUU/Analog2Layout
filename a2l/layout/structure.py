"""A2 structure contract: entities, IDs, aliases, states and structural checks.

A2 sits between A1 input acceptance and A3 primitive/bank geometry.  It does
not draw or place anything.  It normalizes the *structure* that later stages
consume:

- module / block / bank / device / passive / blackbox IDs;
- parent/child containment (DNW1, PASS_XM61, DNW2);
- canonical bank names and aliases (``NMOS_5X0.5_BANK`` -> ``PASS_XM61``);
- one state vocabulary from :mod:`a2l.layout.contracts`;
- singleton banks and the transitional ``match == bank`` invariant.

The checker is independent of the generators: it reads the committed JSON
artifacts and recomputes coverage/consistency.  It never approves a stage; the
owner signs A2 separately.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from .contracts import State

STRUCTURE_FORMAT = "a2l-structure/0.1"
CHECK_FORMAT = "a2l-structure-check/0.1"

KNOWN_STATES = tuple(state.value for state in State)

#: Legacy labels still present in bank-specs / freeze records.  They are kept
#: as ``legacy_state`` but never used as the canonical state.
LEGACY_STATE_MAP = {
    "draft_frozen_geometry": "draft",
    "frozen_for_now": "frozen_structural",
    "placeholder": "draft",
    "draft": "draft",
    "exploratory": "exploratory",
    "frozen_structural": "frozen_structural",
    "verified_selected_rules": "verified_selected_rules",
    "superseded": "superseded",
}

#: D-034: canonical pass-bank key and its compatibility alias.
DEFAULT_ALIASES = {"NMOS_5X0.5_BANK": "PASS_XM61"}


class StructureError(ValueError):
    """Raised when the structure artifacts cannot be interpreted."""


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str  # error | warning | info
    message: str
    subject: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "subject": self.subject,
        }


@dataclass
class StructureReport:
    module: str
    issues: list[Issue] = field(default_factory=list)

    def add(self, code: str, severity: str, message: str, subject: str | None = None) -> None:
        self.issues.append(Issue(code=code, severity=severity, message=message, subject=subject))

    @property
    def errors(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def infos(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "info"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": CHECK_FORMAT,
            "module": self.module,
            "ok": self.ok,
            "errors": [issue.to_dict() for issue in self.errors],
            "warnings": [issue.to_dict() for issue in self.warnings],
            "infos": [issue.to_dict() for issue in self.infos],
            "checks": [issue.to_dict() for issue in self.issues],
        }

    def to_markdown(self) -> str:
        lines = [
            f"# A2 structure check — {self.module}",
            "",
            f"- result: **{'PASS' if self.ok else 'FAIL'}**",
            f"- errors: {len(self.errors)} · warnings: {len(self.warnings)} · infos: {len(self.infos)}",
            "",
            "| severity | code | subject | finding |",
            "| --- | --- | --- | --- |",
        ]
        for issue in self.issues:
            lines.append(
                f"| {issue.severity} | `{issue.code}` | {issue.subject or ''} | {issue.message} |"
            )
        return "\n".join(lines) + "\n"


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _repo_relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def _load(path: str | Path) -> dict[str, Any]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StructureError(f"cannot read {path}: {exc}") from exc


def map_state(value: Any) -> tuple[str | None, str | None]:
    """Map a raw status to the canonical ``State`` vocabulary.

    Returns ``(canonical_state, legacy_label)``.  A value already in the
    canonical vocabulary returns ``(value, None)``.  An unknown value returns
    ``(None, value)`` so the checker can report it.
    """
    if value is None:
        return None, None
    text = str(value)
    if text in KNOWN_STATES:
        return text, None
    if text in LEGACY_STATE_MAP:
        return LEGACY_STATE_MAP[text], text
    return None, text


def canonical_bank(raw: Any, aliases: Mapping[str, str]) -> str | None:
    if raw is None:
        return None
    text = str(raw)
    return aliases.get(text, text)


def _source(path: str | Path | None, root: Path) -> dict[str, Any] | None:
    if path is None:
        return None
    path = Path(path)
    return {
        "path": _repo_relative(path, root),
        "sha256": sha256_file(path) if path.exists() else None,
    }


def apply_metadata(specs: dict, metadata: dict) -> dict[str, str]:
    """Attach draft annotations only to the in-memory copy of signed specs."""
    groups = {"banks", "passives", "blackboxes"}
    if not isinstance(metadata, dict) or set(metadata) - groups - {"geometry_source", "primitive_recipe"}:
        raise StructureError("unexpected A2 metadata")
    aliases = {}
    for group in sorted(groups):
        items = specs[group] if group == "banks" else {i["name"]: i for i in specs[group]}
        records = metadata.get(group)
        if not isinstance(records, dict) or records.keys() != items.keys():
            raise StructureError(f"A2 metadata IDs differ from signed {group}")
        allowed = {"state"}
        if group == "banks":
            allowed.update(("aliases", "singleton", "singleton_reason"))
        for key, item in items.items():
            row = records[key]
            if (not isinstance(row, dict) or set(row) - allowed or row.keys() & item.keys()
                    or row.get("state") != "draft" or map_state(item["status"])[0] != "draft"
                    or not isinstance(row.get("singleton", False), bool)
                    or not isinstance(row.get("aliases", []), list)):
                raise StructureError(f"invalid draft metadata for {key}")
            for alias in row.get("aliases", []):
                if not isinstance(alias, str) or not alias.strip() or alias in aliases or alias in specs["banks"]:
                    raise StructureError(f"invalid or duplicate alias for {key}")
                aliases[alias] = key
            item.update(row)
    if any(aliases.get(a) != target for a, target in DEFAULT_ALIASES.items()):
        raise StructureError("missing or conflicting pass-bank alias")
    return aliases


def build_structure(
    input_path: str | Path,
    bank_specs_path: str | Path,
    *,
    placement_path: str | Path | None = None,
    root: str | Path | None = None,
) -> dict[str, Any]:
    """Build the A2 structure document from the committed input artifacts."""
    root = Path(root) if root is not None else Path.cwd()
    data = _load(input_path)
    specs = _load(bank_specs_path)
    placement = _load(placement_path) if placement_path else None

    metadata_path = Path(bank_specs_path).with_name("a2-metadata.json")
    aliases = apply_metadata(specs, _load(metadata_path))

    devices: list[dict[str, Any]] = []
    for device in data.get("devices", []) or []:
        raw_bank = device.get("bank") or device.get("match")
        bank = canonical_bank(raw_bank, aliases)
        devices.append(
            {
                "id": str(device.get("name")),
                "bank": bank,
                "raw_bank": raw_bank,
                "match": device.get("match"),
                "match_group": device.get("match_group"),
                "matched": bool(device.get("matched")),
                "role": device.get("role"),
            }
        )
    by_name = {device["id"]: device for device in devices}

    banks: list[dict[str, Any]] = []
    for key, bank in (specs.get("banks") or {}).items():
        canonical = canonical_bank(key, aliases) or str(key)
        members = [str(name) for name in bank.get("members", []) or []]
        state, legacy = map_state(bank["status"])
        kind = str(bank.get("kind") or "mos_bank")
        bank_aliases = [] if key == canonical else [str(key)]
        bank_aliases.extend(str(alias) for alias in bank.get("aliases", []) or [] if str(alias) != canonical)
        match_groups = sorted(
            {
                by_name[name]["match_group"]
                for name in members
                if name in by_name and by_name[name].get("match_group")
            }
        )
        banks.append(
            {
                "id": canonical,
                "kind": kind,
                "well": "NW" if str(bank.get("type")).upper() == "PMOS" else "PW",
                "block": "PASS_XM61_BLOCK" if canonical == "PASS_XM61" else "DNW1",
                "members": members,
                "state": state,
                "legacy_state": legacy,
                "singleton": bool(bank.get("singleton", False)),
                "singleton_expected": len(members) == 1,
                "aliases": sorted(set(bank_aliases)),
                "match_groups": match_groups,
            }
        )

    passives: list[dict[str, Any]] = []
    for passive in specs.get("passives", []) or []:
        state, legacy = map_state(passive["status"])
        passives.append(
            {
                "id": str(passive.get("name")),
                "kind": "passive",
                "block": "DNW1",
                "state": state,
                "legacy_state": legacy,
            }
        )

    blackboxes: list[dict[str, Any]] = []
    for blackbox in specs.get("blackboxes", []) or []:
        state, legacy = map_state(blackbox["status"])
        blackboxes.append(
            {
                "id": str(blackbox.get("name")),
                "kind": "blackbox",
                "block": "DNW1",
                "state": state,
                "legacy_state": legacy,
            }
        )

    banks_by_block: dict[str, list[str]] = {"DNW1": [], "PASS_XM61_BLOCK": []}
    for bank in banks:
        banks_by_block.setdefault(bank["block"], []).append(bank["id"])

    blocks = [
        {
            "id": "DNW1",
            "kind": "dnw",
            "parent": None,
            "banks": sorted(banks_by_block.get("DNW1", [])),
            "passives": sorted(item["id"] for item in passives),
            "blackboxes": sorted(item["id"] for item in blackboxes),
        },
        {
            "id": "PASS_XM61_BLOCK",
            "kind": "pass_bank",
            "parent": None,
            "banks": sorted(banks_by_block.get("PASS_XM61_BLOCK", [])),
            "passives": [],
            "blackboxes": [],
        },
        {
            "id": "DNW2",
            "kind": "dnw",
            "parent": "PASS_XM61_BLOCK",
            "banks": [],
            "passives": [],
            "blackboxes": [],
        },
    ]

    return {
        "format": STRUCTURE_FORMAT,
        "module": str(data.get("module")),
        "source": {
            "input": _source(input_path, root),
            "bank_specs": _source(bank_specs_path, root),
            "a2_metadata": _source(metadata_path, root),
            "placement": _source(placement_path, root) if placement_path else None,
        },
        "blocks": blocks,
        "banks": banks,
        "devices": devices,
        "passives": passives,
        "blackboxes": blackboxes,
        "aliases": dict(sorted(aliases.items())),
        "state_map": dict(LEGACY_STATE_MAP),
        "notes": [
            "A2 normalizes structure only; it does not place or draw geometry.",
            "match == bank is a transitional invariant; match_group is the electrical match group.",
            "accepted_for_geometry is an A1 input status, not an artifact State.",
        ],
    }


def check_structure(
    structure: Mapping[str, Any],
    *,
    placement: Mapping[str, Any] | None = None,
) -> StructureReport:
    """Independent structural checks.  No geometry is trusted or recomputed."""
    report = StructureReport(module=str(structure.get("module")))
    banks = {str(bank.get("id")): bank for bank in structure.get("banks", []) or []}
    devices = list(structure.get("devices", []) or [])
    blocks = {str(block.get("id")): block for block in structure.get("blocks", []) or []}
    aliases = {str(k): str(v) for k, v in (structure.get("aliases") or {}).items()}

    if structure.get("format") != STRUCTURE_FORMAT:
        report.add("structure.format", "error", f"unexpected format: {structure.get('format')!r}")
    if not structure.get("module"):
        report.add("structure.module", "error", "module is missing")

    # -- ids -------------------------------------------------------------
    ids: list[str] = []
    for collection, label in (
        (structure.get("blocks", []), "block"),
        (structure.get("banks", []), "bank"),
        (devices, "device"),
        (structure.get("passives", []), "passive"),
        (structure.get("blackboxes", []), "blackbox"),
    ):
        for item in collection or []:
            ident = str(item.get("id"))
            if ident in ids:
                report.add("structure.ids_unique", "error", f"duplicate {label} id: {ident}", ident)
            ids.append(ident)

    if {k: v.get("parent") for k, v in blocks.items()} != {
        "DNW1": None, "PASS_XM61_BLOCK": None, "DNW2": "PASS_XM61_BLOCK"
    }:
        report.add("structure.parent_child", "error", "unexpected LDO block hierarchy")
    for key in ("banks", "passives", "blackboxes"):
        for item in structure.get(key, []):
            parent = "PASS_XM61_BLOCK" if item["id"] == "PASS_XM61" else "DNW1"
            if item.get("block") != parent:
                report.add("structure.block_members", "error", "invalid LDO parent", item["id"])
    for alias, target in aliases.items():
        if not alias or alias in banks or target not in banks:
            report.add("structure.alias", "error", f"invalid alias {alias} -> {target}", alias)
    for block_id, block in blocks.items():
        for key in ("banks", "passives", "blackboxes"):
            expected = sorted(str(i.get("id")) for i in structure.get(key, [])
                              if i.get("block") == block_id)
            if sorted(block.get(key, [])) != expected:
                report.add("structure.block_members", "error",
                           f"{block_id} {key} disagree with child ownership", block_id)

    # -- alias / device coverage ----------------------------------------
    assigned: dict[str, list[str]] = {bank_id: [] for bank_id in banks}
    for device in devices:
        name = str(device.get("id"))
        bank_id = canonical_bank(device.get("bank"), aliases) or str(device.get("bank"))
        if bank_id not in banks:
            report.add(
                "structure.device_bank_coverage",
                "error",
                f"device {name} maps to unknown bank {bank_id!r}",
                name,
            )
            continue
        assigned[bank_id].append(name)
        raw_match = device.get("match")
        if raw_match is not None:
            match_bank = canonical_bank(raw_match, aliases)
            if match_bank != bank_id:
                report.add(
                    "structure.match_bank_separation",
                    "error",
                    f"device {name}: match {raw_match!r} resolves to {match_bank!r}, "
                    f"but bank is {bank_id!r}",
                    name,
                )

    for bank_id, bank in banks.items():
        expected = {str(name) for name in bank.get("members", []) or []}
        actual = set(assigned.get(bank_id, []))
        if expected != actual or len(expected) != len(bank["members"]):
            missing = sorted(expected - actual)
            extra = sorted(actual - expected)
            report.add(
                "structure.device_bank_coverage",
                "error",
                f"bank {bank_id} member mismatch or duplicates: missing={missing}, extra={extra}",
                bank_id,
            )

    # -- block coverage --------------------------------------------------
    for bank_id, bank in banks.items():
        block_id = str(bank.get("block"))
        if block_id not in blocks:
            report.add(
                "structure.bank_block_coverage",
                "error",
                f"bank {bank_id} references unknown block {block_id!r}",
                bank_id,
            )
        elif bank_id not in {str(item) for item in blocks[block_id].get("banks", []) or []}:
            report.add(
                "structure.bank_block_coverage",
                "error",
                f"block {block_id} does not list bank {bank_id}",
                bank_id,
            )

    for collection, code in (
        (structure.get("passives", []), "structure.passive_block_coverage"),
        (structure.get("blackboxes", []), "structure.blackbox_block_coverage"),
    ):
        for item in collection or []:
            block_id = str(item.get("block"))
            if block_id not in blocks:
                report.add(code, "error", f"{item.get('id')} references unknown block {block_id!r}", str(item.get("id")))

    # -- singleton -------------------------------------------------------
    for bank_id, bank in banks.items():
        if str(bank.get("kind")) != "mos_bank":
            continue
        singleton = bool(bank.get("singleton"))
        expected = len(bank["members"]) == 1
        if bank.get("singleton_expected") is not expected:
            report.add("structure.singleton", "error", "singleton count disagrees with members", bank_id)
        if expected and not singleton:
            report.add(
                "structure.singleton",
                "error",
                f"single-device bank {bank_id} is not marked singleton",
                bank_id,
            )
        if singleton and not expected:
            report.add(
                "structure.singleton",
                "error",
                f"bank {bank_id} is marked singleton but has {len(bank.get('members', []) or [])} members",
                bank_id,
            )

    # -- state vocabulary ------------------------------------------------
    for collection, label in (
        (structure.get("banks", []), "bank"),
        (structure.get("passives", []), "passive"),
        (structure.get("blackboxes", []), "blackbox"),
    ):
        for item in collection or []:
            state = item.get("state")
            if state not in KNOWN_STATES:
                report.add(
                    "structure.state_vocabulary",
                    "error",
                    f"{label} {item.get('id')} has invalid state {state!r} "
                    f"(legacy={item.get('legacy_state')!r})",
                    str(item.get("id")),
                )
            if item.get("legacy_state") == "placeholder":
                report.add(
                    "structure.state_vocabulary",
                    "info",
                    f"{label} {item.get('id')} uses placeholder legacy state; mapped to draft",
                    str(item.get("id")),
                )

    # -- parent / child --------------------------------------------------
    for block_id, block in blocks.items():
        parent = block.get("parent")
        if parent is not None and str(parent) not in blocks:
            report.add(
                "structure.parent_child",
                "error",
                f"block {block_id} has unknown parent {parent!r}",
                block_id,
            )
    for block_id, block in blocks.items():
        seen: set[str] = set()
        cursor = block
        while cursor is not None:
            parent = cursor.get("parent")
            if parent is None:
                break
            parent_id = str(parent)
            if parent_id in seen:
                report.add("structure.parent_child", "error", f"block cycle at {block_id}", block_id)
                break
            seen.add(parent_id)
            cursor = blocks.get(parent_id)

    # -- placement structural consistency --------------------------------
    if placement is not None:
        boxes = {str(box.get("id")): box for box in placement.get("boxes", []) or []}
        if (len(boxes) != len(placement["boxes"]) or "DNW1" not in boxes
                or boxes["DNW1"].get("parent") is not None):
            report.add("structure.placement_consistency", "error", "duplicate boxes or invalid DNW1")
        for bank_id, bank in banks.items():
            if bank_id == "PASS_XM61":
                box = boxes.get("PASS_XM61")
                if box is None:
                    report.add("structure.placement_consistency", "error", "placement has no PASS_XM61 box", bank_id)
                elif box.get("parent") is not None:
                    report.add(
                        "structure.placement_consistency",
                        "error",
                        "PASS_XM61 must be a top-level block",
                        bank_id,
                    )
                continue
            well = str(bank.get("well") or "")
            box_id = f"{bank_id}_{well}" if well else bank_id
            box = boxes.get(box_id)
            if box is None:
                report.add(
                    "structure.placement_consistency",
                    "error",
                    f"placement has no well box {box_id} for bank {bank_id}",
                    bank_id,
                )
            elif box.get("parent") != "DNW1":
                report.add(
                    "structure.placement_consistency",
                    "error",
                    f"placement well {box_id} is not under DNW1",
                    bank_id,
                )
        dnw2 = boxes.get("DNW2")
        for key, kind in (("passives", "passive"), ("blackboxes", "blackbox")):
            expected = {i["id"]: i.get("block") for i in structure.get(key, [])}
            actual = {i: b.get("parent") for i, b in boxes.items() if b.get("kind") == kind}
            if actual != expected:
                report.add("structure.placement_consistency", "error", f"{key} or parents differ from placement")
        if dnw2 is None or dnw2.get("parent") != "PASS_XM61":
            report.add("structure.placement_consistency", "error", "DNW2 must be under PASS_XM61")

    # -- no geometry / provenance ---------------------------------------
    for bank_id, bank in banks.items():
        if any(key in bank for key in ("x", "y", "w", "h")):
            report.add(
                "structure.no_geometry",
                "error",
                f"bank {bank_id} carries geometry coordinates in the A2 structure",
                bank_id,
            )
    source = structure.get("source") or {}
    for key in ("input", "bank_specs", "a2_metadata"):
        item = source.get(key) or {}
        if not item.get("path") or not item.get("sha256"):
            report.add("structure.source_provenance", "error", f"missing source path/hash for {key}")

    report.add(
        "structure.summary",
        "info",
        f"{len(devices)} devices · {len(banks)} banks · {len(structure.get('passives', []) or [])} "
        f"passives · {len(structure.get('blackboxes', []) or [])} blackboxes · {len(blocks)} blocks",
    )
    match_groups = sorted(
        {
            str(device.get("match_group"))
            for device in devices
            if device.get("match_group")
        }
    )
    report.add(
        "structure.match_groups",
        "info",
        f"{len(match_groups)} functional match groups: {', '.join(match_groups)}",
    )
    return report


def write_structure(
    structure: Mapping[str, Any],
    report: StructureReport,
    *,
    out_dir: str | Path,
    packet_html: str | None = None,
) -> dict[str, Path]:
    """Write A2 JSON/MD/HTML artifacts.  Returns the paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    structure_path = out / "a2-structure.json"
    check_path = out / "a2-check.json"
    md_path = out / "a2-check.md"
    structure_path.write_text(
        json.dumps(structure, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    check_path.write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    md_path.write_text(report.to_markdown(), encoding="utf-8")
    paths = {"structure": structure_path, "check": check_path, "markdown": md_path}
    if packet_html is not None:
        packet_path = out / "a2-review-packet.html"
        packet_path.write_text(packet_html, encoding="utf-8")
        paths["packet"] = packet_path
    return paths
