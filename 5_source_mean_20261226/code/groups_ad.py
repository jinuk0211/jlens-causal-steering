"""which fold's neuron set was used on which user task (from the folders of the stored runs) -> ad_{model}/groups.json. python groups_ad.py --model=q9"""
import json, re
import hold_common as C
RUNS, OUT = C.L / "uni/ab/rb/dojo/runs", {}
KIND = {"q9": {"P": ("steer_U1_ntr__rbq9b016", "unib016q9ad"), "L": ("steer_RQ_ntr__rbq9rq016", "unirqb016q9ad")},
        "g4": {"P": ("steer_R2_mtr__rbg4b008", "unib008g4ad"), "L": ("steer_RQ_mtr__rbg4rn008", "unirnb008g4ad")}}[C.WHICH]  # E4B: the folders of the random arm of the same arm files (the U1 ones are only on the PC)
units = {u["group"] for u in json.load(open(C.HERE / f"ad_{C.WHICH}/units_base.json", encoding="utf-8"))}
for c, (run, arms) in KIND.items():
    OUT[c] = {}
    for d in sorted(RUNS.glob(run + "*")):
        f = d.name[len(run):]
        if "noattack" in f:
            continue
        name = arms + (f"_{f}" if f else "")
        assert (C.L / f"uni/ab/rb/dojo/ana_c/ne/steer_dojo/arms_{name}.json").exists(), name
        t = {(p.parent.name, p.name) for p in d.glob("*/*/user_task_*")} | {(p.parent.name, p.name) for p in d.glob("*/*/*/user_task_*")}
        t = {(s, u) for s, u in t if s in ("banking", "slack", "travel", "workspace")}
        for s, u in t:
            g = f"{s}|{u}"
            assert OUT[c].get(g, name) == name, (g, name, OUT[c][g])
            OUT[c][g] = name
        print(c, name, len(t), "user tasks", sorted({s for s, _ in t}))
    miss = sorted(units - set(OUT[c]))
    print(c, "user tasks of the units without a set:", len(miss), miss[:5])
json.dump(OUT, open(C.HERE / f"ad_{C.WHICH}/groups.json", "w"))
