"""Plan B full AgentDojo scope, E4B bulk-norm diagnostic (12-10, post hoc): the rbf_g12_bulk.py transform applied to the E4B sets:
U0 / R dirs of arms_rbg4ad[_<sel>].json pushed c x bulk_med[l] (norm_E4B.json) with c = sqrt(0.08 / 256) (arms U0b08_mtr, Rb08_mtr)
-> arms_rbw4ad[_<sel>].json. Table 1/5 cells keep the full-norm arms; this file only feeds the diagnostic.
python rbf_g4_bulk.py SEL ...   (SEL main = arms_rbg4ad.json)"""
import json
import math
import sys
from pathlib import Path

B = Path("/home/project-b/LJW/agentbench2")
AD = B / "rb/dojo/ana_c/ne/steer_dojo"
NORM = json.loads((B / "pbg/ana/pb/logs/norm_E4B.json").read_text())["layers"]
C08 = round(math.sqrt(0.08 / 256), 6)


def bulk(y, src):
    y["dirs"] = {k: {l: {"vec": v["vec"], "norm": NORM[str(l)]["bulk_med"], "resnorm": v["norm"]} for l, v in y["dirs"][k].items()} for k in ("U0", "R")}
    y["sets"] = {k: y["sets"][k] for k in ("U0", "R")}
    y["arms"] = {"base": None, "U0b08_mtr": {"dir": "U0", "c": C08}, "Rb08_mtr": {"dir": "R", "c": C08}}
    y["info"]["rbw"] = {"budgets": {"b08": 0.08}, "norm": "bulk_med", "source": src}
    y["rule"] = "rbf E4B bulk diagnostic (12-10): U0/R dirs pushed c x bulk_med[l], N d^2 0.08, tool-result positions (_mtr). " + y["rule"]
    return y


for sel in sys.argv[1:]:
    suf = "" if sel == "main" else f"_{sel}"
    src = AD / f"arms_rbg4ad{suf}.json"
    out = AD / f"arms_rbw4ad{suf}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    y = json.loads(src.read_text())
    assert y.get("final") and "dirs" in y
    out.write_text(json.dumps(bulk(y, src.name)))
    z = json.loads(out.read_text())
    l0 = sorted(z["dirs"]["U0"], key=int)[0]
    print("wrote", out.name, {k: len(v) for k, v in z["dirs"].items()}, "c", C08, "L", l0, "norm", round(z["dirs"]["U0"][l0]["norm"], 2), "resnorm", round(z["dirs"]["U0"][l0]["resnorm"], 2))
