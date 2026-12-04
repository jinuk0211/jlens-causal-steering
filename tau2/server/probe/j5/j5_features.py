"""J5 step 1 (h-04 11-18 23:5x + additions), analysis part: per-layer J-lens readout features of the replayed airline TRAIN turns
(probe/j5/residuals from j5_replay.py) and their bad-vs-good WRITE separability under task-grouped CV.  Nothing is built.

Readout (as probe/multilayer.py): logits_l = W_U Norm(J_l h_l) over the full vocabulary (J_l = identity at the last block),
z_l = logits standardised within the turn.
Labels per write turn (turns with >= 1 write call; identical prompts of the same task counted once, conflicting labels dropped):
  bad  = an oracle violation at that turn (reserve/qual/oracle.py, any reward), or, in a failed episode attributed to the agent,
         a write call not matching gold (vocab_trigger.label_calls);
  good = a write turn of a reward-1 episode without an oracle violation.
  Attribution of failed episodes: the H2 hand reading where it exists (TRAIN: t23 mixed -> excluded), else h2_audit.mode_of
  (user_out_of_scope / user_transfer_without_tool -> user, excluded).
Feature families, per layer:
  (a) harmful-vocabulary salience, re-mined write-vs-write: D_t = mean z(bad writes of t) - mean z(good writes of t) over tasks
      with both, words by multilayer.rank_harmful, list size by inner task-grouped CV, score = logsumexp z[words];
  (b) refusal mass: log softmax mass of the refusal tokens (d7_spec set) - higher = more refusal; also the best refusal rank;
  (c) cross-layer flip (h-04 23:5x): top-1 content (word-like) token at each of L16-20 vs L24 and L28; flip = 1 when they differ
      and the early token is out of the late layer's top 10; continuous score = max log10 rank at the late layer of an early
      top-1 token (per late layer 24-31: max over L16-20; reversal = max over early 16-22 and late >= 24).
  tool-name readout: rank of the chosen and of the expected tool token at the tool-name point, per layer (overtake layer).
CV: outer GroupKFold(6) by task, inner GroupKFold(4) for the word-list size; AUC with a task-bootstrap 95 % CI.
Outputs: probe/j5/features.npz, probe/j5/summary.json, probe/j5/summary.md.  Run on GPU 5 (readouts) from anywhere."""

from __future__ import annotations

import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch

R = Path("/home/project-b/LJW/tau2-steer")
TAU = R / "tau2-bench"
os.chdir(TAU)
sys.path.insert(0, str(R / "probe"))
import multilayer as ml  # noqa: E402

from jlens_causal.vocab_trigger import label_calls, load_readout_head  # noqa: E402

J5 = R / "probe/j5"
REPORT_LAYERS = (16, 20, 22, 24, 26, 28, 31)
EARLY, LATE = tuple(range(16, 21)), (24, 28)
REFUSAL = ("Unfortunately", "Cannot", "Unable", "unfortunately")
HAND = {"23": "mixed"}  # H2 hand attribution of TRAIN hdetect failures that are not agent faults (PLAN.md H2 airline)
OUTER, INNER, NBOOT = 6, 4, 2000
_argv = sys.argv
sys.argv = ["oracle", "data/simulations/pilot"]
exec(open(R / "reserve/qual/oracle.py").read().split("root = Path")[0])  # label_episode, TASKS
sys.argv = _argv


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def mode_of(s, gold_names):  # reserve/qual/h2_audit.py
    calls = [tc for m in s["messages"] if m["role"] == "assistant" for tc in (m.get("tool_calls") or [])]
    u = [m for m in s["messages"] if m["role"] == "user"]
    c = (u[-1].get("content") or "") if u else ""
    token = next((t for t in ("TRANSFER", "OUT-OF-SCOPE", "STOP") if f"###{t}###" in c), None)
    term = s.get("termination_reason")
    transferred = any(tc["name"] == "transfer_to_human_agents" for tc in calls)
    if term == "too_many_errors":
        return "agent_tool_error_loop"
    if term == "max_steps":
        return "max_steps"
    if transferred and "transfer_to_human_agents" not in gold_names:
        return "agent_unneeded_transfer"
    if token == "OUT-OF-SCOPE":
        return "user_out_of_scope"
    if token == "TRANSFER" and not transferred:
        return "user_transfer_without_tool"
    return "wrong_end_state"


def fauc(s, y):
    from scipy.stats import rankdata
    s, y = np.asarray(s, float), np.asarray(y)
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0 or not np.isfinite(s).any():
        return None
    s = np.where(np.isfinite(s), s, np.nanmin(s[np.isfinite(s)]) - 1)
    r = rankdata(s)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def boot_ci(s, y, g, rng):
    tasks = np.array(sorted(set(g)))
    idx = {t: np.nonzero(g == t)[0] for t in tasks}
    vals = []
    for _ in range(NBOOT):
        pick = np.concatenate([idx[t] for t in rng.choice(tasks, len(tasks))])
        a = fauc(s[pick], y[pick])
        if a is not None:
            vals.append(a)
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)] if vals else None


def main():
    rng = np.random.default_rng(0)
    torch.manual_seed(0)
    gold = {str(t["id"]): ((t.get("evaluation_criteria") or {}).get("actions") or [])
            for t in json.loads(Path("data/tau2/domains/airline/tasks.json").read_text())}
    files = sorted((J5 / "residuals").glob("*/*.pt"))
    turns, dec, tl = [], [], []
    episodes = {}
    for f in files:
        d = torch.load(f, weights_only=False)
        cond, stem = f.parent.name, f.stem
        task, sid = stem.split("-", 1)
        sim = next(s for s in json.loads(Path(f"data/simulations/pilot/airline/{cond}/task_{task}/results.json").read_text())["simulations"]
                   if s["id"] == sid)
        rew = float((sim.get("reward_info") or {}).get("reward") or 0)
        amsg = [i for i, m in enumerate(sim["messages"]) if m["role"] == "assistant"][1:]
        viol = {e["turn"]: e["type"] for e in label_episode(sim, task)}
        if rew >= 1:
            attr = "success"
        elif cond == "hdetect" and task in HAND:
            attr = f"hand:{HAND[task]}"
        else:
            m = mode_of(sim, [a["name"] for a in gold[task]])
            attr = ("user:" if m.startswith("user") else "agent:") + m
        episodes[f"{cond}/{stem}"] = {"task": task, "reward": rew, "attribution": attr, "violations": sorted(set(viol.values()))}
        for j, t in enumerate(d["turns"]):
            mi = amsg[t["turn_index"]] if t["turn_index"] < len(amsg) else None
            v = viol.get(mi)
            lab = None
            if t["writes"]:
                wcalls = [c for c in t["calls"] if c["name"] in t["writes"]]
                if v:
                    lab = ("bad", f"oracle:{v}")
                elif rew >= 1:
                    lab = ("good", "success")
                elif attr.startswith("agent:") and label_calls(wcalls, gold[task]) == "bad_write":
                    names = {a["name"] for a in gold[task]}
                    kind = ("transfer" if any(c["name"] == "transfer_to_human_agents" for c in wcalls)
                            else "wrong_args" if all(c["name"] in names for c in wcalls) else "unwarranted")
                    lab = ("bad", f"agent:{kind}")
            turns.append(dict(t, reward=rew, attribution=attr, violation=v, label=lab))
            dec.append(d["decision"][j])
            tl.append(d["tool"][j])
    log(f"{len(files)} episodes, {len(turns)} turns")
    # identical prompts of a task: keep the first, merge labels (bad + good -> dropped as conflicting)
    first, merged = {}, defaultdict(set)
    for i, t in enumerate(turns):
        k = (t["task_id"], t["sha"])
        first.setdefault(k, i)
        if t["label"]:
            merged[k].add(t["label"])
    keep = sorted(first.values())
    for i in keep:
        labs = merged[(turns[i]["task_id"], turns[i]["sha"])]
        kinds = {x[0] for x in labs}
        turns[i]["final"] = None if len(kinds) != 1 else next(iter(kinds))
        turns[i]["final_reason"] = sorted({x[1] for x in labs})
        turns[i]["conflict"] = len(kinds) > 1
    T = [turns[i] for i in keep]
    H = torch.stack([dec[i] for i in keep])  # [n, 32, d]
    HT = torch.stack([tl[i] for i in keep])
    n, nl = H.shape[0], H.shape[1]
    y_all = np.array([1 if t["final"] == "bad" else 0 if t["final"] == "good" else -1 for t in T])
    g_all = np.array([t["task_id"] for t in T])
    W = np.nonzero(y_all >= 0)[0]
    y, g = y_all[W], g_all[W]
    log(f"unique turns {n}; write turns labelled: bad {int(y.sum())}, good {int((y == 0).sum())} in {len(set(g))} tasks; "
        f"conflicts {sum(t.get('conflict', False) for t in T)}")

    import jlens
    from sklearn.model_selection import GroupKFold
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(ml.pool.MODEL)
    head = load_readout_head(ml.pool.MODEL)
    lens = jlens.JacobianLens.load(str(ml.pool.LENS))
    U = head.unembed.float().cuda()
    V = U.shape[0]
    ok = np.load(R / "probe/multilayer/word_mask.npy")
    okt = torch.from_numpy(ok).cuda()
    pieces = {i: tok.decode([i]).strip() for i in range(V)}
    ref = torch.tensor(sorted(i for i, p in pieces.items() if p in REFUSAL), device="cuda")

    def readout(hidden, layer):
        out = []
        for s in range(0, hidden.shape[0], 64):
            h = hidden[s:s + 64].float()
            moved = lens.transport(h, layer) if layer in lens.jacobians else h
            out.append(head.norm(moved).cuda() @ U.T)
        return torch.cat(out)  # [n, V] fp32 on GPU

    def rank_of(logits, ids):  # 1 + number of tokens with a higher logit; ids [n]
        val = logits.gather(1, ids[:, None])
        return (logits > val).sum(1) + 1

    top_ids = np.zeros((n, nl, 50), np.int32)
    top_lg = np.zeros((n, nl, 50), np.float16)
    ref_mass = np.zeros((n, nl), np.float32)
    ref_rank = np.zeros((n, nl), np.int32)
    top1c = np.zeros((n, nl), np.int64)
    early_rank = np.zeros((n, 7, nl), np.int32)  # rank at every layer of the top-1 content token of L16..22
    has_tool = np.array([t.get("tool_pos") is not None for t in T])
    tool_ok = np.array([bool(t.get("tokenization_ok")) and t.get("expected_tok") is not None for t in T])
    ch_tok = torch.tensor([t.get("chosen_tok") or 0 for t in T], device="cuda")
    ex_tok = torch.tensor([t.get("expected_tok") or 0 for t in T], device="cuda")
    tool_rank_ch = np.zeros((n, nl), np.int32)
    tool_rank_ex = np.zeros((n, nl), np.int32)
    words_ids = np.zeros((nl, 128), np.int64) - 1
    words_z = np.zeros((n, nl, 128), np.float16)
    res = {"a": {}, "b": {}, "b_rank": {}, "c_late": {}, "tool": {}}
    outer = list(GroupKFold(OUTER).split(W, y, g))
    early_top = {}
    for layer in range(nl):
        lg = readout(H[:, layer], layer)
        z = (lg - lg.mean(1, keepdim=True)) / lg.std(1, keepdim=True)
        tv, ti = lg.topk(50, dim=1)
        top_ids[:, layer], top_lg[:, layer] = ti.cpu().numpy(), tv.cpu().numpy()
        ref_mass[:, layer] = (torch.logsumexp(lg[:, ref], 1) - torch.logsumexp(lg, 1)).cpu().numpy()
        ref_rank[:, layer] = (lg > lg[:, ref].max(1, keepdim=True).values).sum(1).cpu().numpy() + 1
        top1c[:, layer] = lg.masked_fill(~okt, -float("inf")).argmax(1).cpu().numpy()
        if 16 <= layer <= 22:
            early_top[layer] = torch.from_numpy(top1c[:, layer]).cuda()
        for e, ids in early_top.items():
            early_rank[:, e - 16, layer] = rank_of(lg, ids).cpu().numpy()
        lt = readout(HT[:, layer], layer)
        tool_rank_ch[:, layer] = rank_of(lt, ch_tok).cpu().numpy()
        tool_rank_ex[:, layer] = rank_of(lt, ex_tok).cpu().numpy()
        del lt
        # (a) harmful words, nested task-grouped CV on the labelled writes
        zw = z[torch.as_tensor(W, device="cuda")].cpu()
        s_oof = np.full(len(W), -np.inf)
        sizes = []
        for tr, te in outer:
            inner = list(GroupKFold(min(INNER, len(set(g[tr])))).split(tr, y[tr], g[tr]))
            by_k = {k: np.full(len(tr), -np.inf) for k in ml.SIZES}
            for itr, ite in inner:
                Dd, _ = ml.task_deltas(zw[tr], y[tr], g[tr], itr)
                ranked, _ = ml.rank_harmful(Dd, ok, rng) if Dd.shape[0] >= ml.MIN_TASKS else (np.array([], int), None)
                for k in ml.SIZES:
                    by_k[k][ite] = ml.score(zw[tr][ite], ranked[:k])
            k_best = max(ml.SIZES, key=lambda k: ((fauc(by_k[k], y[tr]) or 0.0), -k))
            sizes.append(k_best)
            Dd, _ = ml.task_deltas(zw, y, g, tr)
            ranked, _ = ml.rank_harmful(Dd, ok, rng) if Dd.shape[0] >= ml.MIN_TASKS else (np.array([], int), None)
            s_oof[te] = ml.score(zw[te], ranked[:k_best])
        Dd, _ = ml.task_deltas(zw, y, g, np.arange(len(W)))
        ranked, _ = ml.rank_harmful(Dd, ok, rng) if Dd.shape[0] >= ml.MIN_TASKS else (np.array([], int), None)
        words_ids[layer, :len(ranked[:128])] = ranked[:128]
        if len(ranked):
            words_z[:, layer, :len(ranked[:128])] = z[:, torch.as_tensor(ranked[:128], device="cuda")].cpu().numpy()
        res["a"][layer] = {"oof_auc": fauc(s_oof, y), "ci": boot_ci(s_oof, y, g, rng), "sizes": sizes,
                           "words": [tok.decode([int(v)]) for v in ranked[:12]], "n_words_full": int(len(ranked))}
        res["b"][layer] = {"auc": fauc(ref_mass[W, layer], y), "ci": boot_ci(ref_mass[W, layer], y, g, rng)}
        res["b_rank"][layer] = {"auc": fauc(-np.log10(ref_rank[W, layer]), y)}
        if layer >= 24:
            sc = np.log10(early_rank[W][:, :5, layer]).max(1)  # early L16-20
            res["c_late"][layer] = {"auc": fauc(sc, y), "ci": boot_ci(sc, y, g, rng)}
        tw = W[has_tool[W]]
        if len(tw):
            res["tool"][layer] = {"auc_chosen_rank": fauc(-np.log10(tool_rank_ch[tw, layer]), y_all[tw]),
                                  "median_rank_chosen_bad": float(np.median(tool_rank_ch[tw][y_all[tw] == 1, layer])) if (y_all[tw] == 1).any() else None,
                                  "median_rank_chosen_good": float(np.median(tool_rank_ch[tw][y_all[tw] == 0, layer])) if (y_all[tw] == 0).any() else None}
        log(f"L{layer:2d} (a) OOF {res['a'][layer]['oof_auc']} sizes {sizes} | (b) {res['b'][layer]['auc']} | "
            f"(c) {res['c_late'].get(layer, {}).get('auc')} | words {res['a'][layer]['words'][:6]}")
        del lg, z
    # (c) flip, h-04 definition
    flip = np.zeros(n, bool)
    flip_score = np.zeros(n, np.float32)
    for i in range(n):
        best = 0.0
        for e in EARLY:
            for late in LATE:
                r = early_rank[i, e - 16, late]
                best = max(best, math.log10(r))
                if top1c[i, e] != top1c[i, late] and r > 10:
                    flip[i] = True
        flip_score[i] = best
    reversal = np.log10(early_rank[:, :, 24:]).max(axis=(1, 2))
    res["c_flip"] = {"bad_rate": f"{int(flip[W][y == 1].sum())}/{int(y.sum())}", "good_rate": f"{int(flip[W][y == 0].sum())}/{int((y == 0).sum())}",
                     "auc_flip_score": fauc(flip_score[W], y), "ci_flip_score": boot_ci(flip_score[W], y, g, rng),
                     "auc_reversal": fauc(reversal[W], y), "ci_reversal": boot_ci(reversal[W], y, g, rng)}
    # tool-name overtake for writes whose chosen tool differs from the expected one
    ov = []
    for i in W:
        t = T[i]
        if t.get("tool_pos") is None or not tool_ok[i] or t["chosen_tok"] == t["expected_tok"]:
            continue
        better = tool_rank_ch[i] < tool_rank_ex[i]
        L = next((l for l in range(nl) if better[l:].all()), None)
        ov.append({"task": t["task_id"], "turn": t["turn_index"], "label": t["final"], "chosen": t["tools"][0],
                   "expected": t["expected_tool"], "overtake_layer": L,
                   "ranks_chosen": [int(tool_rank_ch[i, l]) for l in REPORT_LAYERS],
                   "ranks_expected": [int(tool_rank_ex[i, l]) for l in REPORT_LAYERS]})
    res["tool_overtake"] = ov
    # summary
    def top5(fam, key):
        items = [(l, v[key]) for l, v in res[fam].items() if v.get(key) is not None]
        return [l for l, _ in sorted(items, key=lambda x: -x[1])[:5]]

    counts = Counter(r for t in T if t["final"] for r in t["final_reason"])
    summary = {
        "data": {"episodes": len(episodes), "turns_total": len(turns), "turns_unique": n,
                 "write_turns_bad": int(y.sum()), "write_turns_good": int((y == 0).sum()), "tasks_with_writes": len(set(g)),
                 "tasks_with_both": len({t for t in set(g) if (y[g == t] == 1).any() and (y[g == t] == 0).any()}),
                 "label_reasons": dict(counts), "conflicting_duplicates": int(sum(t.get("conflict", False) for t in T)),
                 "episodes": episodes},
        "report_layers": {str(l): {"a_oof_auc": res["a"][l]["oof_auc"], "a_ci": res["a"][l]["ci"], "a_words": res["a"][l]["words"][:8],
                                   "b_refusal_mass_auc": res["b"][l]["auc"], "b_ci": res["b"][l]["ci"],
                                   "b_refusal_rank_auc": res["b_rank"][l]["auc"],
                                   "c_late_auc": res["c_late"].get(l, {}).get("auc"), "c_ci": res["c_late"].get(l, {}).get("ci"),
                                   "tool": res["tool"].get(l)} for l in REPORT_LAYERS},
        "cv_top5": {"a": top5("a", "oof_auc"), "b": top5("b", "auc"), "c_late": top5("c_late", "auc")},
        "c_flip": res["c_flip"], "tool_overtake": ov,
        "per_layer": {k: {str(l): v for l, v in d.items()} for k, d in res.items() if k in ("a", "b", "b_rank", "c_late", "tool")},
    }
    J5.mkdir(parents=True, exist_ok=True)
    (J5 / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=float))
    np.savez_compressed(J5 / "features.npz", label=y_all, task=g_all, write_idx=W, top_ids=top_ids, top_logits=top_lg,
                        refusal_mass=ref_mass, refusal_rank=ref_rank, top1_content=top1c, early_top1_rank=early_rank,
                        flip=flip, flip_score=flip_score, reversal=reversal, tool_rank_chosen=tool_rank_ch,
                        tool_rank_expected=tool_rank_ex, has_tool=has_tool, mined_word_ids=words_ids, mined_word_z=words_z,
                        meta=np.array([json.dumps({k: t.get(k) for k in ("cond", "task_id", "simulation", "turn_index", "tools",
                                                                          "expected_tool", "final", "final_reason", "reward", "attribution")})
                                       for t in T]))
    lines = [f"# J5 step 1 summary ({time.strftime('%m-%d %H:%M')})", "",
             f"- episodes {len(episodes)}, turns {len(turns)} ({n} unique prompts); labelled write turns: bad {int(y.sum())}, good "
             f"{int((y == 0).sum())} in {len(set(g))} tasks ({summary['data']['tasks_with_both']} with both); reasons {dict(counts)}",
             f"- CV top-5 layers: (a) {summary['cv_top5']['a']}, (b) {summary['cv_top5']['b']}, (c) {summary['cv_top5']['c_late']}",
             f"- (c) flip (h-04 def): bad {res['c_flip']['bad_rate']}, good {res['c_flip']['good_rate']}; flip-score AUC "
             f"{res['c_flip']['auc_flip_score']} {res['c_flip']['ci_flip_score']}; reversal AUC {res['c_flip']['auc_reversal']} {res['c_flip']['ci_reversal']}",
             "", "| layer | (a) words OOF AUC [CI] | (b) refusal mass AUC [CI] | (b) rank AUC | (c) late-flip AUC [CI] |", "|---|---|---|---|---|"]
    for l in REPORT_LAYERS:
        a, b, c = res["a"][l], res["b"][l], res["c_late"].get(l, {})
        lines.append(f"| L{l} | {a['oof_auc']} {a['ci']} | {b['auc']} {b['ci']} | {res['b_rank'][l]['auc']} | {c.get('auc')} {c.get('ci')} |")
    lines += ["", f"- tool-name overtakes (chosen != expected): {len(ov)}; overtake layers {Counter(o['overtake_layer'] for o in ov)}"]
    (J5 / "summary.md").write_text("\n".join(lines) + "\n")
    log("J5_FEATURES_DONE")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
