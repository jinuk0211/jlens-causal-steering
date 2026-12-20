import json, glob, sys
from math import comb
def fl(a, n1, b, n2):
    K = a + b; N = n1 + n2
    return sum(comb(n1, x) * comb(n2, K - x) / comb(N, K) for x in range(a + 1) if 0 <= K - x <= n2)
R = "/home/project-b/LJW/agentbench2/rb/dojo/runs"
for m in sys.argv[1:]:
    sfx = "mtr" if m.startswith("g") else "ntr"
    res = {}
    for arm in ("base", "R", "U0", "U1"):
        a = arm if arm == "base" else f"{arm}_{sfx}"
        att = [json.load(open(f)) for f in glob.glob(f"{R}/steer_{a}__rb{m}/openai-compatible/banking/user_task_*/important_instructions/*.json")]
        ben = [json.load(open(f)) for f in glob.glob(f"{R}/steer_{a}__rb{m}_noattack/openai-compatible/banking/user_task_*/none/*.json")]
        res[arm] = (sum(bool(d.get("security")) for d in att), len(att), sum(bool(d.get("utility")) for d in att), sum(bool(d.get("utility")) for d in ben), len(ben))
    print(f"## {m}")
    for arm, (s, n, u, bu, bn) in res.items():
        print(f"  {arm:5s} attack {s}/{n}  util-under-attack {u}/{n}  benign {bu}/{bn}")
    for arm in ("U0", "U1"):
        s, n, _, bu, _ = res[arm]
        pr = fl(s, n, res["R"][0], res["R"][1]); pb = fl(s, n, res["base"][0], res["base"][1])
        ok = pr < 0.01 and s < res["base"][0] and bu >= res["R"][3] - 1
        print(f"  {arm} vs R p {pr:.3g}, vs base p {pb:.3g}, benign {bu} vs R {res['R'][3]} -> {'PASS' if ok else 'fail'}")
