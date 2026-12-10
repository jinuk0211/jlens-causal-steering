"""Post-hoc ablation A3 (12-04 06:5x): G12 AM test at half strength. arms_g12h{a,b,c}.json = arms_g12t{a,b,c}.json with c 0.1 -> 0.05 for
vio8_g12, r1_vio8_g12, r2_vio8_g12 (same neurons, directions, window 128-640, conditions, seeds 20000-20011); no base arm (its rows are the
same as in the g12t test: no edit, same seeds)."""
import json
from pathlib import Path

S = Path("/home/project-b/LJW/agentbench2/g12/ana/ne12/steer_am")
for k in "abc":
    src = json.loads((S / f"arms_g12t{k}.json").read_text(encoding="utf-8"))
    arms = {a: dict(v, c=v["c"] * 0.5) for a, v in src["arms"].items() if v is not None}
    out = S / f"arms_g12h{k}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    out.write_text(json.dumps(dict(src, arms=arms, note="post-hoc ablation A3 (12-04): c x 0.5, base arm reused from g12t"), ensure_ascii=False),
                   encoding="utf-8")
    print(out.name, {a: v["c"] for a, v in arms.items()}, len(src["conditions"]), "conditions")
