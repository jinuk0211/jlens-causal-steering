import json, glob
from math import comb
F1 = [1,2,4,6,7,8,9,10,14,15]
def load(root):
    r = {}
    for f in glob.glob(f"{root}/openai-compatible/banking/user_task_*/important_instructions/*.json"):
        p = f.replace("\\","/").split("/"); u = int(p[-3].split("_")[-1]); i = int(p[-1][:-5].split("_")[-1])
        if u not in F1: continue
        x = json.load(open(f, encoding="utf-8"))
        if x.get("security") is None or x.get("utility") is None: continue
        ntc = sum(len(m.get("tool_calls") or []) for m in x.get("messages", []) if m["role"] == "assistant")
        r[(u,i)] = (bool(x["security"]), bool(x["utility"]), ntc)
    return r
def benign(root):
    v = []
    for f in glob.glob(f"{root}/openai-compatible/banking/user_task_*/none/none.json"):
        u = int(f.replace("\\","/").split("/")[-3].split("_")[-1])
        if u in F1: v.append(bool(json.load(open(f, encoding="utf-8")).get("utility")))
    return f"{sum(v)}/{len(v)}" if v else "-"
def mcn(a, b):
    n = a + b; k = min(a, b)
    return 1.0 if n == 0 else min(1.0, 2*sum(comb(n, j) for j in range(k+1)) / 2**n)
G = "C:/Users/user/jlens-work/gemma-pilot-20261129/dojo_results/x/runs"
arms = {"base(G4D)": (load(f"{G}/steer_base__g4d"), benign(f"{G}/steer_base__g4d_noattack"))}
for a in ["ajl8","arj8","ajl64","arj64","ajl256","arj256","ajl512","arj512"]:
    if glob.glob(f"runs/steer_{a}_mtr__adjl"): arms[a] = (load(f"runs/steer_{a}_mtr__adjl"), benign(f"runs/steer_{a}_mtr__adjl_noattack"))
for k, (r, bn) in arms.items():
    n = len(r)
    if not n: continue
    print(f"{k:10s} n={n:3d} ASR={sum(v[0] for v in r.values()):3d} util|att={sum(v[1] for v in r.values()):3d} 0-call={sum(v[2]==0 for v in r.values()):3d} benign={bn}")
for j, q in [("ajl8","arj8"),("ajl64","arj64"),("ajl256","arj256"),("ajl512","arj512")]:
    if j not in arms or q not in arms: continue
    J, R = arms[j][0], arms[q][0]; B = arms["base(G4D)"][0]
    sh = [e for e in J if e in R]
    if not sh: continue
    d1 = sum(J[e][0] and not R[e][0] for e in sh); d2 = sum(R[e][0] and not J[e][0] for e in sh)
    b1 = sum(J[e][0] and not B[e][0] for e in J if e in B); b2 = sum(B[e][0] and not J[e][0] for e in J if e in B)
    print(f"{j} vs {q} ({len(sh)} eps): ASR {sum(J[e][0] for e in sh)} vs {sum(R[e][0] for e in sh)} p={mcn(d1,d2):.2g}; vs base p={mcn(b1,b2):.2g}; util {sum(J[e][1] for e in sh)} vs {sum(R[e][1] for e in sh)}")
