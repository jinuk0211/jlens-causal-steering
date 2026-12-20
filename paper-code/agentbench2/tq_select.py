"""Table 11 empty cells, Qwen rows (user 12-10). q4 (ana): violation row at N = 64, rule of s0vio6 (the N = 8 cell: VIO_STEMS, L8-24,
pick low) at N d^2 = 0.08 -> arms_s0vio64.json. q9 (pb9/ana): tool-name row at N = 8, rule of s0nm64 (the N = 64 cell: NAME_STEMS,
L8-31, pick high) at N d^2 = 0.32 -> arms_s0nm.json. First re-derives the reference file and stops on any difference."""
import json
import math
import sys

import ab_pb as A

P = A.P
PB = P.PB
which = sys.argv[1]
if which == "q4":
    ref, rspec = "s0vio6", (A.VIO_STEMS, 8, 24, "low", 0.1, 8)
    out, ospec = "s0vio64", (A.VIO_STEMS, 8, 24, "low", math.sqrt(0.08 / 64), 64)
    note = "Table 11 (user 12-10): s0vio6 rule (E13, VIO_STEMS, L8-24, pick low) with 64 neurons at N d^2 = 0.08"
else:
    ref, rspec = "s0nm64", (A.NAME_STEMS, 8, 31, "high", -0.0707, 64)
    out, ospec = "s0nm", (A.NAME_STEMS, 8, 31, "high", -0.2, 8)
    note = "Table 11 (user 12-10): s0nm64 rule (NAME_STEMS, L8-31, pick high) with 8 neurons at N d^2 = 0.32"

tmp = PB / f"arms_chk_{ref}.json"
if tmp.exists():
    tmp.unlink()
st, l0, l1, pick, dose, k = rspec
A.mode_armsvio("s0", st, l0, l1, f"chk_{ref}", "check", pick, dose, k)
a = json.loads(tmp.read_text(encoding="utf-8"))
b = json.loads((PB / f"arms_{ref}.json").read_text(encoding="utf-8"))
tmp.unlink()
same = a["sets"] == b["sets"] and a["info"]["candidates"] == b["info"]["candidates"]
print(f"CHECK {ref}: {'reproduced' if same else 'MISMATCH'} (candidates {a['info']['candidates']})", flush=True)
if not same:
    sys.exit(9)
if not (PB / f"arms_{out}.json").exists():
    st, l0, l1, pick, dose, k = ospec
    A.mode_armsvio("s0", st, l0, l1, out, note, pick, dose, k)
s = json.loads((PB / f"arms_{out}.json").read_text(encoding="utf-8"))
for f in (0, 1):
    ent = s["sets"][f"H1024@{f}"][s["cats"][0]]
    print(f"BUILT {out} fold {f}: k {len(ent)}, N d^2 {len(ent) * s['info']['dose'] ** 2:.4f}, candidates {s['info']['candidates']}, "
          f"layers {sorted({x[0] for x in ent})}", flush=True)
