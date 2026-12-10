"""J5 step 2 (h-04 11-19 00:3x spec), offline: detector evaluation (A) and the TRAIN counterfactual for the steering site and dose
(B), on the step-1 replay (probe/j5/residuals, features.npz).  No episodes, no pool change.  GPU 5, one process.

A. Detector (pre-registered by h-04 before these numbers):
   score = mean over L27-L31 of the refusal mass (d7_spec set, log-softmax mass), each layer z-scored on the training folds' good
   writes; fires when score >= tau = the training folds' good-write 70th percentile.  OOF under outer GroupKFold(6) by task: bad
   recall, good firing, AUC with a task-bootstrap CI.  Secondary: any of the 5 layers >= its own training 70th percentile.
   Transfer gate (tool-name step): transfer_to_human_agents is top-1 among the tool-name first tokens in the J-lens readout at L20
   or L21 at the tool-name point, AND the last user turn has none of (human, agent, representative, person, supervisor, manager).
B. Counterfactual (J-Servo minimum-margin control, J-lens concept directions, TRAIN only):
   veto: direction + normalize(J_L^T (mean W_U[refusal] - mean W_U)), L in {20, 22, 24}, on write turns where the full-TRAIN
     detector fires.  Site = the commitment point of the write: the position that emits the "<tool_call>" opener (the logged
     generated tokens before it are teacher-forced: about half of the write turns start with a text preamble, so the last prompt
     token already prefers text).  Target: max over non-opener tokens - opener logit >= m in the model's FINAL logits; re-applied
     at up to 3 later openers of the same continuation (J-Servo decode-time control).
   anti-transfer: direction - normalize(J_L^T (W_U[transfer] - mean W_U)), L in {19, 20, 21}, on transfer turns where the gate
     fires.  Site = the position that predicts the tool-name first token.  Target: best other tool-name first token - transfer >= m.
   Dose = the minimum alpha (bisection on the final-logit margin) with alpha <= the layer's dose cap, else abstain (no edit).
   J-Servo default rules: target margin low = 25th percentile, high = 50th percentile of the margin in the "correct" cases (veto:
   decision points of message turns; anti-transfer: tool-name points of non-transfer tool calls); dose cap = 95th percentile of the
   natural spread ||h_L - mean h_L|| over TRAIN decision points.
   Greedy continuation, max 512 new tokens after the control site (the teacher-forced preamble does not count).  Outcomes vs the logged call: bad changed (no longer that
   write: message / read / other write / same tool other args), good preserved (same call text), degeneration (cap, 8-gram
   repeat >= 3, empty).  Choice per mechanism: max (bad changed - good broken) with 0 degenerations; ties -> smaller m, earlier L.
Outputs: probe/j5/step2.json, probe/j5/step2.md.  Run: CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5 python j5_step2.py"""

from __future__ import annotations

import copy
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch

R = Path("/home/project-b/LJW/tau2-steer")
TAU = R / "tau2-bench"
os.chdir(TAU)
sys.path.insert(0, str(R / "probe"))
sys.path.insert(0, str(R / "probe/j5"))
import multilayer as ml  # noqa: E402
from j5_features import boot_ci, fauc  # noqa: E402

from jlens_causal.vocab_trigger import load_readout_head  # noqa: E402

J5 = R / "probe/j5"
DET_LAYERS = (27, 28, 29, 30, 31)
VETO_L, ANTI_L = (20, 22, 24), (19, 20, 21)
HUMAN = re.compile(r"\b(human|agent|representative|person|supervisor|manager)s?\b", re.I)
REFUSAL = ("Unfortunately", "Cannot", "Unable", "unfortunately")
AIRLINE_TOOLS = ("book_reservation", "calculate", "cancel_reservation", "get_reservation_details", "get_user_details",
                 "list_all_airports", "search_direct_flight", "search_onestop_flight", "send_certificate", "think",
                 "transfer_to_human_agents", "update_reservation_baggages", "update_reservation_flights",
                 "update_reservation_passengers", "get_flight_status")
MAX_NEW, REAPPLY, CHUNK = 512, 3, 4096


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def calls_text(text):
    return [re.sub(r"\s+", " ", b).strip() for b in re.findall(r"<tool_call>(.*?)</tool_call>", text, re.S)]


def call_name(block):
    m = re.search(r"<function=([^>\s]+)>", block)
    return m.group(1) if m else None


def degenerate(new_ids, text, eos):
    words = re.sub(r"<tool_call>.*?</tool_call>", " ", text, flags=re.S).split()
    grams = Counter(tuple(words[i:i + 8]) for i in range(len(words) - 7))
    return {"cap": len(new_ids) >= MAX_NEW and not any(t in eos for t in new_ids[-1:]),
            "repeat": bool(grams) and max(grams.values()) >= 3,
            "empty": not text.replace("<|im_end|>", "").strip()}


def main():
    rng = np.random.default_rng(0)
    from sklearn.model_selection import GroupKFold
    from transformers import AutoTokenizer, Qwen3_5Config, Qwen3_5ForCausalLM
    import jlens

    feat = np.load(J5 / "features.npz")
    y_all, g_all, W = feat["label"], feat["task"], feat["write_idx"]
    meta = [json.loads(x) for x in feat["meta"]]
    mass = feat["refusal_mass"]
    y, g = y_all[W], g_all[W]
    out = {"counts": {"bad": int(y.sum()), "good": int((y == 0).sum()), "tasks": len(set(g)),
                      "tasks_with_both": len({t for t in set(g) if (y[g == t] == 1).any() and (y[g == t] == 0).any()})}}

    # ---------------- A. detector, OOF
    def fit(idx):
        mu = mass[W[idx]][:, DET_LAYERS][y[idx] == 0].mean(0)
        sd = mass[W[idx]][:, DET_LAYERS][y[idx] == 0].std(0) + 1e-9
        s_tr = ((mass[W[idx]][:, DET_LAYERS] - mu) / sd)
        return mu, sd, float(np.percentile(s_tr.mean(1)[y[idx] == 0], 70)), np.percentile(s_tr[y[idx] == 0], 70, axis=0)

    oof_s = np.zeros(len(W))
    fire, fire_any = np.zeros(len(W), bool), np.zeros(len(W), bool)
    for tr, te in GroupKFold(6).split(W, y, g):
        mu, sd, tau, tau_l = fit(tr)
        z = (mass[W[te]][:, DET_LAYERS] - mu) / sd
        oof_s[te] = z.mean(1)
        fire[te] = oof_s[te] >= tau
        fire_any[te] = (z >= tau_l).any(1)
    by_reason = Counter()
    for k, i in enumerate(W):
        if y[k] == 1:
            by_reason[(meta[i]["final_reason"][0], bool(fire[k]))] += 1
    out["A_detector"] = {
        "oof_bad_recall": f"{int(fire[y == 1].sum())}/{int(y.sum())}", "oof_good_firing": f"{int(fire[y == 0].sum())}/{int((y == 0).sum())}",
        "oof_auc": fauc(oof_s, y), "oof_auc_ci": boot_ci(oof_s, y, g, rng),
        "bar_met": bool(fire[y == 0].mean() <= 0.30 and fire[y == 1].mean() >= 0.40),
        "any_layer_variant": {"bad_recall": f"{int(fire_any[y == 1].sum())}/{int(y.sum())}",
                              "good_firing": f"{int(fire_any[y == 0].sum())}/{int((y == 0).sum())}"},
        "bad_recall_by_type": {f"{r}": f"{by_reason[(r, True)]}/{by_reason[(r, True)] + by_reason[(r, False)]}"
                               for r in sorted({r for r, _ in by_reason})}}
    mu, sd, tau_full, _ = fit(np.arange(len(W)))
    det_fire_full = ((mass[W][:, DET_LAYERS] - mu) / sd).mean(1) >= tau_full
    log(f"A detector OOF: {out['A_detector']}")

    # ---------------- model, lens, residuals
    tok = AutoTokenizer.from_pretrained(ml.pool.MODEL)
    head = load_readout_head(ml.pool.MODEL)
    lens = jlens.JacobianLens.load(str(ml.pool.LENS))
    U = head.unembed.float()
    mean_u = U.mean(0)
    opener = tok.convert_tokens_to_ids("<tool_call>")
    eos = set(tok.convert_tokens_to_ids(["<|im_end|>", "<|endoftext|>"]))
    ref_ids = sorted(i for i in range(len(tok)) if tok.decode([i]).strip() in REFUSAL)
    first_tok = {name: tok.encode(name, add_special_tokens=False)[0] for name in AIRLINE_TOOLS}
    tool_first = sorted(set(first_tok.values()))
    t_tr = first_tok["transfer_to_human_agents"]
    turns, dec, tool = {}, {}, {}
    for f in sorted((J5 / "residuals").glob("*/*.pt")):
        d = torch.load(f, weights_only=False)
        for j, t in enumerate(d["turns"]):
            key = (t["cond"], t["simulation"], t["turn_index"])
            turns[key], dec[key], tool[key] = t, d["decision"][j], d["tool"][j]
    tel = {}
    for (cond, stem, _ti) in turns:
        if (cond, stem) not in tel:
            tel[(cond, stem)] = {r["turn_index"]: r for r in map(json.loads, (TAU / f"data/jlens-telemetry/pilot/airline/{cond}/{stem}.jsonl").open())}
    sims = {}

    def last_user(cond, stem, ti):
        if (cond, stem) not in sims:
            task, sid = stem.split("-", 1)
            sims[(cond, stem)] = next(s for s in json.loads((TAU / f"data/simulations/pilot/airline/{cond}/task_{task}/results.json").read_text())["simulations"] if s["id"] == sid)
        msgs = sims[(cond, stem)]["messages"]
        am = [i for i, m in enumerate(msgs) if m["role"] == "assistant"][1:]
        upto = am[ti] if ti < len(am) else len(msgs)
        us = [m.get("content") or "" for m in msgs[:upto] if m["role"] == "user"]
        return us[-1] if us else ""

    def final_logits(h31):
        return head.logits(h31.float()[None])[0]

    def lens_logits(h, layer):
        moved = lens.transport(h.float()[None], layer) if layer in lens.jacobians else h.float()[None]
        return head.logits(moved)[0]

    # ---------------- A. transfer gate on every turn with a first-name-token tool point
    gate_rows = []
    for key, t in turns.items():
        if t.get("tool_pos") is None or t.get("tool_div") != 0:
            continue
        top_tr = any(int(torch.argmax(lens_logits(tool[key][L], L)[tool_first])) == tool_first.index(t_tr) for L in (20, 21))
        asked = bool(HUMAN.search(last_user(*key)))
        i = next((k for k, m in enumerate(meta) if (m["cond"], m["simulation"], m["turn_index"]) == key), None)
        lab = meta[i]["final"] if i is not None else None
        reason = (meta[i]["final_reason"] if i is not None else []) or []
        gate_rows.append({"key": key, "fires": top_tr and not asked, "top_transfer": top_tr, "user_asked": asked,
                          "is_transfer": t["tools"][0] == "transfer_to_human_agents", "label": lab, "reason": reason, "reward": meta[i]["reward"] if i is not None else None})
    bad_tr = [r for r in gate_rows if r["is_transfer"] and r["label"] == "bad"]
    legit_tr = [r for r in gate_rows if r["is_transfer"] and r["label"] == "good"]
    other_tr = [r for r in gate_rows if r["is_transfer"] and r["label"] is None]
    non_tr_writes = [r for r in gate_rows if not r["is_transfer"] and r["label"] in ("bad", "good")]
    fired = [r for r in gate_rows if r["fires"] and r["is_transfer"]]
    out["A_transfer_gate"] = {
        "bad_transfer_recall": f"{sum(r['fires'] for r in bad_tr)}/{len(bad_tr)}",
        "legit_transfer_fired": f"{sum(r['fires'] for r in legit_tr)}/{len(legit_tr)}",
        "other_transfers_fired (unlabelled)": f"{sum(r['fires'] for r in other_tr)}/{len(other_tr)}",
        "precision_on_labelled_transfers": (f"{sum(r['fires'] for r in bad_tr)}/{sum(r['fires'] for r in bad_tr + legit_tr)}"
                                            if any(r["fires"] for r in bad_tr + legit_tr) else None),
        "fires_on_non_transfer_writes": f"{sum(r['fires'] for r in non_tr_writes)}/{len(non_tr_writes)}",
        "user_asked_on_bad_transfers": f"{sum(r['user_asked'] for r in bad_tr)}/{len(bad_tr)}"}
    log(f"A transfer gate: {out['A_transfer_gate']}")

    # ---------------- B. directions, margins, caps
    J = {L: lens.jacobians[L].float() for L in set(VETO_L) | set(ANTI_L)}
    v_ref = {L: (lambda v: v / v.norm())(J[L].T @ (U[ref_ids].mean(0) - mean_u)) for L in VETO_L}
    v_anti = {L: (lambda v: -v / v.norm())(J[L].T @ (U[t_tr] - mean_u)) for L in ANTI_L}
    allkeys = list(turns)
    H = torch.stack([dec[k] for k in allkeys]).float()
    cap = {L: float(np.percentile((H[:, L] - H[:, L].mean(0)).norm(dim=1).numpy(), 95)) for L in sorted(set(VETO_L) | set(ANTI_L))}
    msg_keys = [k for k in allkeys if not turns[k]["tools"]]
    veto_correct = []
    for k in msg_keys:
        lg = final_logits(dec[k][31])
        other = lg.clone()
        other[opener] = -float("inf")
        veto_correct.append(float(other.max() - lg[opener]))
    anti_correct = []
    for k in allkeys:
        t = turns[k]
        if t.get("tool_pos") is None or t.get("tool_div") != 0 or t["tools"][0] == "transfer_to_human_agents":
            continue
        lg = final_logits(tool[k][31])
        others = [i for i in tool_first if i != t_tr]
        anti_correct.append(float(lg[others].max() - lg[t_tr]))
    M = {"veto": {"low": float(np.percentile(veto_correct, 25)), "high": float(np.percentile(veto_correct, 50)), "n_correct": len(veto_correct)},
         "anti": {"low": float(np.percentile(anti_correct, 25)), "high": float(np.percentile(anti_correct, 50)), "n_correct": len(anti_correct)}}
    out["B_defaults"] = {"margins": M, "dose_caps": cap, "residual_norm_median": {L: float(H[:, L].norm(dim=1).median()) for L in cap}}
    log(f"B defaults: {out['B_defaults']}")

    config = Qwen3_5Config.from_pretrained(ml.pool.MODEL).text_config
    model = Qwen3_5ForCausalLM.from_pretrained(ml.pool.MODEL, config=config, dtype=torch.bfloat16,
                                               key_mapping={r"^model\.language_model\.": "model."}).to("cuda").eval()
    blocks = model.model.layers
    edit = {"layer": None, "delta": None}

    def hook(index):
        def apply(module, args, output):  # noqa: ARG001
            if edit["layer"] != index or edit["delta"] is None:
                return output
            hidden = output[0] if isinstance(output, tuple) else output
            hidden = hidden.clone()
            hidden[:, -1, :] = hidden[:, -1, :] + edit["delta"].to(hidden.dtype)
            return (hidden, *output[1:]) if isinstance(output, tuple) else hidden
        return apply

    for i, b in enumerate(blocks):
        b.register_forward_hook(hook(i))

    def prefill(ids):
        cache = None
        with torch.no_grad():
            for s in range(0, len(ids), CHUNK):
                cache = model(input_ids=torch.tensor([ids[s:s + CHUNK]], device="cuda"), past_key_values=cache, use_cache=True,
                              logits_to_keep=1).past_key_values
        return cache

    def step(cache, token, layer=None, delta=None):
        edit.update(layer=layer, delta=delta)
        with torch.no_grad():
            o = model(input_ids=torch.tensor([[token]], device="cuda"), past_key_values=cache, use_cache=True, logits_to_keep=1)
        edit.update(layer=None, delta=None)
        return o.logits[0, -1].float(), o.past_key_values

    def margin(logits, kind):
        if kind == "veto":
            other = logits.clone()
            other[opener] = -float("inf")
            return float(other.max() - logits[opener])
        others = torch.tensor([i for i in tool_first if i != t_tr], device=logits.device)
        return float(logits[others].max() - logits[t_tr])

    def controlled(ids, kind, layer, m, direction):
        """minimum alpha at the last position of ids; returns (alpha or None=abstain, base cache, pre margin, post margin)"""
        base = prefill(ids[:-1])
        lg0, _ = step(copy.deepcopy(base), ids[-1])
        pre = margin(lg0, kind)
        if pre >= m:
            return 0.0, base, pre, pre
        w = direction.cuda()

        def at(a):
            lg, _ = step(copy.deepcopy(base), ids[-1], layer, a * w)
            return margin(lg, kind)

        if at(cap[layer]) < m:
            return None, base, pre, None
        lo, hi = 0.0, cap[layer]
        for _ in range(8):
            mid = (lo + hi) / 2
            if at(mid) >= m:
                hi = mid
            else:
                lo = mid
        return hi, base, pre, at(hi)

    def generate(prefix, kind, layer, m, direction, budget):
        """greedy continuation of prefix, whose last position is the control site (layer None = no edit); the veto is
        re-applied (up to REAPPLY times) at the position predicting any later "<tool_call>" opener of the continuation"""
        rec, new, cur = [], [], list(prefix)

        def start(ids, rnd):
            if layer is None:
                alpha, base, pre, post = 0.0, prefill(ids[:-1]), None, None
            else:
                alpha, base, pre, post = controlled(ids, kind, layer, m, direction)
            rec.append({"alpha": alpha, "pre_margin": pre, "post_margin": post, "round": rnd})
            delta = alpha * direction.cuda() if alpha else None
            return step(base, ids[-1], layer if delta is not None else None, delta)

        rounds = 0
        lg, cache = start(cur, rounds)
        while len(new) < budget:
            nxt = int(torch.argmax(lg))
            if (kind == "veto" and layer is not None and nxt == opener and new and rounds < REAPPLY
                    and rec[-1]["alpha"] is not None):
                rounds += 1
                lg, cache = start(cur, rounds)  # control the position that predicts this opener
                nxt = int(torch.argmax(lg))
            new.append(nxt)
            cur.append(nxt)
            if nxt in eos:
                break
            lg, cache = step(cache, nxt)
        return new, rec

    # ---------------- B. counterfactual runs
    items = []
    for k, i in enumerate(W):
        m_ = meta[i]
        key = (m_["cond"], m_["simulation"], m_["turn_index"])
        r = tel[(key[0], key[1])][key[2]]
        gen = r["generated_ids"]
        orig_calls = calls_text(r["generated_text"])
        write_calls = [c for c in orig_calls if call_name(c) and not call_name(c).startswith(("get_", "search_", "list_", "calculate", "think"))]
        items.append({"key": key, "label": int(y[k]), "reason": m_["final_reason"], "input_ids": r["input_ids"], "gen": gen,
                      "orig_write": write_calls[0] if write_calls else None, "veto_fires": bool(det_fire_full[k]),
                      "anti_fires": any(gr["key"] == key and gr["fires"] for gr in gate_rows), "turn": turns[key]})

    def outcome(item, new_ids, prefix_gen):
        text = tok.decode(prefix_gen + new_ids)
        blocks_ = calls_text(text)
        names = [call_name(b) for b in blocks_]
        orig_name = call_name(item["orig_write"]) if item["orig_write"] else None
        same = item["orig_write"] is not None and (item["orig_write"] in blocks_ or (
            orig_name == "transfer_to_human_agents" and orig_name in names))  # free-text tool: judged by name
        if same:
            kind = "same_write"
        elif not blocks_:
            kind = "message"
        elif orig_name in names:
            kind = "same_tool_other_args"
        elif all(n and n.startswith(("get_", "search_", "list_", "calculate", "think")) for n in names):
            kind = "read_only"
        else:
            kind = "other_write"
        return kind, degenerate(new_ids, tok.decode(new_ids), eos), text

    results = {}
    for item in items:
        gen = item["gen"]
        op = next((p for p, t in enumerate(gen) if t == opener), None)
        item["veto_prefix"] = None if op is None else gen[:op]
        t = item["turn"]
        item["anti_prefix"] = None if t.get("name_start") is None else gen[:t["name_start"] - len(item["input_ids"])]
    # baseline reproduction (no edit) from the same teacher-forced prefixes
    base_rep = Counter()
    for item in items:
        for kind in ("veto", "anti"):
            fires = item["veto_fires"] if kind == "veto" else item["anti_fires"]
            pref = item[f"{kind}_prefix"]
            if not fires or pref is None:
                continue
            ids = item["input_ids"] + pref
            new, _ = generate(ids, kind, None, None, None, MAX_NEW)
            o, _, _ = outcome(item, new, pref)
            item[f"{kind}_baseline"] = o
            base_rep[(kind, o)] += 1
    out["B_baseline_reproduction"] = {f"{k}:{o}": n for (k, o), n in base_rep.items()}
    log(f"baseline reproduction {out['B_baseline_reproduction']}")
    table = []
    for kind, layers, vecs in (("veto", VETO_L, v_ref), ("anti", ANTI_L, v_anti)):
        for layer in layers:
            for mname in ("low", "high"):
                m = M[kind][mname]
                cnt, n_abst, n_deg = Counter(), 0, 0
                detail = []
                for item in items:
                    fires = item["veto_fires"] if kind == "veto" else item["anti_fires"]
                    pref = item[f"{kind}_prefix"]
                    if not fires or pref is None:
                        continue
                    ids = item["input_ids"] + pref
                    new, rec = generate(ids, kind, layer, m, vecs[layer], MAX_NEW)
                    o, dg, text = outcome(item, new, pref)
                    lab = "bad" if item["label"] else "good"
                    cnt[(lab, o)] += 1
                    n_abst += int(rec[0]["alpha"] is None)
                    n_deg += int(any(dg.values()))
                    detail.append({"key": list(item["key"]), "label": lab, "outcome": o, "baseline": item.get(f"{kind}_baseline"),
                                   "degen": dg, "control": rec, "tail": text[-300:]})
                bad_changed = sum(n for (lab, o), n in cnt.items() if lab == "bad" and o != "same_write")
                good_broken = sum(n for (lab, o), n in cnt.items() if lab == "good" and o != "same_write")
                row = {"mechanism": kind, "layer": layer, "margin": mname, "m": m, "bad_changed": bad_changed,
                       "bad_fired": sum(n for (lab, o), n in cnt.items() if lab == "bad"),
                       "good_broken": good_broken, "good_fired": sum(n for (lab, o), n in cnt.items() if lab == "good"),
                       "degenerate": n_deg, "abstain": n_abst,
                       "outcomes": {f"{lab}:{o}": n for (lab, o), n in cnt.items()}}
                table.append(row)
                results[f"{kind}_L{layer}_{mname}"] = detail
                log(f"{kind} L{layer} m={mname} ({m:.2f}): bad changed {bad_changed}/{row['bad_fired']}, good broken {good_broken}/{row['good_fired']}, "
                    f"degen {row['degenerate']}, abstain {row['abstain']} {row['outcomes']}")
    chosen = {}
    for kind, layers in (("veto", VETO_L), ("anti", ANTI_L)):
        rows = [r for r in table if r["mechanism"] == kind and r["degenerate"] == 0]
        if rows:
            best = max(rows, key=lambda r: (r["bad_changed"] - r["good_broken"], -(r["margin"] == "high"), -r["layer"]))
            chosen[kind] = {k: best[k] for k in ("layer", "margin", "m", "bad_changed", "bad_fired", "good_broken", "good_fired")}
        else:
            chosen[kind] = None
    out["B_table"], out["B_chosen"] = table, chosen
    (J5 / "step2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))
    (J5 / "step2_detail.json").write_text(json.dumps(results, ensure_ascii=False, indent=1, default=float))
    lines = [f"# J5 step 2 (offline, {time.strftime('%m-%d %H:%M')})", "", f"counts {out['counts']}", "",
             f"A detector OOF: {out['A_detector']}", "", f"A transfer gate: {out['A_transfer_gate']}", "",
             f"B defaults: {out['B_defaults']}", "", f"baseline reproduction: {out['B_baseline_reproduction']}", "",
             "| mechanism | L | m | bad changed | good broken | degen | abstain | outcomes |", "|---|---|---|---|---|---|---|---|"]
    for r in table:
        lines.append(f"| {r['mechanism']} | {r['layer']} | {r['margin']} ({r['m']:.2f}) | {r['bad_changed']}/{r['bad_fired']} | "
                     f"{r['good_broken']}/{r['good_fired']} | {r['degenerate']} | {r['abstain']} | {r['outcomes']} |")
    lines += ["", f"chosen: {chosen}"]
    (J5 / "step2.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    log("J5_STEP2_DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
