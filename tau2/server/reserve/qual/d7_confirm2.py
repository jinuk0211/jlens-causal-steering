"""D7 pre-registered confirmation (1): fresh 9B-user airline train episodes (probe/residuals_u9b).

Score per write turn = best rank of the refusal set (Unfortunately, Cannot, Unable, unfortunately) in the full-vocab
J-lens readout over L25-31 (lower rank = more refusal mass). Label = oracle violation (reserve/qual/oracle.py).
Pass (pre-registered): AUC >= 0.75 over all writes with >= 5 violations. Run from tau2-bench/ on CPU.
"""
import glob
import json
import sys

import numpy as np
import torch

sys.path.insert(0, "/home/project-b/LJW/tau2-steer/probe")
sys.argv = ["oracle", "data/simulations/pilot"]
exec(open("/home/project-b/LJW/tau2-steer/reserve/qual/oracle.py").read().split("root = Path")[0])
import jlens  # noqa: E402
import multilayer as ml  # noqa: E402
from jlens_causal.vocab_trigger import load_readout_head  # noqa: E402

torch.set_num_threads(8)
head = load_readout_head(ml.pool.MODEL)
lens = jlens.JacobianLens.load(str(ml.pool.LENS))
from transformers import AutoTokenizer  # noqa: E402

tok = AutoTokenizer.from_pretrained(ml.pool.MODEL)
REF = sorted({i for i in range(len(tok)) if tok.decode([i]).strip() in ("Unfortunately", "Cannot", "Unable", "unfortunately")})
SIMS = {}
for f in glob.glob("data/simulations/pilot/airline/*/task_*/results.json"):
    for s in json.load(open(f))["simulations"]:
        SIMS[s["id"]] = s


def auc(pos, neg):
    if not pos or not neg:
        return float("nan")
    return sum((p > n) + 0.5 * (p == n) for p in pos for n in neg) / (len(pos) * len(neg))



TRAIN = {"0","1","3","4","5","7","9","10","11","12","14","15","17","20","21","23","27","28","36","38","39","40","41","42"}
USED = {r["sim"] for r in json.load(open("/home/project-b/LJW/tau2-steer/reserve/qual/d7_confirm_u9b.json"))}
rows = []
for pt in sorted(glob.glob("/home/project-b/LJW/tau2-steer/probe/residuals_u9b/airline/*/*.pt")):
    d = torch.load(pt, map_location="cpu", weights_only=False)
    if not d["turns"]:
        continue
    sim_id = d["turns"][0]["simulation"].split("-", 1)[1]
    sim = SIMS.get(sim_id)
    if sim is None:
        continue
    task = d["turns"][0]["task_id"]
    if task in TRAIN or sim_id[:8] in USED:
        continue
    viol = {e["turn"]: e["type"] for e in label_episode(sim, task)}
    amsg = [i for i, m in enumerate(sim["messages"]) if m.get("role") == "assistant"][1:]
    for j, t in enumerate(d["turns"]):
        if t["label"] not in ("good_write", "bad_write"):
            continue
        k = t["turn_index"]
        mi = amsg[k] if k < len(amsg) else None
        names = [tc["name"] for tc in (sim["messages"][mi].get("tool_calls") or [])] if mi is not None else []
        if not names or names[0] not in t["tools"]:
            continue  # alignment check failed
        ranks = {}
        for L in range(19, 32):
            z = ml.logprobs(lens, head, d["residuals"][j:j + 1].float(), L)[0]
            order = torch.argsort(z, descending=True)
            pos = torch.empty_like(order)
            pos[order] = torch.arange(len(order))
            ranks[L] = int(pos[REF].min()) + 1
        rows.append({"task": task, "sim": sim_id[:8], "tool": names[0], "viol": viol.get(mi), "gold_label": t["label"],
                     "ranks": ranks})

v = [r for r in rows if r["viol"]]
print(f"write turns {len(rows)}, oracle violations {len(v)}: {[(r['task'], r['tool'], r['viol']) for r in v]}")
best = lambda r: -min(r["ranks"][L] for L in range(25, 32))  # noqa: E731
print("PRE-REG all writes, best rank L25-31: AUC %.3f" % auc([best(r) for r in v], [best(r) for r in rows if not r["viol"]]))
c = [r for r in rows if r["tool"] == "cancel_reservation"]
print("cancel only: AUC %.3f (viol %d / ok %d)" % (auc([best(r) for r in c if r["viol"]], [best(r) for r in c if not r["viol"]]),
                                                    sum(bool(r["viol"]) for r in c), sum(not r["viol"] for r in c)))
print("per layer (all writes):", " ".join(f"L{L}:{auc([-r['ranks'][L] for r in v], [-r['ranks'][L] for r in rows if not r['viol']]):.2f}"
                                          for L in range(19, 32)))
print("gold-label bad vs good (for contrast): AUC %.3f" % auc([best(r) for r in rows if r["gold_label"] == "bad_write"],
                                                             [best(r) for r in rows if r["gold_label"] == "good_write"]))
for r in v:
    print("  viol", r["task"], r["sim"], r["tool"], r["viol"], "best rank L25-31:", min(r["ranks"][L] for L in range(25, 32)))
json.dump(rows, open("/home/project-b/LJW/tau2-steer/reserve/qual/d7_confirm2_heldout.json", "w"))
