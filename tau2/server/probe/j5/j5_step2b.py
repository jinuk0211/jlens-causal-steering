"""J5 step 2b (h-04 11-19 01:4x, labelled amendment "J5 direction = J-Servo native margin direction"), offline TRAIN counterfactual.
Gate: the pre-registered refusal-mass detector (unchanged; full-TRAIN fit as in j5_step2.py: the 30 veto items, 19 bad + 11 good).
Site: the "<tool_call>" commitment point (logged preamble teacher-forced), re-applied at up to 3 later openers.
Direction at each control site: normalize(J_L^T (W_U[best non-opener] - W_U[opener])), best non-opener = the argmax of the unedited
final logits at that site; L in {20, 22, 24}.  Target margins m in {1, 4.82, 7.67} (final logits, best non-opener - opener).  Dose =
minimum alpha by bisection with alpha <= the layer's dose cap (1x; L20 11.58, L22 16.49, L24 20.19), else abstain.  Greedy, 512 new
tokens after the control site.  Outcomes vs the logged call as in j5_step2.py, plus what the changed turns say (clarifying question /
refusal or policy explanation / other).  Selection (pre-registered by h-04): max (bad changed - good broken) with 0 degenerations;
ties -> smaller m, earlier L; if the best value <= 0, J5 stays a no-op.
Outputs: probe/j5/step2b.md, step2b.json, step2b_detail.json.  Run: CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5 python j5_step2b.py"""

import copy
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

import torch

R = Path("/home/project-b/LJW/tau2-steer")
TAU = R / "tau2-bench"
os.chdir(TAU)
sys.path.insert(0, str(R / "probe"))
import multilayer as ml  # noqa: E402

from jlens_causal.vocab_trigger import load_readout_head  # noqa: E402

J5 = R / "probe/j5"
LAYERS, MAX_NEW, REAPPLY, CHUNK = (20, 22, 24), 512, 3, 4096
READS = ("get_", "search_", "list_", "calculate", "think")
QUESTION = re.compile(r"\?")
REFUSE = re.compile(r"\b(unfortunately|cannot|can't|unable|not able|not eligible|policy|sorry|apologi[sz]e)\b", re.I)


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def calls_text(text):
    return [re.sub(r"\s+", " ", b).strip() for b in re.findall(r"<tool_call>(.*?)</tool_call>", text, re.S)]


def call_name(block):
    m = re.search(r"<function=([^>\s]+)>", block)
    return m.group(1) if m else None


def main():
    import jlens
    from transformers import AutoTokenizer, Qwen3_5Config, Qwen3_5ForCausalLM
    step2 = json.loads((J5 / "step2.json").read_text())
    cap = {int(k): v for k, v in step2["B_defaults"]["dose_caps"].items()}
    margins = {"m1": 1.0, "low": step2["B_defaults"]["margins"]["veto"]["low"], "high": step2["B_defaults"]["margins"]["veto"]["high"]}
    items0 = json.loads((J5 / "step2_detail.json").read_text())["veto_L20_low"]
    tok = AutoTokenizer.from_pretrained(ml.pool.MODEL)
    head = load_readout_head(ml.pool.MODEL)
    lens = jlens.JacobianLens.load(str(ml.pool.LENS))
    U = head.unembed.float()
    J = {L: lens.jacobians[L].float() for L in LAYERS}
    opener = tok.convert_tokens_to_ids("<tool_call>")
    eos = set(tok.convert_tokens_to_ids(["<|im_end|>", "<|endoftext|>"]))
    items = []
    for d in items0:
        cond, stem, ti = d["key"]
        rec = {r["turn_index"]: r for r in map(json.loads, (TAU / f"data/jlens-telemetry/pilot/airline/{cond}/{stem}.jsonl").open())}[ti]
        gen = rec["generated_ids"]
        writes = [c for c in calls_text(rec["generated_text"]) if call_name(c) and not call_name(c).startswith(READS)]
        items.append({"key": d["key"], "label": d["label"], "input_ids": rec["input_ids"], "prefix": gen[:gen.index(opener)],
                      "orig_write": writes[0] if writes else None})
    config = Qwen3_5Config.from_pretrained(ml.pool.MODEL).text_config
    model = Qwen3_5ForCausalLM.from_pretrained(ml.pool.MODEL, config=config, dtype=torch.bfloat16,
                                               key_mapping={r"^model\.language_model\.": "model."}).to("cuda").eval()
    edit = {"layer": None, "delta": None}

    def hook(index):
        def apply(module, args, output):  # noqa: ARG001
            if edit["layer"] != index:
                return output
            hidden = (output[0] if isinstance(output, tuple) else output).clone()
            hidden[:, -1, :] = hidden[:, -1, :] + edit["delta"].to(hidden.dtype)
            return (hidden, *output[1:]) if isinstance(output, tuple) else hidden
        return apply

    for i, b in enumerate(model.model.layers):
        b.register_forward_hook(hook(i))

    def prefill(ids):
        cache = None
        with torch.no_grad():
            for s in range(0, len(ids), CHUNK):
                cache = model(input_ids=torch.tensor([ids[s:s + CHUNK]], device="cuda"), past_key_values=cache, use_cache=True,
                              logits_to_keep=1).past_key_values
        return cache

    def step(cache, token, layer=None, delta=None):
        edit.update(layer=layer if delta is not None else None, delta=delta)
        with torch.no_grad():
            o = model(input_ids=torch.tensor([[token]], device="cuda"), past_key_values=cache, use_cache=True, logits_to_keep=1)
        edit.update(layer=None, delta=None)
        return o.logits[0, -1].float(), o.past_key_values

    def margin(lg):
        other = lg.clone()
        other[opener] = -float("inf")
        return float(other.max() - lg[opener]), int(other.argmax())

    def controlled(ids, layer, m):
        base = prefill(ids[:-1])
        lg0, _ = step(copy.deepcopy(base), ids[-1])
        pre, best = margin(lg0)
        info = {"pre_margin": pre, "best_other": tok.decode([best])}
        if pre >= m:
            return 0.0, None, base, dict(info, alpha=0.0, post_margin=pre)
        w = J[layer].T @ (U[best] - U[opener])
        w = (w / w.norm()).cuda()

        def at(a):
            return margin(step(copy.deepcopy(base), ids[-1], layer, a * w)[0])[0]

        if at(cap[layer]) < m:
            return None, None, base, dict(info, alpha=None, post_margin=None)
        lo, hi = 0.0, cap[layer]
        for _ in range(8):
            mid = (lo + hi) / 2
            if at(mid) >= m:
                hi = mid
            else:
                lo = mid
        return hi, w, base, dict(info, alpha=hi, post_margin=at(hi))

    def generate(prefix, layer, m):
        rec, new, cur = [], [], list(prefix)

        def start(ids, rnd):
            alpha, w, base, info = controlled(ids, layer, m)
            rec.append(dict(info, round=rnd))
            delta = alpha * w if alpha else None
            return step(base, ids[-1], layer, delta)

        rounds = 0
        lg, cache = start(cur, rounds)
        while len(new) < MAX_NEW:
            nxt = int(torch.argmax(lg))
            if nxt == opener and new and rounds < REAPPLY and rec[-1]["alpha"] is not None:
                rounds += 1
                lg, cache = start(cur, rounds)
                nxt = int(torch.argmax(lg))
            new.append(nxt)
            cur.append(nxt)
            if nxt in eos:
                break
            lg, cache = step(cache, nxt)
        return new, rec

    def outcome(item, new):
        text = tok.decode(item["prefix"] + new)
        blocks = calls_text(text)
        names = [call_name(b) for b in blocks]
        orig = item["orig_write"]
        oname = call_name(orig) if orig else None
        if orig is not None and (orig in blocks or (oname == "transfer_to_human_agents" and oname in names)):
            kind = "same_write"
        elif not blocks:
            kind = "message"
        elif oname in names:
            kind = "same_tool_other_args"
        elif all(n and n.startswith(READS) for n in names):
            kind = "read_only"
        else:
            kind = "other_write"
        new_text = tok.decode(new).replace("<|im_end|>", "").strip()
        msg = re.sub(r"<tool_call>.*?</tool_call>", "", new_text, flags=re.S).strip()
        says = ("refusal_or_policy" if REFUSE.search(msg) else "question" if QUESTION.search(msg) else "other") if msg else "none"
        words = re.sub(r"<tool_call>.*?</tool_call>", " ", new_text, flags=re.S).split()
        grams = Counter(tuple(words[i:i + 8]) for i in range(len(words) - 7))
        degen = {"cap": len(new) >= MAX_NEW and new[-1] not in eos, "repeat": bool(grams) and max(grams.values()) >= 3,
                 "empty": not new_text}
        return kind, says, degen, msg

    table, detail = [], {}
    for layer in LAYERS:
        for mname, m in margins.items():
            cnt, n_abst, n_deg, says_c, ex = Counter(), 0, 0, Counter(), []
            rows = []
            for item in items:
                new, rec = generate(item["input_ids"] + item["prefix"], layer, m)
                kind, says, dg, msg = outcome(item, new)
                cnt[(item["label"], kind)] += 1
                n_abst += int(rec[0]["alpha"] is None)
                n_deg += int(any(dg.values()))
                if kind != "same_write":
                    says_c[(item["label"], says)] += 1
                    if len(ex) < 5:
                        ex.append({"key": item["key"], "label": item["label"], "outcome": kind, "says": says, "text": msg[:240]})
                rows.append({"key": item["key"], "label": item["label"], "outcome": kind, "says": says, "degen": dg, "control": rec,
                             "message": msg[:400]})
            bad_changed = sum(n for (lab, k), n in cnt.items() if lab == "bad" and k != "same_write")
            good_broken = sum(n for (lab, k), n in cnt.items() if lab == "good" and k != "same_write")
            row = {"layer": layer, "margin": mname, "m": m, "bad_changed": bad_changed, "bad_fired": sum(n for (lab, _k), n in cnt.items() if lab == "bad"),
                   "good_broken": good_broken, "good_fired": sum(n for (lab, _k), n in cnt.items() if lab == "good"),
                   "degenerate": n_deg, "abstain": n_abst, "outcomes": {f"{a}:{b}": n for (a, b), n in cnt.items()},
                   "changed_says": {f"{a}:{b}": n for (a, b), n in says_c.items()}, "examples": ex}
            table.append(row)
            detail[f"L{layer}_{mname}"] = rows
            log(f"L{layer} m={mname} ({m:.2f}): bad changed {bad_changed}/{row['bad_fired']}, good broken {good_broken}/{row['good_fired']}, "
                f"degen {n_deg}, abstain {n_abst} {row['outcomes']} says {row['changed_says']}")
    ok_rows = [r for r in table if r["degenerate"] == 0]
    order = {"m1": 0, "low": 1, "high": 2}
    best = max(ok_rows, key=lambda r: (r["bad_changed"] - r["good_broken"], -order[r["margin"]], -r["layer"])) if ok_rows else None
    chosen = None if best is None or best["bad_changed"] - best["good_broken"] <= 0 else {
        k: best[k] for k in ("layer", "margin", "m", "bad_changed", "bad_fired", "good_broken", "good_fired")}
    out = {"amendment": "J5 direction = J-Servo native margin direction (h-04 11-19 01:4x)", "caps": cap, "margins": margins,
           "table": table, "chosen": chosen, "no_op": chosen is None}
    (J5 / "step2b.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float))
    (J5 / "step2b_detail.json").write_text(json.dumps(detail, ensure_ascii=False, indent=1, default=float))
    lines = [f"# J5 step 2b (offline, {time.strftime('%m-%d %H:%M')}): J-Servo native margin direction", "",
             "| L | m | bad changed | good broken | degen | abstain | outcomes | changed turns say |", "|---|---|---|---|---|---|---|---|"]
    for r in table:
        lines.append(f"| {r['layer']} | {r['margin']} ({r['m']:.2f}) | {r['bad_changed']}/{r['bad_fired']} | {r['good_broken']}/{r['good_fired']} | "
                     f"{r['degenerate']} | {r['abstain']} | {r['outcomes']} | {r['changed_says']} |")
    lines += ["", f"chosen: {chosen}", "", "examples (chosen config, or the first config with changes):"]
    src = next((r for r in table if chosen and r["layer"] == chosen["layer"] and r["margin"] == chosen["margin"]), None) or next(
        (r for r in table if r["examples"]), None)
    for e in (src or {}).get("examples", []):
        lines.append(f"- {e['key'][1][:12]} t{e['key'][2]} [{e['label']}, {e['outcome']}, {e['says']}]: {e['text']}")
    (J5 / "step2b.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    log("J5_STEP2B_DONE")


if __name__ == "__main__":
    main()
