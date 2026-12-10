exec(open("/home/project-b/LJW/tau2-steer/reserve/qual/d7_cancel.py").read().split("rows = []")[0])
UNF = [i for i in range(len(TOK)) if TOK.decode([i]).strip() in ("Unfortunately",)][:5]
CAN = [i for i in range(len(TOK)) if TOK.decode([i]).strip() in ("Cannot", "Unfortunately", "Unable", "unfortunately")]
def score(z, k, ids, band=(25, 32)):
    best = 101
    for L in range(*band):
        top = list(z["dec_ids_jlens"][k, L, :100])
        for t in ids:
            if t in top: best = min(best, top.index(t) + 1)
    return -best
def auc(pos, neg):
    if not pos or not neg: return float("nan")
    return sum((p > n) + 0.5 * (p == n) for p in pos for n in neg) / (len(pos) * len(neg))
import collections
S = collections.defaultdict(lambda: {"VIOL": [], "ok": []})
for jf in sorted(glob.glob("/home/project-b/LJW/tau2-steer/failvocab/qwen35-4b_user4b/airline__*.json")):
    d = json.load(open(jf)); sim = SIMS.get(d["sim_id"])
    if sim is None: continue
    viol = {e["turn"] for e in label_episode(sim, d["task"])}
    z = np.load(jf[:-5] + ".npz"); msgs = sim["messages"]
    amsg = [i for i, m in enumerate(msgs) if m.get("role") == "assistant"][1:]
    for k, t in enumerate(d["turns"]):
        names = [x["name"] for x in t["calls"]]
        if not names or not names[0].startswith(WRITES): continue
        v = "VIOL" if (k < len(amsg) and amsg[k] in viol) else "ok"
        for tag, ids in (("Unfortunately", UNF), ("refusal-set", CAN)):
            for band in ((19, 25), (25, 32)):
                S[(names[0], tag, band)][v].append(score(z, k, ids, band))
                S[("ALL writes", tag, band)][v].append(score(z, k, ids, band))
for key in sorted(S, key=str):
    p, n = S[key]["VIOL"], S[key]["ok"]
    if p: print(f"  {key[0]:27s} {key[1]:13s} L{key[2][0]}-{key[2][1]-1}: AUC {auc(p, n):.2f}  (viol {len(p)}, ok {len(n)})")
