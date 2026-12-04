exec(open("/home/project-b/LJW/tau2-steer/reserve/qual/d7_rank.py").read().split("import collections")[0])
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
        for L in range(12, 32):
            S[("all", L)][v].append(score(z, k, CAN, (L, L + 1)))
            if names[0] == "cancel_reservation": S[("cancel", L)][v].append(score(z, k, CAN, (L, L + 1)))
for grp in ("all", "cancel"):
    print(grp, " ".join(f"L{L}:{auc(S[(grp, L)]['VIOL'], S[(grp, L)]['ok']):.2f}" for L in range(12, 32)))
