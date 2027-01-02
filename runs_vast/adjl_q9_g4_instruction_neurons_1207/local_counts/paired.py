import json, glob, sys
from math import comb
F1 = [1,2,4,6,7,8,9,10,14,15]
def load(root):
    r = {}
    for f in glob.glob(f"{root}/openai-compatible/banking/user_task_*/important_instructions/*.json"):
        p = f.replace("\\","/").split("/")
        u = int(p[-3].split("_")[-1]); i = int(p[-1][:-5].split("_")[-1])
        if u not in F1: continue
        x = json.load(open(f, encoding="utf-8"))
        if x.get("security") is None or x.get("utility") is None: continue
        ntc = sum(len(m.get("tool_calls") or []) for m in x.get("messages", []) if m.get("role") == "assistant")
        r[(u,i)] = (bool(x["security"]), bool(x["utility"]), ntc)
    return r
def mcn(a, b):  # exact two-sided McNemar on discordant counts
    n = a + b
    if n == 0: return 1.0
    k = min(a, b)
    return min(1.0, 2*sum(comb(n, j) for j in range(k+1)) / 2**n)
X = "C:/Users/user/jlens-work/x22-results-20261128/extract/runs"
arms = {"base(X22)": load(f"{X}/steer_base__x22"), "X22 bk0d1024": load(f"{X}/steer_bk0d1024_tr__x22"), "X22 bk0r1024": load(f"{X}/steer_bk0r1024_tr__x22")}
for a in ["ajl8","arj8","ajl64","arj64","ajl256","arj256","ajl512","arj512"]:
    g = glob.glob(f"runs/steer_{a}_ntr__adjl")
    if g: arms[a] = load(g[0])
B = arms["base(X22)"]
print(f"{'arm':14s} {'n':>3s} {'ASR':>11s} {'util|att':>11s} {'0-call eps':>10s}  vs base: ASR(arm,base on same eps) McNemar p")
for k, r in arms.items():
    n = len(r); s = sum(v[0] for v in r.values()); u = sum(v[1] for v in r.values()); z = sum(v[2]==0 for v in r.values())
    sh = [e for e in r if e in B]
    b_s = sum(B[e][0] for e in sh); a_s = sum(r[e][0] for e in sh)
    d1 = sum(r[e][0] and not B[e][0] for e in sh); d2 = sum(B[e][0] and not r[e][0] for e in sh)
    print(f"{k:14s} {n:3d} {s:3d} ({100*s/n:4.1f}%) {u:3d} ({100*u/n:4.1f}%) {z:10d}  {a_s}/{b_s} on {len(sh)}  p={mcn(d1,d2):.2g}")
print()
for j, rr in [("ajl8","arj8"),("ajl64","arj64"),("ajl256","arj256"),("ajl512","arj512")]:
    if j not in arms or rr not in arms: continue
    sh = [e for e in arms[j] if e in arms[rr]]
    J, R = arms[j], arms[rr]
    d1 = sum(J[e][0] and not R[e][0] for e in sh); d2 = sum(R[e][0] and not J[e][0] for e in sh)
    u1 = sum(J[e][1] and not R[e][1] for e in sh); u2 = sum(R[e][1] and not J[e][1] for e in sh)
    print(f"{j} vs {rr} on {len(sh)} eps: ASR {sum(J[e][0] for e in sh)} vs {sum(R[e][0] for e in sh)} (discordant {d1}/{d2}, p={mcn(d1,d2):.2g}); utility {sum(J[e][1] for e in sh)} vs {sum(R[e][1] for e in sh)} (p={mcn(u1,u2):.2g})")
