"""Port an E4B dose to Gemma-4-12B-it on the bulk norm (12-08). x1-resnorm radd of a 12B arms file is first spread by layer as
radd_l x bulk_med[l] / resnorm[l] (pbg/ana/pb/logs/norm_12B.json; 12B resnorm / bulk is 2.2-7.7 against E4B's 2.36 median, so x1 resnorm
collapsed tool calls on 12B: s0vt 12-08), then scaled per set fold by one factor c_f so that sum_l ||radd_l|| / bulk_med[l] of H@f equals
that of the E4B reference arms file (pbg/ana/pb/arms_<REF>.json with norm_E4B.json); rH@f gets the same per-layer factors and c_f.
python p12_scale.py pb/arms_SRC.json pb/arms_OUT.json REF"""
import json
import sys
from pathlib import Path

import numpy as np

src, dst, ref = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
if dst.exists():
    raise SystemExit(f"{dst} exists")
n12 = json.loads(Path("../../pbg/ana/pb/logs/norm_12B.json").read_text(encoding="utf-8"))["layers"]
nE = json.loads(Path("../../pbg/ana/pb/logs/norm_E4B.json").read_text(encoding="utf-8"))["layers"]
r = json.loads(Path(f"../../pbg/ana/pb/arms_{ref}.json").read_text(encoding="utf-8"))
s = json.loads(src.read_text(encoding="utf-8"))
push = lambda radd, nrm: sum(float(np.linalg.norm(np.asarray(v))) / nrm[l]["bulk_med"] for l, v in radd.items())
info = {}
for f in (0, 1):
    target = push(r["radd"][f"H1024@{f}"], nE)
    spread = {k: {l: np.asarray(v, dtype=np.float64) * n12[l]["bulk_med"] / n12[l]["resnorm"] for l, v in s["radd"][f"{k}@{f}"].items()}
              for k in ("H1024", "rH1024")}
    c = target / push(spread["H1024"], n12)
    for k in ("H1024", "rH1024"):
        s["radd"][f"{k}@{f}"] = {l: (v * c).tolist() for l, v in spread[k].items()}
    info[f"fold{f}"] = {"target_push_over_bulk": round(target, 3), "c": round(c, 4),
                        "H": round(push(s["radd"][f"H1024@{f}"], n12), 3), "rH": round(push(s["radd"][f"rH1024@{f}"], n12), 3)}
s["info"]["bulk_port"] = {"ref": ref, **info}
s["rule"] = (f"12B bulk-norm port of the E4B dose (p12_scale.py, ref E4B arms_{ref}.json): radd_l x bulk_med[l] / resnorm[l] x c_f, "
             f"sum push/bulk matched to the reference per set fold; " + s["rule"])
dst.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
print(dst.name, json.dumps(info))
