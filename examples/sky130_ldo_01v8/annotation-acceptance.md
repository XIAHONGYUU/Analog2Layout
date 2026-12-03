# A1 input acceptance — examples/sky130_ldo_01v8

- stage: **A1**
- recommendation: **FAIL**
- input_status: `rejected`
- counts: 41 MOS · 12 banks · 5 passives · 2 blackboxes · 9 groups


## Review status

| object | proposal | sampled | confirmed | placeholder |
| --- | ---: | ---: | ---: | ---: |
| MOS | 0 | 41 | 0 | 0 |
| Passive | 0 | 3 | 2 | 0 |
| Blackbox | 0 | 0 | 0 | 2 |

## Checks

| id | status | blocking | evidence |
| --- | --- | --- | --- |
| `source.lock` | PASS | yes | 8 required sources locked |
| `source.overlay_hash` | PASS | yes | contract 7a20f5fd0d72616d… vs overlay 7a20f5fd0d72616d… |
| `source.annotation_hash` | PASS | yes | contract ee4318eec46fed0e… vs annotation.json ee4318eec46fed0e… |
| `source.eval_hash` | PASS | yes | contract 9fd7ded1fd3b2de0… vs eval/eval.json 9fd7ded1fd3b2de0… |
| `source.connectivity` | PASS | yes | connectivity source examples/sky130_ldo_01v8/netlistlabel-overlay/annotation.json |
| `input.schema` | PASS | yes | schema PASS |
| `parse.netlist` | PASS | yes | 41 MOS parsed, 0 errors |
| `parse.warnings` | INFO | no | 6 annotation warnings: XM54: role tail_current needs a match group; add match= or give the instance a semantic name token |
| `parse.unique_names` | PASS | yes | device names unique |
| `parse.wl_positive` | PASS | yes | all W/L > 0 |
| `parse.fingers` | PASS | yes | fingers == nf × m |
| `parse.input_matches_source` | PASS | yes | contract W/L/nf/m matches overlay |
| `parse.device_set` | PASS | yes | 41 MOS in contract, 41 in overlay |
| `parse.source_lines` | PASS | yes | 48 source_line refs point at their instance |
| `parse.raw_netlist` | PASS | yes | raw netlist agrees with the overlay (41 MOS, same W/L/nf/m) |
| `parse.passive_devices` | PASS | yes | 0 non-MOS source devices declared in the contract |
| `counts.baseline` | PASS | yes | 41 devices / 12 banks / 5 passives / 2 blackboxes / 9 groups match the A1 baseline |
| `coverage.roles` | PASS | yes | all devices have a known role |
| `coverage.groups` | PASS | yes | every device/passive/blackbox is in exactly one group |
| `coverage.semantics_source` | PASS | yes | contract role/group equal the overlay |
| `coverage.match_group` | PASS | yes | all 16 functional match groups carried as match_group |
| `semantics.match_is_bank` | PASS | no | contract match= mirrors the layout bank |
| `coverage.banks` | PASS | yes | 12 banks, all mapped to bank-specs; aliases: NMOS_5X0.5_BANK → PASS_XM61 |
| `ports.coverage` | PASS | yes | 8 module ports carried with matching direction |
| `coverage.match` | PASS | yes | matched devices carry a match group |
| `coverage.bank_singleton` | WARN | no | single-device banks are not marked singleton in bank-specs: NMOS_3X9_BANK, PMOS_1X10_BANK |
| `semantics.model_well` | PASS | yes | nmos→PW / pmos→NW for all devices (type from the model, not the name) |
| `semantics.sd_mode` | PASS | yes | explicit sd_mode on every device |
| `semantics.dnw_class` | PASS | no | DNW class in {DNW1, DNW2, none} |
| `passives.status` | PASS | yes | every passive has a review status |
| `passives.footprint` | PASS | yes | every passive has footprint_um or array geometry |
| `blackboxes.status` | PASS | yes | blackboxes carry footprint_um2 + review_status |
| `blackboxes.placeholder` | WARN | no | x1, x2 are user-confirmed placeholders, not LEF/GDS |
| `ledger.unknowns` | PASS | no | 4 structured unknowns |
| `ledger.blocking_unknowns` | FAIL | yes | 1 open blocking unknown(s): U-002; A1 exit requires them closed |
| `ledger.assumptions` | PASS | no | 9 assumptions recorded |
| `ledger.decisions` | PASS | no | 3 decision refs resolved: D-021, D-023, D-024 |
| `review.queue` | WARN | no | 6/7 source review items still pending: device:XC1, device:XC3, device:XM60, device:XM70, device:XM79, device:XM82 |
| `rules.provenance` | PASS | yes | SKY130 open PDK / sky130.lydrc · downloaded 2026-10-26 |
| `rules.heuristic_split` | WARN | no | no per-rule grade field; ring/pass_ring values mix PDK facts and heuristics (docs/14 §, D-021) |
| `testbench.excluded` | PASS | yes | no supplies, ideal sources or testbench loads in the layout contract |
| `source.semantic_status` | WARN | no | overlay is 'PROPOSAL, NOT APPROVED'; review is 'sampled human review: 44 device + 6 net + 8 port; not global accuracy' |
| `geometry.passive_status` | WARN | no | 5/5 passive blocks are draft in bank-specs (XC1, XC3, XR4, XR5, XR6); the XR_GROUP freeze lives in passive-banks/XR_GROUP_FROZEN.md, not in bank-specs |
| `geometry.ports_pending` | WARN | no | ports pending for 12/12 banks; deferred explicitly, blocking for routing (not A1) |

## Blocking

- `ledger.blocking_unknowns`: 1 open blocking unknown(s): U-002; A1 exit requires them closed

## Warnings (non-blocking)

- `coverage.bank_singleton`: single-device banks are not marked singleton in bank-specs: NMOS_3X9_BANK, PMOS_1X10_BANK
- `blackboxes.placeholder`: x1, x2 are user-confirmed placeholders, not LEF/GDS
- `review.queue`: 6/7 source review items still pending: device:XC1, device:XC3, device:XM60, device:XM70, device:XM79, device:XM82
- `rules.heuristic_split`: no per-rule grade field; ring/pass_ring values mix PDK facts and heuristics (docs/14 §, D-021)
- `source.semantic_status`: overlay is 'PROPOSAL, NOT APPROVED'; review is 'sampled human review: 44 device + 6 net + 8 port; not global accuracy'
- `geometry.passive_status`: 5/5 passive blocks are draft in bank-specs (XC1, XC3, XR4, XR5, XR6); the XR_GROUP freeze lives in passive-banks/XR_GROUP_FROZEN.md, not in bank-specs
- `geometry.ports_pending`: ports pending for 12/12 banks; deferred explicitly, blocking for routing (not A1)

## Unknowns

- {'id': 'U-001', 'status': 'open', 'description': 'exact DNW/well boundary polygons inside DNW1/DNW2', 'owner': 'analog+layout', 'blocking': False, 'verification': 'A3/A4 geometry checked against pdk/sky130/facts.json'}
- {'id': 'U-002', 'description': 'passive electrical values (XR4/XR5/XR6 ohms, XC1/XC3 farads); the netlist carries W/L/m only', 'owner': 'analog+layout', 'blocking': True, 'status': 'open', 'verification': 'owner supplies the five values (or the MIM sheet density plus resistor sheet resistance); A1 stays blocked until then'}
- {'id': 'U-003', 'status': 'open', 'description': 'x1/x2 actual LEF/GDS; 5x5 is a user-confirmed placeholder', 'owner': 'analog+layout', 'blocking': False, 'verification': 'replace with LEF/GDS before A5 freeze'}
- {'id': 'U-004', 'status': 'open', 'description': 'VOUT/pass-device physical output placement', 'owner': 'analog+layout', 'blocking': False, 'verification': 'A4 white-line placement review; output_outer is a soft priority'}

## Assumptions

- W/L/nf/m come from the NetlistLabel overlay; R/C values are not in the netlist.
- S/D: separate drains; only identical source nets may share a source rail. All bank membership is owner-confirmed; PMOS 1/0.5 edge switches XM86/XM88 keep separate S/D.
- Passive ring gap/width use 0.8/1.0 um; all passives are in DNW1. MOS bank rings use 0.5/0.8; XM61 body rings use 2.0/2.0.
- XC3 is a VREF input filter (role decap); XR6 is source degeneration of XM66 (role bias).
- Resistor segments are folded into 2x2 um square cells; the block is square, not a 0.35 um-wide strip.
- output_outer is a soft preference tied to LDO current/pass-device floorplan, not a hard constraint.
- x1/x2 are level shifters inside DNW1; 5x5 is a cell+ring placeholder.
- DNW2 contains only XM61 and its guard ring; DNW1/DNW2 gap is 8 um outer-to-outer.
- White-line is layout intent, not DRC/LVS/PEX signoff.

## Not claimed

- not DRC/LVS/PEX; A1 checks input completeness, not manufacturing legality;
- checker cannot approve the gate: only the owner sets `accepted_for_geometry`.
