# Decisions

Durable decisions for Analog2Layout. Each entry has an owner, status, and source.
`CURRENT_TASK.md` is the live action source; this file records decisions that
should survive individual tasks.

---

## D-001 — Role taxonomy and rule pack are owned by the analog design engineer

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** analog design engineer / analog design team
- **Source:** user feedback
- **Decision:** The role table (`a2l/roles.py`, `docs/02-annotation.md`) and the
  rule pack (`rules/*.json`) are the analog design team's responsibility. AI and
  agents may propose roles, flag gaps, and explain results, but they do not
  approve taxonomy changes or rule values.
- **Consequences:**
  - explicit `role=` is preferred; name fallback is a suggestion;
  - `a2l validate --require-explicit-roles` can enforce explicit annotation in CI;
  - every role/rule change needs owner review, a version bump, and (for area
    rules) calibration evidence;
  - the public repository only carries the generic educational pack.
- **Related:** `AGENTS.md`, `docs/02-annotation.md`, `rules/README.md`.

---

## D-002 — Area is reported as a five-level hierarchy, not a single number

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** analog design engineer / analog design team
- **Source:** user feedback
- **Decision:** Area is reported as:
  1. **Core** — MOS OD footprint + capacitor plate area;
  2. **Active** — core + guard ring + device-level routing;
  3. **Matched** — active + boundary dummy + matching overhead;
  4. **Block** — matched + periphery + block routing;
  5. **Envelope** — block + PEX-fix reserve.
  Dummy area, ring, device routing, matching overhead, periphery and reserve are
  reported as separate buckets.
- **Consequences:**
  - `area_core_um2` / `area_active_um2` / `area_matched_um2` /
    `area_block_um2` / `area_envelope_um2` are public JSON keys;
  - “committed area” for budget discussions is `area_block_um2` by default;
  - reserve is always reported separately and never silently folded into block.
- **Related:** `a2l/area.py`, `docs/03-area-model.md`, `examples/two_stage/out/area_report.md`.

---

## D-003 — Shape and arrangement are first-class area metrics

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** analog design engineer / analog design team
- **Source:** user feedback
- **Decision:** Two modules with the same area are not equivalent if their shape
  or arrangement differs. The floorplan reports:
  - block width/height;
  - aspect ratio (W/H);
  - squareness (`min/max`, 1.0 = square);
  - orientation (`landscape` / `portrait` / `square-ish`);
  - rows and groups per band;
  - a one-line arrangement summary;
  - core utilization / whitespace fraction.
- **Consequences:**
  - these metrics live in `floorplan.json` `stats` and appear in `HANDOFF.md` /
    `index.html`;
  - the default placement template is intentionally explainable, not optimal;
  - future work can add a shape/arrangement score to architecture comparison.
- **Related:** `a2l/floorplan.py`, `docs/04-floorplan.md`.

---

## D-004 — Deltas are proposals, never automatic schematic edits

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** project
- **Source:** project design
- **Decision:** `layout_delta.json` items have owner/status/reason/rule and are
  reviewed by humans. a2l does not modify a schematic.
- **Consequences:**
  - accepted analog items become schematic ECO work;
  - accepted layout items become floorplan checklist work;
  - a delta can be rejected/deferred;
  - reserve shortfall is surfaced (delta total vs PEX-fix reserve).
- **Related:** `a2l/delta.py`, `docs/05-layout-delta.md`.

---

## D-005 — Public repo contains only generic/desensitized rules

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** project
- **Source:** project design
- **Decision:** The public repository never contains foundry PDK data, company
  rule decks, real schematics/layouts, or PEX reports. Company packs live in a
  private registry/submodule and are passed with `--rules`.
- **Consequences:**
  - examples are synthetic;
  - `rules/generic_180.json` is marked `educational`;
  - contributions must be desensitized.
- **Related:** `rules/README.md`, `AGENTS.md`.

---

## D-006 — Area gate is three-valued, not a single threshold

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** analog design engineer / analog design team
- **Source:** user feedback + AnalogLoop alignment
- **Decision:** When a budget is supplied (`--area-budget-mm2`), compare it with
  the estimate interval:
  - `area_high <= budget` → `PASS`;
  - `area_low > budget` → `REJECT`;
  - otherwise → `UNCERTAIN`.
  `--fail-on-gate` makes CI fail unless the status is `PASS`.
- **Consequences:**
  - nominal-only budget checks are not allowed in CI;
  - `UNCERTAIN` is a real outcome, not a hidden warning;
  - the three-valued gate matches AnalogLoop's area gate semantics.
- **Related:** `a2l/area.py`, `a2l/cli.py`, `docs/03-area-model.md`.

---

## D-007 — This workspace keeps evolving; it is not a production landing

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** project
- **Source:** user direction
- **Decision:** Analog2Layout exists to develop and communicate the workflow: some parts are
  runnable, some are still being built, and the workspace will keep evolving. It
  is not a final production rule base, signoff tool, or company deployment.
- **Consequences:**
  - docs/examples may be synthetic;
  - calibration, PDK integration, and company rollout are not goals of this
    iteration; they may be explored later;
  - success is measured by clarity of the workflow and artifacts, not by
    production accuracy.

---

## D-008 — AI-native Layout Guideline is the primary artifact

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** analog design + layout
- **Source:** user direction
- **Decision:** The central artifact is a `layout-guideline/` workspace with:
  - Principle (why);
  - Module (what this module fears);
  - Pattern (how this class is drawn);
  - Case (what went wrong / how it was verified);
  - a one-page Layout Card as the first-read artifact.
- **Consequences:**
  - the folder/workflow is part of the deliverable;
  - the site should be readable in ~2 minutes per module;
  - specific numbers stay in a private rule/overlay layer.

---

## D-009 — Only technical interaction is in scope

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** project
- **Source:** user direction
- **Decision:** Do not build training-assistant, main-review, or audit-service
  features in this workspace. The workspace only carries technical interaction
  artifacts: intent, Layout Card, floorplan, delta, change log.
- **Consequences:**
  - the old `review_floorplan` prompt was removed;
  - agent prompts are limited to role annotation and Layout Card compilation;
  - "review" appears only as human engineering review, not as an AI service.

---

## D-010 — Public generic layer + private company overlay

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** project
- **Source:** project design
- **Decision:** The public repo contains structure, templates, generic principles,
  and synthetic examples. Real PDK/company rules, module cards, and raw cases
  live in a private overlay and are linked by IDs.
- **Consequences:**
  - public examples must be synthetic or desensitized;
  - private content is not copied into public docs;
  - `source_id` / `rule_key` / `case_id` are the join points.

---

## D-011 — Device names are the primary semantic source

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** analog design engineer / analog design team
- **Source:** user correction
- **Decision:** Real simulation/verification netlists usually carry semantics only
  in instance names. a2l treats the name token as the primary reference for
  role/match/group. Explicit `role=` is an optional confirmed override, not a
  precondition.
- **Consequences:**
  - name-only netlists are a first-class input;
  - `--require-known-roles` replaces `--require-explicit-roles`;
  - unknown names are marked `unknown`, not guessed into a confident role.

---

## D-012 — Virtuoso white line is not our floorplan sketch

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** project
- **Source:** user correction
- **Decision:** In Virtuoso, a white line is a schematic annotation/guide line
  that can be shown with the circuit. Our generated `floorplan.svg/json` is a
  separate layout-planning sketch. The two must not share a name.
- **Consequences:**
  - "白线图" is retired as a name for our artifact;
  - use "布局草图 / floorplan sketch" for our output;
  - a future schematic overlay (white-line markers) would be a separate feature.

---

## D-013 — Layout must be area/aspect- and device-aware

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** analog design + layout
- **Source:** user correction
- **Decision:** Placement is constrained by device type/parameters, matching,
  sensitive regions, power/ESD, and the target total area/bbox. The same total
  area can require different layouts for 200×200, 100×400, or 400×100.
- **Consequences:**
  - a single default floorplan is not enough;
  - future work should generate and compare multiple target-bbox variants;
  - a layout is chosen by constraints and evidence, not by "where it looks nice".

---

## D-014 — "Core" means sensitive reusable region, not pure device OD

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** analog design + layout
- **Source:** user correction
- **Decision:** In layout discussions, "core" means the sensitive region that
  includes mandatory special drawing, ring, WPE/STI spacing, dummy, shielding,
  and routing reservation; it is a candidate for reuse. The pure OD/cap metric is
  called `device_core`, not `sensitive_core`.
- **Consequences:**
  - current `area_core_um2` is provisional and labelled `device_core`;
  - next area model should add `sensitive_core`, `flexible_area`,
    `sensitive_overhead`, and `reuse_candidate`;
  - reuse must carry process/voltage/temperature/version conditions.

---

## D-015 — Layout guideline iterates from real problems

- **Status:** active
- **Date:** 2026-10-25
- **Owner:** analog design + layout
- **Source:** user correction
- **Decision:** The primary purpose of the guideline is to prevent repeated
  project problems. Every real problem must feed `07-problems/` and produce a
  principle/pattern/module/card/rule patch when the same mechanism recurs.
- **Consequences:**
  - new problems are deduplicated against existing problems/cases;
  - a recurrence (≥2) requires a guideline change before closure;
  - project-specific numbers stay in the private rule pack.

---

## D-016 — Class-A reference is a layout-realization exercise, not a signoff target

- **Status:** active
- **Date:** 2026-10-26
- **Owner:** analog design + layout
- **Source:** user direction + class-A reference review
- **Decision:** The 16-MOS class-A reference (`examples/classa_opamp/`) is used to
  exercise layout intent: merged/interdigitated arrays, shared DM, flexible array
  rows, stepped DNW, outer M14 DNW, guarded R/C inside DNW1, and effective-area
  accounting. It is **not** a DRC/LVS/PEX signoff layout. `sd_mode=shared` is a
  temporary mode; the matching rule's "avoid shared S/D" remains a future
  decision.
- **Consequences:**
  - gate pitch is `L+0.36 µm` in shared mode; ring gap 0.8 µm; group gap 2 µm;
  - dummy fingers use the same geometry as active fingers; only the external
    `DM` label differs; no fake `FILL DM` padding;
  - NW/PW are simplified outlines, not extracted wells;
  - effective area = MOS ring outer (inner + ring AA) + guarded R/C ring outer;
    max area = rectangular bbox enclosing all DNW outer boundaries;
    rendered baseline is 17,845 µm² / 73.7%; selected area-first candidate is
    15,766 µm² / 74.6% at 225.9×69.8 (AR 3.24); other local/parasitic checks
    remain open;
  - no DRC/LVS claims; no full CT ring.
- **Related:** `examples/classa_opamp/README.md`, `examples/classa_opamp/area-min.png`, `examples/classa_opamp/area-min.svg`, `CURRENT_TASK.md`.

---

## D-017 — White-line skill is hybrid prompt + deterministic scripts, with JSON input

- **Status:** proposed
- **Date:** 2026-10-28
- **Owner:** analog design + layout
- **Source:** user discussion on skill packaging
- **Decision:** The schematic-to-white-line skill is **not prompt-only**. It will
  be a hybrid:
  - prompt layer for clarification, intent, tradeoff explanation, and reporting;
  - deterministic scripts for arrays, placement, area, geometry assertions, and
    rendering;
  - a unified JSON input contract; the netlist remains a semantic source only.
- **Consequences:**
  - LLM output is not geometry truth;
  - R/C-in-DNW, ring AA, dummy geometry, DNW gap, and local-empty checks are
    script assertions, not prose claims;
  - acceptance priorities are not fixed from one class-A case; hard constraints,
    area objective, and soft constraints (input-center tolerance, AR cap, local
    empty) will be calibrated on 5T OTA, two-stage Miller OTA, class-A, SKY130
    two-stage OP, and LDO;
  - first artifacts are now in place: `schemas/white_line_input.schema.json`,
    `examples/classa_opamp/white-line-input.json`,
    `examples/classa_opamp/white-line-expected.json`, and
    `tests/test_white_line_input.py`; the deterministic compiler/checker is next.
- **Related:** `CURRENT_TASK.md`, `examples/classa_opamp/area-min.png`.

---

## D-018 — NetlistLabel LDO overlay is imported with provenance, not as truth

- **Status:** active
- **Date:** 2026-11-03
- **Owner:** analog design + layout
- **Source:** user request to integrate the NetlistLabel LDO overlay
- **Decision:** The NetlistLabel v0.2.0 LDO overlay is imported under
  `examples/sky130_ldo_01v8/netlistlabel-overlay/` as a **non-destructive
  semantic proposal**. The raw `ldo.sp` remains the source of connectivity; the
  older `ldo.annotated.sp` remains for comparison.
- **Consequences:**
  - source repository/release/commit, raw hash, normalized hashes, and reproduce
    commands are recorded in `provenance.json`;
  - personal absolute paths are normalized; `checksums.sha256` covers the
    imported files;
  - the overlay header remains `PROPOSAL, NOT APPROVED`; sampled review is not
    global accuracy;
  - any white-line input must explicitly carry the review/unknown status and may
    not silently treat unreviewed nets/passives as facts;
  - `tests/test_ldo_overlay.py` checks integrity and status.
- **Related:** `examples/sky130_ldo_01v8/netlistlabel-overlay/README.md`,
  `CURRENT_TASK.md`.

---

## D-019 — LDO white-line input is generated from the overlay with unknowns preserved

- **Status:** active
- **Date:** 2026-11-03
- **Owner:** analog design + layout
- **Source:** user request to build the LDO white-line input
- **Decision:** `examples/sky130_ldo_01v8/white-line-input.json` is generated
  deterministically from the imported NetlistLabel overlay by
  `make_white_line_input.py`.
- **Consequences:**
  - all 41 MOS are user-confirmed `sd_mode=shared`;
  - `XC3` (VREF filter, role decap) and `XR6` (XM66 source degeneration) are
    user-confirmed; `x1/x2` use a 5×5 cell+ring placeholder inside DNW1;
  - XR4/XR5/XR6 use square folded blocks with boundary dummies; each 10×0.35 µm
    segment is folded into a 2×2 µm cell, not laid as a 0.35 µm-wide strip;
  - `output_outer` is a soft LDO floorplan preference, not a hard constraint;
  - the JSON keeps the overlay's `PROPOSAL, NOT APPROVED` and sampled-review
    status;
  - the compiler must fail or report incomplete area if unknown blackbox area is
    used;
  - LDO is the large-area case; it is not a signoff layout.
- **Related:** `examples/sky130_ldo_01v8/white-line-input.json`,
  `examples/sky130_ldo_01v8/make_white_line_input.py`, `CURRENT_TASK.md`.

---

## D-020 — LDO white-line uses a deterministic device-level compiler baseline

- **Status:** active
- **Date:** 2026-11-03
- **Owner:** analog design + layout
- **Source:** user direction after multi-agent review
- **Decision:** LDO white-line candidates must be generated by a deterministic
  device-level compiler, not block-level agents. The first baseline is
  `examples/sky130_ldo_01v8/make_white_line.py`; it reads
  `white-line-input.json`, emits `white-line.svg/png` and
  `white-line-manifest.json`.
- **Consequences:**
  - actual device arrays, active fingers, boundary dummies, per-well rings,
    passive rings, x1/x2 placeholders, DNW1/DNW2 are rendered.
  - the A/B/C multi-agent block estimates are exploratory only; they are not the
    LDO acceptance artifact.
  - current baseline after bank-level and XM61 finger-W optimization:
    bbox 129.20×110.70, area 14,302.4 µm², effective 11,961.0 µm²,
    utilization 83.6%, aspect 1.17.
  - area optimization and stricter local-gap checks remain open.
  - matching is proposal-only until the owner confirms `matching-review.md`;
    unmatched devices are not silently clustered.
  - no DRC/LVS/PEX claim.
- **Related:** `examples/sky130_ldo_01v8/make_white_line.py`,
  `examples/sky130_ldo_01v8/white-line-manifest.json`, `CURRENT_TASK.md`.

---

## D-021 — SKY130 facts are traceable; 1.0 µm ring is not a PDK fact

- **Status:** active
- **Date:** 2026-11-03
- **Owner:** analog design + layout
- **Decision:** add `pdk/sky130/facts.json` as a small, deterministic fact registry
  for SKY130 minimum rules, with `drc_rule`, source line and deck sha256. It is not
  a complete PDK and not a DRC signoff.
- **Finding:** the PDK does not define an "AA ring width = 1.0 µm" rule. The local
  KLayout deck gives `difftap.1` min width 0.15 µm, `difftap.3` min space 0.27 µm,
  nwell/dnwell/contact enclosures; 1.0 µm is an internal educational heuristic.
- **Consequences:** `ring_audit.pdk_defined=false`; the compiler keeps 1.0/0.8
  only as an explicit heuristic until the owner chooses a target. Matching still
  requires owner confirmation in `matching-review.md`.
- **Validation:** `python3 pdk/sky130/check.py`; `tests/test_pdk_facts.py`.

---

## D-022 — Matching review is grouped by W/L and device type; owner confirms

- **Status:** active
- **Date:** 2026-11-03
- **Owner:** analog design
- **Source:** owner direction: “相同宽长比的做一组匹配”
- **Decision:** `examples/sky130_ldo_01v8/matching-review.md` lists matching
  candidates grouped by **same W/L + same device type**. Device type is read from
  the SPICE model (`pfet` → PMOS, `nfet` → NMOS), not guessed from names.
- **Consequences:**
  - 12 W/L banks; PMOS 20 devices, NMOS 21 devices.
  - Same W/L is necessary but not sufficient; devices from different logical
    groups may remain separate.
  - The compiler still clusters only devices with an explicit `match` token; it
    does not auto-merge a whole W/L bank.
  - Owner marks each bank `keep / split / add`; only then is
    `white-line-input.json` updated.
- **Related:** `examples/sky130_ldo_01v8/matching-review.md`,
  `examples/sky130_ldo_01v8/make_white_line.py`, `CURRENT_TASK.md`.


---

## D-023 — PMOS_1x0.5 is one large matching bank with edge switches

- **Status:** active
- **Date:** 2026-11-04
- **Owner:** analog design
- **Decision:** the eight PMOS W/L=1/0.5 devices are one large matching item.
  XM86/XM88 sit at the two outer edges as real enable switches with separate S/D;
  they are not unconnected dummy fingers. Interior order:
  `XM86 | XM57 | XM58 | XM59 | XM63 | XM65 | XM90 | XM88`.
- **Implementation:** `white-line-input.json` uses
  `match=PMOS_1X0.5_BANK`, `array_role=edge_switch` for XM86/XM88, and
  `sd_isolation=separate_sd`. The compiler emits one 1-row array, 8 active
  columns, 0 extra dummy columns.
- **Related:** `examples/sky130_ldo_01v8/matching-review.md`,
  `examples/sky130_ldo_01v8/white-line-manifest.json`, `CURRENT_TASK.md`.


---

## D-024 — LDO bank-level matching, dummy and ring policy

- **Status:** active
- **Date:** 2026-11-04
- **Owner:** analog design + layout
- **Decision:** all 12 W/L banks are owner-confirmed. Relevant rules:
  - matched devices are interleaved by m ratio (weighted round-robin), not
    placed sequentially;
  - dummy L = 0.5 µm, active L unchanged; one dummy per side where requested;
  - no dummy for PMOS_2.5x0.5, NMOS_1x0.5, and XM61;
  - PMOS_1x0.5 is one large bank; XM86/XM88 are real edge switches with
    separate S/D;
  - MOS bank ring 0.5 / gap 0.8; XM61 has six sub-banks (W≈24.51/34 fingers,
    total W=5000, 3×2) with 2/2 body rings sharing a wall, plus an outer DNW guard ring;
  - passive ring 1.0 / 0.8; DNW margin 2.0;
  - separate drains; share a source rail only when the source net is identical;
  - dummy connection metals are not drawn in this step.
- **Consequences:** current white-line: bbox 129.20×110.70 µm, area 14,302.4 µm²,
  effective 11,961.0 µm², utilization 83.6%, aspect 1.17. Area is the primary
  objective; the very wide aspect and local gaps remain open.
- **Related:** `examples/sky130_ldo_01v8/matching-review.md`,
  `examples/sky130_ldo_01v8/make_white_line.py`, `CURRENT_TASK.md`.

---

## D-025 — Freeze XR_GROUP (XR4/XR5/XR6)

- **Status:** active (frozen_for_now)
- **Date:** 2026-11-05
- **Owner:** analog design + layout
- **Decision:** freeze the common resistor group `XR_GROUP` as the current
  structural baseline:
  - XR4/XR5/XR6 share one common well and one common ring;
  - XR5 left full-height, XR4 right-top, XR6 right-bottom, stepped outline;
  - bbox 40 × 17 µm;
  - 10 long-edge dummy strips: one above and below each active column
    (XR5 4, XR4 4, XR6 2);
  - dummy and active use the same horizontal 10 × 0.35 orientation;
  - AA/tap is a perimeter band only; no AA under the resistor body;
  - resistor heads/contacts are shown as intent only.
- **Consequences:** R structure may be used as a fixed macro for later work.
  This is not a DRC/LVS/PEX signoff; stepped outline, dummy-to-ring spacing,
  head/contact and AA enclosure checks remain open.
- **Related:** `examples/sky130_ldo_01v8/passive-banks/XR_GROUP_FROZEN.md`,
  `XR_GROUP_FROZEN.json`, `CURRENT_TASK.md`.

---

## D-026 — Leaf-first workflow and prototype gate

- **Status:** active
- **Date:** 2026-11-05
- **Owner:** analog design + layout
- **Decision:** adopt `WORKFLOW.md` as the stage/gate contract:
  requirement card → one golden MOS/R/C primitive → one approved bank → batch
  of banks → frozen artifact registry → assembly → routing.
  A batch of banks may not start until the corresponding primitive and one real
  bank have passed owner review. Artifact states are
  `exploratory/draft/frozen_structural/verified_selected_rules/superseded`.
- **Consequences:** no more global DNW packing before leaves are frozen; no
  silent same-path previews; each freeze needs a hash and a small commit.
  `frozen_structural` is not DRC/LVS/PEX signoff.
- **Related:** `WORKFLOW.md`, `examples/sky130_ldo_01v8/ARTIFACTS.md`,
  `layout-guideline/05-templates/freeze-record.md`, `CURRENT_TASK.md`.

---

## D-027 — Architecture guardrails before further LDO detail

- **Status:** active
- **Date:** 2026-11-05
- **Owner:** architecture + layout
- **Decision:** stop LDO-specific detail work until the layout-intent architecture
  guardrails are in place. The architecture is `ARCHITECTURE.md`; the first
  executable contract is `a2l/layout/contracts.py`.
  Enforced: one output/one writer, one canonical input, freeze requires hash,
  downstream consumes frozen only, frozen is immutable, stages are forward-only.
- **Consequences:** the existing LDO scripts remain legacy until explicitly
  migrated. Do not claim the LDO generator already follows the contracts.
  LDO detail work resumes after the migration steps and their regression tests.
- **Related:** `ARCHITECTURE.md`, `WORKFLOW.md`, `a2l/layout/contracts.py`,
  `agent/prompts/layout_intent_task.md`, `CURRENT_TASK.md`.

---

## D-028 — OR-Tools/CP-SAT is an isolated experiment until integration is approved

- **Status:** proposed
- **Date:** 2026-11-09
- **Owner:** analog design + layout
- **Source:** 2026-11-08 synthetic packing experiment; 2026-11-09 user direction to evaluate integration
- **Decision:** OR-Tools/CP-SAT remains an isolated placement experiment. It is
  not a project dependency, not part of the `a2l` CLI, and not a replacement for
  the existing shelf baseline. A future integration must:
  - consume one canonical, frozen macro geometry source;
  - keep the core dependency-free and expose the solver as an optional backend;
  - keep an independent geometry checker and retain the shelf baseline as a
    comparison/fallback;
  - record solver version, input hash, rule/algorithm version, status, objective,
    best bound, time limit and checker result;
  - not change bank/rule values, freeze states, or resume DNW1 assembly without
    owner approval.
- **Consequences:** any pilot is exploratory and must be labeled as such. The
  2026-11-08 synthetic numbers are not evidence of real LDO improvement.
- **Related:** `docs/13-constraint-packing.md`,
  `docs/experiments/2026-11-08-packing/`, `ARCHITECTURE.md`, `WORKFLOW.md`,
  `pyproject.toml`, `CURRENT_TASK.md`.

---

## D-029 — SKY130 DRC is converted to project checks; no DRC signoff

- **Status:** active
- **Date:** 2026-11-09
- **Owner:** analog design + layout
- **Source:** owner direction
- **Decision:** The white-line skill uses SKY130 as the reference process. It
  does not run a real DRC deck and does not claim DRC/LVS/PEX signoff. PDK rules
  are converted into project checks in `docs/14-sky130-rule-check.md` with the
  levels `HARD`, `REQUIRED_AT_IP`, `RECOMMENDED`, `HEURISTIC`, `NOT_CHECKED`
  and `N/A`. PDK flags `RR`/`RC`/`NC` map to recommended / IP-required /
  guideline; `RC` is required at IP level. Waivers are recorded and reviewed
  together at stage acceptance.
- **Consequences:** `HARD` failures block the stage; `RECOMMENDED` may be waived
  with a reason; `NOT_CHECKED` must stay visible; heuristics never become PDK
  facts.
- **Related:** `docs/14-sky130-rule-check.md`, `pdk/sky130/facts.json`,
  `rules/generic_180.json`, `WORKFLOW.md`.

---

## D-030 — Staged acceptance A0–A5 with owner-gated exits and one-page review

- **Status:** active (provisional; refine per module)
- **Date:** 2026-11-09
- **Owner:** analog design + layout
- **Source:** owner direction
- **Decision:** Adopt the provisional A0–A5 acceptance flow: A0 preparation,
  A1 input, A2 structure, A3 primitive/bank, A4 full white-line, A5 freeze.
  Stage exits are advanced by the owner; work inside a stage may be delegated to
  subagents. Each stage is reviewed through one HTML packet containing the
  latest diagram, metrics, decision cards, check status, open questions and the
  approval record. Waivers are reviewed together at stage acceptance. Current
  target: `examples/sky130_ldo_01v8`.
- **Consequences:** no stage advances without owner sign-off; subagents can
  prepare within a stage; the flow is refined per module rather than frozen
  globally.
- **Related:** `WORKFLOW.md` §6,
  `layout-guideline/05-templates/review-packet.md`,
  `layout-guideline/05-templates/decision-card.md`,
  `layout-guideline/05-templates/kernel-card.md`, `CURRENT_TASK.md`.

---

## D-031 — Placement is one machine-readable arrangement, checked independently

- **Status:** active (adapter is transitional)
- **Date:** 2026-11-21
- **Owner:** analog design + layout
- **Source:** owner direction (add the existing circuit's best placement as a first-class artifact)
- **Decision:** The existing best-known LDO arrangement is captured as
  `placement.json` (`a2l-placement/0.1`) under
  `examples/sky130_ldo_01v8/placement/`. It is a pure data contract: boxes with
  parent/child containment, declared rules, metrics and provenance. The adapter
  copies coordinates from the draft white-line manifest and never re-packs,
  resizes or freezes anything. Geometry/rule checks live in a separate
  `placement_checks.py` that recomputes overlaps, containment, gaps, bbox and
  metrics; the SVG renderer reads only the JSON.
- **Consequences:**
  - every box keeps an explicit `state` from `a2l/layout/contracts.py`; all 21
    boxes are `draft`, so `assembly.ready=false` and G4/G5 stay blocked;
  - the checker's 29 warnings are findings, not noise: 18 spacing warnings
    (white-line rows touch at 0 µm against `group_gap_um=2.0`) and 11 canonical
    geometry warnings (`bank-specs` vs `bank-library`);
  - no bank/rule value, no white-line coordinate and no CLI/dependency changes;
  - the white-line adapter is a migration step; a real assembly stage will
    consume frozen macros instead of the manifest;
  - hashes are locked in `artifact-lock.json` and checked by
    `tools/verify_ldo.py --rebuild`.
- **Related:** `docs/16-placement-artifact.md`, `a2l/layout/placement.py`,
  `a2l/layout/placement_checks.py`, `a2l/layout/placement_svg.py`,
  `tools/build_placement.py`, `layout-guideline/07-problems/F-002-placement-row-gap.md`,
  `examples/sky130_ldo_01v8/ARTIFACTS.md`.

---

## D-032 — Stage signatures may be recorded by the agent on explicit owner confirmation

- **Status:** active
- **Date:** 2026-12-03
- **Owner:** analog design + layout
- **Source:** owner direction (session confirmation; no personal name required)
- **Decision:** when the owner states a stage decision in session, the agent may
  record it with `tools/check_a1_input.py --accept --owner <label>
  --basis <source>`. The signature records a label, date, basis, lock hash and
  the open items. A personal name is not required.
- **Consequences:** a signature is a recording action, not an engineering
  approval. The checker still computes PASS/FAIL; the agent must not sign a
  FAIL, must not sign without an explicit owner confirmation, and any input
  change invalidates the signature (A1.9) until it is re-run and re-signed.
- **Related:** `docs/15-a1-input-acceptance.md` §A1.8, D-030.
