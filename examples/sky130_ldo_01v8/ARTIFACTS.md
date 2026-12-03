# LDO artifacts registry

Single human index for the LDO layout-intent artifacts. The machine geometry
source remains `bank-specs.json` / the generator. States follow `WORKFLOW.md`.

| artifact | version | state | owner | sha256 | verification | open items |
| --- | --- | --- | --- | --- | --- | --- |
| `banks/NMOS_2X0.5_BANK.png` | current | `draft` | layout | see file | selected-rule JSON | head/metal, full DRC |
| `banks/bank-library.png` | current | `draft` | layout | see file | none | 10 other banks not selected-checked |
| `passive-banks/XR_GROUP` | `COMPACT2-v20261105-1542` | `frozen_structural` | layout | `931bd7b0b09f1ec304a0aced8dcc46adff2b5dbf17d44a7dadac11b431ed6664` | `XR_GROUP_FROZEN.md` | DRC, heads, AA enclosure |
| `passive-banks/XC1` | current | `draft` | layout | see file | none | unit split unconfirmed |
| `passive-banks/XC3` | current | `draft` | layout | see file | none | MIM DRC |
| `white-line.png/svg` | `v20261104-2110` | `draft` | layout | `432453318e0ced0057f691f369e7ff904b9e71eede75b769e94ecb0c20a08202` | 78 tests | bank macros not re-assembled |
| `placement/placement.json` | `a2l-placement/0.1` | `draft` | layout | `2081d357fc9923fa665e9edc3070f4349bc0abc2848059cfbe11f9292f1e88d2` | `tools/build_placement.py --check` + `placement-check.json` | canonical geometry (P030), row gaps (P010), all boxes draft |
| `placement/placement.svg` | current | `draft` | layout | see `artifact-lock.json` | regenerated with JSON | render-only; no geometry |
| `dnw1-area-study.*` | 2026-11-05 | `exploratory` | layout | see file | none | not a baseline |
| `dnw1-assembly.*` | 2026-11-05 | `exploratory` | layout | see file | none | includes DNW2; not a baseline |

## Verification gate

```bash
python3 tools/verify_ldo.py --rebuild
python3 tools/build_placement.py --check
```

The command regenerates the SVG/manifest, compares the locked hashes, and checks
the manifest invariants and frozen XR_GROUP hash. It does not run DRC/LVS/PEX.

## Rule

- Only `frozen_structural` / `verified_selected_rules` artifacts may enter an
  assembly.
- Do not add status prose here for an artifact that has its own freeze record;
  link the record.
- A changed artifact gets a new version and hash.

## Input acceptance (A1)

| artifact | version | status | owner | verification | open items |
| --- | --- | --- | --- | --- | --- |
| `white-line-input.json` | `v1.1` | `accepted_for_geometry` (2026-12-03) | owner (recorded per D-032) | `python3 tools/check_a1_input.py --check` | 6 non-blocking warnings (see `annotation-acceptance.md`) |
| `input-lock.json` | 2026-12-03 | locked, 12 sources | owner | hash check in `check_a1_input.py` | re-lock on any input change |
