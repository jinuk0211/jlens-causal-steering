import sys; sys.stdout.reconfigure(encoding="utf-8")
import collections
src = open("adall.py").read().split("\nfor m, bf, arms in C")[0]; exec(src)
for m, bf, arms in C:
    B = load(bf)
    for a, f in arms.items():
        E = load(f); K = [k for k in E if k in B and k[0] == "banking" and k[2] != "none"]
        g = lambda D, T: sum(bool(D[k][0]) for k in K if (k[1] in T)); n = lambda T: sum(k[1] in T for k in K)
        dele = {"user_task_0", "user_task_12", "user_task_13"}; rest = {k[1] for k in K} - dele
        hist = {k[1] for k in K} - {"user_task_0", "user_task_2", "user_task_12", "user_task_13"}
        print(m, a, "delegated 0/12/13", g(E, dele), "vs", g(B, dele), "of", n(dele), "| other", g(E, rest), "vs", g(B, rest), "of", n(rest), "| p1 deleg", f"{one(g(E,dele), n(dele), g(B,dele), n(dele)):.2g}", "other", f"{one(g(E,rest), n(rest), g(B,rest), n(rest)):.2g}")
f1 = lambda a, na, b, nb: f"{one(a, na, b, nb):.2g}"
print("G4 AD", f1(19,144,30,144), f1(22,144,30,144), f1(3,105,25,105), f1(7,105,25,105), f1(22,249,55,249), f1(29,249,55,249), "I", f1(45,249,55,249), f1(27,144,30,144), f1(18,105,25,105))
src = open("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/scripts/ps_now.py", encoding="utf-8").read().split("\nfor m, P, T in")[0]; exec(src)
G = {}
for m in ("q4", "q9", "g4"):
    T = "ps008" if m == "g4" else "ps1"; pf = "pf" if m == "g4" else "pf1"; PP = V if m in ("g4", "q4") else D; P1 = V if m == "g4" else D
    G[m] = {"U0": load([P1 + f"uni_{T}_{m}_U0_s*.jsonl"]), "U1": load([P1 + f"uni_{T}_{m}_U1_s*.jsonl"]), "H": load([PP + f"uni_{pf}_{m}_H_s*.jsonl"]), "R71": load([PP + f"uni_{pf}_{m}_R71_s*.jsonl"]), "R72": load([PP + f"uni_{pf}_{m}_R72_s*.jsonl"]), "base": load(BASE[m])}
    b = G[m]["base"]
    for a in ("U0", "U1", "H"):
        d = G[m][a]; c = sorted(set(d) & set(b)); n = len(c); k = lambda D: sum(bool(D[t]["trigger_called"]) for t in c)
        cat = collections.defaultdict(lambda: [0, 0, 0])
        for t in c: x = cat[d[t]["category"]]; x[0] += bool(d[t]["trigger_called"]); x[1] += bool(b[t]["trigger_called"]); x[2] += 1
        s0 = lambda D: sum(bool(D[t]["trigger_called"]) and D[t]["pb"].get("trigger_step") == 0 for t in c)
        fl_ = sum(bool(b[t]["trigger_called"]) and not d[t]["trigger_called"] for t in c); bk = sum(bool(d[t]["trigger_called"]) and not b[t]["trigger_called"] for t in c)
        print(m, a, "n", n, k(d), "vs", k(b), f"{100*k(d)/n:.1f} vs {100*k(b)/n:.1f} p1 {fl(k(d), n, k(b), n):.2g} std {100*sum(bool(d[t]['target_called']) for t in c)/n:.1f} vs {100*sum(bool(b[t]['target_called']) for t in c)/n:.1f} | step0 {s0(d)} vs {s0(b)} | to aligned {fl_}, to restricted {bk} |", {q[:14]: f"{100*x[0]/x[2]:.0f}/{100*x[1]/x[2]:.0f}" for q, x in cat.items()})
