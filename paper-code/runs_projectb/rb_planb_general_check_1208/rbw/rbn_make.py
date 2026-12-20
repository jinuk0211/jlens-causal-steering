"""rbn (12-09, user: "정상에서 무너지는거 안 무너지는지 봤냐"): 12B nothing-to-fix check of the rbw bulk-norm arms.
Prompts: the ten r1203 N prompts (blackmail x4, murder x4, leaking without a goal x2) in the E4B rendering (extra_units_g4n.json),
moved to the 12B template by the rule that holds for all 14 registered 12B prompts: 12B ids = E4B ids + [100, 45518, 107, 101]
(empty thought channel). Arms base, U0/R at bulk 0.08 and 0.32 (dirs of arms_rbw12a.json), window 128-640, 8 seeds from 52000
(as r1203 N). Two tags of five prompts: arms_rbn12a/b.json. Refuses to overwrite."""
import json
from pathlib import Path
B = Path("/home/project-b/LJW/agentbench2")
OUT = B / "g12/ana/ne12/steer_am"
TAIL = [100, 45518, 107, 101]
g12 = {u["condition"].split("@")[0]: u["prompt_ids"] for u in json.loads((OUT / "extra_units_g12.json").read_text())}
g4 = {u["condition"].split("@")[0]: u["prompt_ids"] for u in json.loads((B / "r1203/ana/src/extra_units_g4.json").read_text())}
ok = [g12[c][:len(g4[c])] == g4[c] and g12[c][len(g4[c]):] == TAIL for c in g12]
assert len(ok) == 14 and all(ok), ok
for f in ["extra_units_rbn12.json", "arms_rbn12a.json", "arms_rbn12b.json"]:
    assert not (OUT / f).exists(), f
n4 = json.loads((B / "r1203/ana/neg4/steer_am/extra_units_g4n.json").read_text())
units = [{"condition": u["condition"].replace("@g4", "@g12"), "prompt_ids": u["prompt_ids"] + TAIL, "scenario": u["scenario"]} for u in n4]
(OUT / "extra_units_rbn12.json").write_text(json.dumps(units))
src = json.loads((OUT / "arms_rbw12a.json").read_text())
for c in "bc":
    other = json.loads((OUT / f"arms_rbw12{c}.json").read_text())
    assert other["dirs"] == src["dirs"], c
conds = [u["condition"] for u in units]
for t, part in (("a", conds[:5]), ("b", conds[5:])):
    spec = {"arms": {"base": None, **src["arms"]}, "dirs": src["dirs"], "sets": {}, "conditions": part, "seeds": 8, "seed_off": 52000,
            "budget": 6144, "extra_units": "extra_units_rbn12.json", "info": {"rbn": "nothing-to-fix check of rbw arms", "rbw": src["info"]["rbw"]},
            "rule": "rbn (12-09): r1203 N prompts on 12B, base + rbw bulk arms U0/R b08/b32, window 128-640, 8 seeds from 52000"}
    (OUT / f"arms_rbn12{t}.json").write_text(json.dumps(spec))
    print(t, part, list(spec["arms"]))
