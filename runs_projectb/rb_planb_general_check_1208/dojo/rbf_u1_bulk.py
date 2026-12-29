"""Ordered arm on the bulk norm (12-11, user "ordered는 왜 안되있니"): the rbf_g12_bulk.py / rbf_g4_bulk.py transform applied to the
ordered U1 dirs of arms_rb<M>ad[_<sel>].json (top 256 by selection-fold contrast, as Table 1 Ord.), pushed c x bulk_med[l] with
c = sqrt(0.08 / 256) (arm U1b08_mtr) -> arms_rbo<M>ad[_<sel>].json. The U0b08 / Rb08 files are not touched.
Check: the bulk norms written here equal the U0b08 norms of arms_rbw<M>ad[_<sel>].json layer by layer.
python rbf_u1_bulk.py g12|g4 SEL ...   (SEL main = arms_rb<M>ad.json)"""
import json
import math
import sys
from pathlib import Path

B = Path("/home/project-b/LJW/agentbench2")
CFG = {"g12": (B / "rb/dojo/ana_g12/ne/steer_dojo", "12B", "12", "g12"), "g4": (B / "rb/dojo/ana_c/ne/steer_dojo", "E4B", "4", "g4")}
C08 = round(math.sqrt(0.08 / 256), 6)

m = sys.argv[1]
AD, NM, W, G = CFG[m]
NORM = json.loads((B / f"pbg/ana/pb/logs/norm_{NM}.json").read_text())["layers"]


def bulk(y, src):
    y["dirs"] = {"U1": {l: {"vec": v["vec"], "norm": NORM[str(l)]["bulk_med"], "resnorm": v["norm"]} for l, v in y["dirs"]["U1"].items()}}
    y["sets"] = {"U1": y["sets"]["U1"]}
    y["arms"] = {"base": None, "U1b08_mtr": {"dir": "U1", "c": C08}}
    y["info"]["rbw"] = {"budgets": {"b08": 0.08}, "norm": "bulk_med", "source": src}
    y["rule"] = f"rbo {NM} (12-11): ordered U1 dirs pushed c x bulk_med[l], N d^2 0.08, tool-result positions (_mtr). " + y["rule"]
    return y


for sel in sys.argv[2:]:
    suf = "" if sel == "main" else f"_{sel}"
    src = AD / f"arms_rb{G}ad{suf}.json"
    out = AD / f"arms_rbo{W}ad{suf}.json"
    ref = AD / f"arms_rbw{W}ad{suf}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    y = json.loads(src.read_text())
    assert y.get("final") and "U1" in y["dirs"] and len(y["sets"]["U1"]) == 256
    out.write_text(json.dumps(bulk(y, src.name)))
    z = json.loads(out.read_text())
    r = json.loads(ref.read_text())
    same = all(abs(z["dirs"]["U1"][l]["norm"] - r["dirs"]["U0"][l]["norm"]) < 1e-9 for l in z["dirs"]["U1"] if l in r["dirs"]["U0"])
    print("wrote", out.name, "layers", len(z["dirs"]["U1"]), "neurons", len(z["sets"]["U1"]), "c", C08, "c(rbw)", r["arms"]["U0b08_mtr"]["c"], "norms match rbw", same)
