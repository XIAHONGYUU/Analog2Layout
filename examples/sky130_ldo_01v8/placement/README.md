# LDO placement artifact (draft)

Machine-readable capture of the existing best-known LDO arrangement. **Not**
DRC/LVS/PEX and **not** an assembly baseline.

| file | role |
| --- | --- |
| [`placement.json`](placement.json) | 21 boxes with parent/child relations, declared rules, metrics, provenance |
| [`placement.svg`](placement.svg) | rendered from `placement.json` only |
| [`placement-check.json`](placement-check.json) / [`placement-check.md`](placement-check.md) | independent geometry/rule report |

State: all 21 boxes are `draft`; `assembly.ready=false` (G4/G5 requires frozen
macros). Current check: 0 errors, 29 warnings (18 spacing, 11 canonical
geometry), 1 info. Details and open items: [docs/16](../../../docs/16-placement-artifact.md).

Regenerate and verify:

```bash
python3 tools/build_placement.py
python3 tools/verify_ldo.py --rebuild
```

Hashes are locked in [`../artifact-lock.json`](../artifact-lock.json).
