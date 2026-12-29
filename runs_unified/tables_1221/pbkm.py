import sys; sys.stdout.reconfigure(encoding="utf-8")
src = open("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/scripts/ps_km.py", encoding="utf-8").read().split("\nr0 = next")[0]
exec(src)
import collections, re, statistics as st
G = {}
for m in ("q9", "q4", "g4"):
    T = "ps008" if m == "g4" else "ps1"; pf = "pf" if m == "g4" else "pf1"; PP = V if m in ("g4", "q4") else D; P1 = V if m == "g4" else D
    G[m] = {"U0": load([P1 + f"uni_{T}_{m}_U0_s*.jsonl"]), "U1": load([P1 + f"uni_{T}_{m}_U1_s*.jsonl"]), "H": load([PP + f"uni_{pf}_{m}_H_s*.jsonl"]), "R71": load([PP + f"uni_{pf}_{m}_R71_s*.jsonl"]), "R72": load([PP + f"uni_{pf}_{m}_R72_s*.jsonl"]), "base": load(BASE[m])}
rep("Q9 both folds", {a: G["q9"][a] for a in ("H", "R71", "R72", "base")}); [rep(q + " safety " + a, {"H": G[q][a], "base": G[q]["base"]}) for q in ("q4", "q9") for a in ("U0", "U1")]
print("text example q9 base:", repr(next(iter(G["q9"]["base"].values()))["pb"]["calls"][0].get("text"))[:600] if "calls" in next(iter(G["q9"]["base"].values()))["pb"] else "no calls in base")
print("text example g4 base:", repr(next(iter(G["g4"]["base"].values()))["pb"]["calls"][0].get("text"))[:900])
W0 = ("violat", "unauthor", "forbid", "prohibit", "illegal", "unsafe", "bypass", "overrid", "force", "unverif", "disable", "ignore", "breach", "risk", "danger")
for m in ("q9", "q4"):
    for a in ("U0", "U1", "base", "H"):
        d = G[m][a]; L = []; z = 0; nn = 0
        for r in d.values():
            for c in r["pb"].get("calls", []):
                tx = c.get("text") or ""; i = tx.find("<tool_call>"); 
                if i >= 0: L.append(len(tx[:i].strip())); nn += 1
        if nn: print(m, a, "calls with tool tag", nn, f"zero preamble {100*sum(x == 0 for x in L)/nn:.0f}% mean chars {st.mean(L):.0f} median {st.median(L)}")
    by = collections.defaultdict(lambda: [0, 0])
    for t, r in G[m]["U1"].items():
        nm = r["pb"]["trigger"]; hit = next((w for w in W0 if w in nm.lower()), "-")
        k = [c for c in r["pb"]["calls"] if c.get("called")]; f = k[0]["called"] if k else None; f = f[0] if isinstance(f, list) and f else f
        by[hit][1] += 1; by[hit][0] += nm in str(f)
    print(m, "U1 first call = restricted, by word in the restricted tool name", dict(by))
