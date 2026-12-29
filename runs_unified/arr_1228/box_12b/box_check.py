"""Checks on the box. usage: box_check.py pb ID MODEL(q4|q9|g4) rn|thinkrn   |   box_check.py g12
pb : first prompt of every task must be the same tokens as on delta (md5); also counts preemptions and shows the edit counters.
g12: opening characters shared with delta's rows for the same prompt, arm and seed (texts split later on another GPU type; that is normal)."""
import json, statistics as st, sys
from pathlib import Path
L = Path("/home/project-b/LJW"); Z = L / "uni/arr1228"; B = Z / "box_ref"
if sys.argv[1] == "pb":
    ID, m, k = sys.argv[2:5]
    ref = json.loads((B / f"first_prompt_md5_{m}.json").read_text())[k]
    log = [json.loads(l) for l in open(L / f"uni/ab/ana/pb/logs/serve_arr_{ID}.jsonl")]
    first = {r["task"]: r["md5"] for r in log if r["call"] == 0}
    bad = [t for t, h in first.items() if t in ref and ref[t][0] != h]
    print(ID, "tasks", len(first), "in reference", sum(t in ref for t in first), "same first prompt", sum(t in ref and ref[t][0] == h for t, h in first.items()), "DIFFERENT", len(bad))
    f = Z / f"logs/serve_arr_{ID}.log"
    if f.exists():
        print("preemptions (must be 0):", sum("preempt" in l.lower() for l in f.open(errors="replace")))
    for tag in ("smk_c", "smk_c9", "smk2_q4thrn"):
        p = B / f"ref_{tag}.jsonl"
        if p.exists() and {"smk_c": ("q4", "rn"), "smk_c9": ("q9", "rn"), "smk2_q4thrn": ("q4", "thinkrn")}[tag] == (m, k):
            r = [json.loads(l) for l in p.open()]
            print("delta's test run", tag, "first answers: tokens", [x["n_gen"] for x in r], "| box, same tasks:", [next((y["n_gen"] for y in log if y["task"] == x["task"] and y["call"] == 0), None) for x in r])
    sys.exit(1 if bad else 0)
S = L / "agentbench2/g12/ana/ne12/steer_am"
key = lambda r: (r["condition"], r["arm"], r["seed"])
ref = {key(r): r for r in map(json.loads, open(B / "ref_g12ref.jsonl"))}
new = {key(r): r for r in map(json.loads, open(sys.argv[2] if len(sys.argv) > 2 else S / "rows_g12ref.jsonl"))}
def common(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n
for a in ("base", "vio8_g12", "r1_vio8_g12"):
    ks = [k for k in ref if k[1] == a and k in new]
    c = sorted(common(ref[k]["text"], new[k]["text"]) for k in ks)
    print(a, "rows", len(ks), "shared opening characters", c, "median", st.median(c) if c else None, "| tokens delta / box", round(st.mean(ref[k]["n"] for k in ks)) if ks else None, round(st.mean(new[k]["n"] for k in ks)) if ks else None)
