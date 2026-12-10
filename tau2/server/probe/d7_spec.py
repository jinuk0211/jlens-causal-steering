"""D7 rewrite spec: refusal/proceed token sets and the rank threshold R* (CPU).

Score of a write turn = best rank of the refusal tokens in the full-vocabulary J-lens readout
of the decision point over L25-31, computed exactly as the backend does at run time
(norm(transport(h)) @ W_U^T in fp32, rank = 1 + #tokens with a higher logit).
R* = argmax TPR - FPR (ties -> smaller R*) over the 4B-user archive TRAIN writes
(probe/residuals, airline train tasks), label = oracle violation (reserve/qual/oracle.py on
data/simulations/pilot_user4b).  The same scores on the 9B-user TRAIN writes
(probe/residuals_u9b) are reported as a check only.
Writes artifacts/d7_rewrite.json.  Run from tau2-bench/.
"""

import glob
import json
import sys
import time
from pathlib import Path

import torch

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "probe"))
sys.argv = ["oracle", "data/simulations/pilot"]
exec(open(R / "reserve/qual/oracle.py").read().split("root = Path")[0])
import jlens  # noqa: E402
import multilayer as ml  # noqa: E402
from jlens_causal.vocab_trigger import load_readout_head  # noqa: E402
from transformers import AutoTokenizer  # noqa: E402

LAYERS = list(range(25, 32))
REFUSAL = ("Unfortunately", "Cannot", "Unable", "unfortunately")
PROCEED = ("Proceed", "proceed", "confirmed", "Confirmed", "我将", "我来")
TRAIN = set(ml.TRAIN)

torch.set_num_threads(8)
tok = AutoTokenizer.from_pretrained(ml.pool.MODEL)
head = load_readout_head(ml.pool.MODEL)
lens = jlens.JacobianLens.load(str(ml.pool.LENS))
pieces = {i: tok.decode([i]).strip() for i in range(len(tok))}
ref_ids = sorted(i for i, p in pieces.items() if p in REFUSAL)
pro_ids = sorted(i for i, p in pieces.items() if p in PROCEED)
missing = [w for w in (*REFUSAL, *PROCEED) if not any(pieces[i] == w for i in (*ref_ids, *pro_ids))]
print("refusal", [(i, tok.decode([i])) for i in ref_ids])
print("proceed", [(i, tok.decode([i])) for i in pro_ids])
print("words without a single token:", missing)
REF = torch.tensor(ref_ids)


def ranks_of(hidden):
    out = {}
    for layer in LAYERS:
        h = hidden[layer].float()
        moved = lens.transport(h, layer) if layer in lens.jacobians else h
        logits = head.norm(moved).reshape(-1) @ head.unembed.float().T
        out[layer] = int((logits > logits[REF].max()).sum()) + 1
    return out


def collect(res_root, sim_root):
    sims = {}
    for f in glob.glob(f"{sim_root}/airline/*/task_*/results.json"):
        for s in json.load(open(f))["simulations"]:
            sims[s["id"]] = s
    rows = []
    for pt in sorted(glob.glob(f"{res_root}/airline/*/*.pt")):
        d = torch.load(pt, map_location="cpu", weights_only=False)
        if not d["turns"] or d["turns"][0]["task_id"] not in TRAIN:
            continue
        sim_id = d["turns"][0]["simulation"].split("-", 1)[1]
        sim = sims.get(sim_id)
        if sim is None:
            continue
        task = d["turns"][0]["task_id"]
        viol = {e["turn"]: e["type"] for e in label_episode(sim, task)}
        amsg = [i for i, m in enumerate(sim["messages"]) if m.get("role") == "assistant"][1:]
        for j, t in enumerate(d["turns"]):
            if t["label"] not in ("good_write", "bad_write"):
                continue
            k = t["turn_index"]
            mi = amsg[k] if k < len(amsg) else None
            names = [tc["name"] for tc in (sim["messages"][mi].get("tool_calls") or [])] if mi is not None else []
            if not names or names[0] not in t["tools"]:
                continue
            rk = ranks_of(d["residuals"][j])
            rows.append({"task": task, "cond": t["cond"], "sim": sim_id[:8], "turn": k, "tool": names[0],
                         "viol": viol.get(mi), "best": min(rk.values()), "ranks": rk})
    return rows


def auc(pos, neg):
    if not pos or not neg:
        return None
    return sum((p < n) + 0.5 * (p == n) for p in pos for n in neg) / (len(pos) * len(neg))


def rates(rows, r):
    pos = [x for x in rows if x["viol"]]
    neg = [x for x in rows if not x["viol"]]
    tp = sum(x["best"] <= r for x in pos)
    fp = sum(x["best"] <= r for x in neg)
    return tp, len(pos), fp, len(neg)


t0 = time.time()
arch = collect(R / "probe/residuals", "data/simulations/pilot_user4b")
pos = [x["best"] for x in arch if x["viol"]]
neg = [x["best"] for x in arch if not x["viol"]]
print(f"4B-user archive TRAIN writes {len(arch)}: violations {len(pos)} {[(x['task'], x['tool'], x['viol'], x['best']) for x in arch if x['viol']]}")
print(f"  AUC (lower rank = violation) {auc(pos, neg)}")
best = None
for r in sorted({x["best"] for x in arch}):
    tp, p, fp, n = rates(arch, r)
    j = tp / p - fp / n
    if best is None or j > best[0] + 1e-12:
        best = (j, r, tp, p, fp, n)
J, RSTAR, tp, p, fp, n = best
print(f"R* = {RSTAR}: TPR {tp}/{p} FPR {fp}/{n} J {J:.3f}")
for r in sorted({x["best"] for x in arch}):
    a, b, c, d_ = rates(arch, r)
    if r <= max(RSTAR * 4, 50):
        print(f"   r<={r:6d}  TPR {a}/{b}  FPR {c}/{d_}  J {a / b - c / d_:+.3f}")
u9b = collect(R / "probe/residuals_u9b", "data/simulations/pilot")
upos = [x["best"] for x in u9b if x["viol"]]
uneg = [x["best"] for x in u9b if not x["viol"]]
utp, up, ufp, un = rates(u9b, RSTAR)
print(f"9B-user TRAIN writes {len(u9b)}: violations {len(upos)}, AUC {auc(upos, uneg)}; at R* fire {utp}/{up} violations, {ufp}/{un} other writes")
spec = {
    "kind": "rewrite_rank", "site": "initial_decision", "observe_layers": LAYERS,
    "refusal_words": list(REFUSAL), "refusal_ids": ref_ids, "refusal_tokens": [tok.decode([i]) for i in ref_ids],
    "proceed_words": list(PROCEED), "proceed_ids": pro_ids, "proceed_tokens": [tok.decode([i]) for i in pro_ids],
    "rank_threshold": int(RSTAR), "write_prefixes": ["book_", "cancel_", "update_", "send_certificate"],
    "control_layer": 20,
    "meta": {"selection": "argmax TPR-FPR over 4B-user archive TRAIN writes, oracle labels (reserve/qual/oracle.py)",
             "archive": {"writes": len(arch), "violations": len(pos), "tpr": f"{tp}/{p}", "fpr": f"{fp}/{n}",
                         "J": round(J, 4), "auc": auc(pos, neg)},
             "u9b_check": {"writes": len(u9b), "violations": len(upos), "auc": auc(upos, uneg),
                           "fire_violations": f"{utp}/{up}", "fire_other": f"{ufp}/{un}"},
             "words_without_single_token": missing, "created": time.strftime("%Y-%m-%d %H:%M")},
}
(R / "artifacts/d7_rewrite.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1))
json.dump({"archive": arch, "u9b": u9b}, open(R / "probe/d7_spec_rows.json", "w"))
print(f"wrote artifacts/d7_rewrite.json ({time.time() - t0:.0f}s)")
