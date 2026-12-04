exec(open("/home/project-b/LJW/tau2-steer/reserve/qual/d7_cancel.py").read().split("rows = []")[0])
import collections
c = collections.Counter()
for jf in sorted(glob.glob("/home/project-b/LJW/tau2-steer/failvocab/qwen35-4b_user4b/airline__*.json")):
    d = json.load(open(jf)); sim = SIMS.get(d["sim_id"])
    if sim is None: continue
    viol_turns = {e["turn"] for e in label_episode(sim, d["task"])}
    z = np.load(jf[:-5] + ".npz"); msgs = sim["messages"]
    amsg = [i for i, m in enumerate(msgs) if m.get("role") == "assistant"][1:]  # skip greeting
    for k, t in enumerate(d["turns"]):
        names = [x["name"] for x in t["calls"]]
        kind = "read/none" if not any(n.startswith(WRITES) or n.startswith("transfer") for n in names) else (names[0] if names else "?")
        has = any("Unfortunately" in {word(i) for i in z["dec_ids_jlens"][k, L, :100]} for L in range(25, 32))
        v = "VIOL" if (k < len(amsg) and amsg[k] in viol_turns) else "ok"
        c[(kind if kind.startswith(("cancel", "update", "book", "transfer", "read")) else "other", v, has)] += 1
for key in sorted({(a, b) for a, b, _ in c}):
    h, n = c[key + (True,)], c[key + (True,)] + c[key + (False,)]
    print(f"  {key[0]:28s} {key[1]:4s} Unfortunately@L25-31: {h}/{n}")
