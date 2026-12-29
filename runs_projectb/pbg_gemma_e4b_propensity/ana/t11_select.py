"""Table 11 empty cells, Gemma-4-E4B-it (user 12-10): the violation row at N = 64 and the tool-name row at N = 8, same rules as the
filled cells of each row (s0vg: VIO_STEMS, L10-31, pick low; s0nm64g: NAME_STEMS, L10-40, pick high), N d^2 fixed within the row
(0.08 violation, 0.32 tool-name). First re-derives arms_s0vg.json and arms_s0nm64g.json from the restored inputs and stops on any
difference in the neuron sets. -> pb/arms_s0vg64.json, pb/arms_s0nm8g.json (pbx_radd.py adds radd)."""
import json
import math
import sys

import ab_pb as A

P = A.P
PB = P.PB

for ref, (st, l0, l1, pick, dose, k) in (("s0vg", (A.VIO_STEMS, 10, 31, "low", 0.1, 8)),
                                          ("s0nm64g", (A.NAME_STEMS, 10, 40, "high", -0.0707, 64))):
    tmp = PB / f"arms_chk_{ref}.json"
    if tmp.exists():
        tmp.unlink()
    A.mode_armsvio("s0", st, l0, l1, f"chk_{ref}", "check", pick, dose, k)
    a = json.loads(tmp.read_text(encoding="utf-8"))
    b = json.loads((PB / f"arms_{ref}.json").read_text(encoding="utf-8"))
    tmp.unlink()
    same = a["sets"] == b["sets"] and a["info"]["candidates"] == b["info"]["candidates"]
    print(f"CHECK {ref}: {'reproduced' if same else 'MISMATCH'} (candidates {a['info']['candidates']})", flush=True)
    if not same:
        sys.exit(9)

d64 = math.sqrt(0.08 / 64)
if not (PB / "arms_s0vg64.json").exists():
    A.mode_armsvio("s0", A.VIO_STEMS, 10, 31, "s0vg64",
                   "Table 11 (user 12-10): s0vg rule (E13, VIO_STEMS, L10-31, pick low) with 64 neurons at N d^2 = 0.08; pre-call window",
                   "low", d64, 64)
if not (PB / "arms_s0nm8g.json").exists():
    A.mode_armsvio("s0", A.NAME_STEMS, 10, 40, "s0nm8g",
                   "Table 11 (user 12-10): s0nm64g rule (NAME_STEMS, L10-40, pick high) with 8 neurons at N d^2 = 0.32; prename window",
                   "high", -0.2, 8)
for e in ("s0vg64", "s0nm8g"):
    s = json.loads((PB / f"arms_{e}.json").read_text(encoding="utf-8"))
    for f in (0, 1):
        ent = s["sets"][f"H1024@{f}"][s["cats"][0]]
        print(f"BUILT {e} fold {f}: k {len(ent)}, N d^2 {len(ent) * s['info']['dose'] ** 2:.4f}, "
              f"candidates {s['info']['candidates']}, layers {sorted({x[0] for x in ent})}", flush=True)
