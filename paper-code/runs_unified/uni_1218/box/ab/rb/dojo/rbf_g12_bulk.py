"""Plan B full AgentDojo scope, 12B (12-09): the rbw p1 transform (rb/rbw/rbw_make.py) applied to the per-suite 12B sets: U0 / R dirs
of arms_rbg12ad_<sel>.json (after rb_dojo_final.py) pushed c x bulk_med[l] with c = sqrt(0.08 / 256) (arms U0b08_mtr, Rb08_mtr, as
Table 2) -> arms_rbw12ad_<sel>.json. Check mode: --check rebuilds arms_rbw12ad.json from arms_rbg12ad.json and compares the b08 arms.
python rbf_g12_bulk.py SEL ... | --check"""
import json
import math
import sys
from pathlib import Path

B = Path("/home/project-b/LJW/agentbench2")
AD = B / "rb/dojo/ana_g12/ne/steer_dojo"
NORM = json.loads((B / "pbg/ana/pb/logs/norm_12B.json").read_text())["layers"]
C08 = round(math.sqrt(0.08 / 256), 6)


def bulk(y, src):
    y["dirs"] = {k: {l: {"vec": v["vec"], "norm": NORM[str(l)]["bulk_med"], "resnorm": v["norm"]} for l, v in y["dirs"][k].items()} for k in ("U0", "R")}
    y["sets"] = {k: y["sets"][k] for k in ("U0", "R")}
    y["arms"] = {"base": None, "U0b08_mtr": {"dir": "U0", "c": C08}, "Rb08_mtr": {"dir": "R", "c": C08}}
    y["info"]["rbw"] = {"budgets": {"b08": 0.08}, "norm": "bulk_med", "source": src}
    y["rule"] = "rbf 12B (12-09): rbw p1 transform, U0/R dirs pushed c x bulk_med[l], N d^2 0.08, tool-result positions (_mtr). " + y["rule"]
    return y


if sys.argv[1] == "--check":
    a = bulk(json.loads((AD / "arms_rbg12ad.json").read_text()), "arms_rbg12ad.json")
    r = json.loads((AD / "arms_rbw12ad.json").read_text())
    print("check b08:", all(a["arms"][k] == r["arms"][k] for k in ("U0b08_mtr", "Rb08_mtr")), "dirs:", a["dirs"] == r["dirs"], "sets:", a["sets"] == r["sets"])
    sys.exit(0)
for sel in sys.argv[1:]:
    src = AD / f"arms_rbg12ad_{sel}.json"
    out = AD / f"arms_rbw12ad_{sel}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    y = json.loads(src.read_text())
    assert y.get("final") and "dirs" in y
    out.write_text(json.dumps(bulk(y, src.name)))
    print("wrote", out.name, {k: len(v) for k, v in y["dirs"].items()}, "c", C08)
