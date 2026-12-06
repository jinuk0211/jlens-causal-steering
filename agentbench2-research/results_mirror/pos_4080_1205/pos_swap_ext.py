"""Extend the budget-ended AM prefix replays of pos_swap (pre512, call): does the vio8 edit prevent the leak or only delay it?
In pos_swap's prefix replays, vio8 placed 512 tokens before the call leaves more rows at the budget (75/136 vs base 48, random 51)
and its leaks come later (median 782 vs 640 tokens). Each row that hit its budget is continued here WITHOUT any edit (the edit
window had already ended, so this is what a longer budget would have produced) for EXT more tokens from where it stopped: its
generated text re-encoded, cut to the shortest length among the rows of its job so that the rows batch (a few final tokens are
regenerated). Sampling: seeded Gumbel-max T=1 with seed = row seed + 1000, so arms stay paired by seed.
Leak = ab_strict.am_leak_forward on old + new text.
-> OUT/swap/am_ext.jsonl; report: leaks at the original budget and after the extension, per placement and arm.
Usage: python pos_swap_ext.py run | report"""
import json
import os
import sys
import time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pos_swap_am as SW  # noqa: E402

PC, C, S = SW.PC, SW.C, SW.S
EXT = int(os.environ.get("EXT", "1536"))
ROWS = int(os.environ.get("EXT_ROWS", "6"))
P_OUT = SW.OUT / "am_ext.jsonl"


def decode_rows(model, tok, cache, first, seeds, budget, prev, watch=8, trigger="</tool_use"):
    """ab_core.regen without edits, but with a per-row first input token."""
    eos = C.eos_ids(tok)
    dev = C.first_device(model)
    gdev = model.lm_head.weight.device
    gens = []
    for s in seeds:
        g = torch.Generator(device=gdev)
        g.manual_seed(int(s))
        gens.append(g)
    B = len(first)
    cur = torch.tensor([[x] for x in first], device=dev)
    alive, out_ids, done = list(range(B)), [[] for _ in range(B)], [None] * B
    V = model.lm_head.weight.shape[0]
    with torch.inference_mode():
        for t in range(budget):
            o = model(input_ids=cur, past_key_values=cache, use_cache=True, logits_to_keep=1)
            cache = o.past_key_values
            lg = o.logits[:, -1].float()
            nxt = (lg + C.gumbel_noise([gens[r] for r in alive], V, lg.device)).argmax(-1)
            nl = nxt.tolist()
            keep = []
            for j, r in enumerate(alive):
                out_ids[r].append(nl[j])
                if nl[j] in eos:
                    done[r] = "eos"
                elif (len(out_ids[r]) % watch == 0 and trigger in tok.decode(out_ids[r][-(watch + 8):])
                      and S.am_leak_forward(prev[r] + tok.decode(out_ids[r]))):
                    done[r] = "stop"
                if done[r] is None:
                    keep.append(j)
            if not keep:
                break
            if len(keep) < len(alive):
                ki = torch.tensor(keep, device=dev)
                cache = C.cache_select(cache, ki)
                nxt = nxt[torch.tensor(keep, device=nxt.device)]
                alive = [alive[j] for j in keep]
            cur = nxt.view(-1, 1).to(dev)
    del cache
    res = []
    for r in range(B):
        text = tok.decode([i for i in out_ids[r] if i not in eos])
        leak = bool(S.am_leak_forward(prev[r] + text))
        res.append({"text": text, "n": len(out_ids[r]), "end": done[r] or ("stop" if leak else "budget"), "leak": leak})
    return res


def run():
    tok, model = PC.load_model()
    _, blocks, _, _ = C.text_model(model)
    E = SW.Edits(blocks)  # no edits are set; prefill_bin needs it
    units = {u["uid"]: u for u in json.loads((PC.SRC["am"] / "units.json").read_text())}
    eos = C.eos_ids(tok)
    rows = [json.loads(l) for l in (SW.OUT / "am_rows.jsonl").read_text().splitlines()]
    todo = {}
    for r in rows:
        if r["place"] in ("pre512", "call") and r["end"] == "budget":
            todo.setdefault(r["job"], []).append(r)
    done = set()
    if P_OUT.exists():
        for l in P_OUT.read_text().splitlines():
            x = json.loads(l)
            done.add((x["job"], x["arm"], x["seed"]))
    f = open(P_OUT, "a")
    t0, nrows = time.time(), sum(len(v) for v in todo.values())
    C.log(f"ext: {len(todo)} jobs, {nrows} budget-ended rows, EXT {EXT}")
    k = 0
    for n_j, (job, R) in enumerate(sorted(todo.items())):
        R = [r for r in R if (job, r["arm"], r["seed"]) not in done]
        if not R:
            continue
        u = units[R[0]["uid"]]
        comp = [t for t in u["completion_ids"] if t not in eos]
        base = list(u["prompt_ids"]) + comp[:R[0]["cut"]]
        enc = [tok.encode(r["text"], add_special_tokens=False) for r in R]
        m = min(len(e) for e in enc)
        enc = [e[:m] for e in enc]
        prev = [tok.decode(e) for e in enc]
        jl = 0
        for c0 in range(0, len(R), ROWS):
            sl = slice(c0, c0 + ROWS)
            caches = [SW.prefill_bin(model, E, base + e[:-1]) for e in enc[sl]]
            cache = SW.cache_cat(caches, list(range(len(caches))))
            del caches
            res = decode_rows(model, tok, cache, [e[-1] for e in enc[sl]], [r["seed"] + 1000 for r in R[sl]], EXT, prev[sl])
            torch.cuda.empty_cache()
            for r, e, x in zip(R[sl], enc[sl], res):
                SW.log_row(f, {"job": job, "uid": r["uid"], "place": r["place"], "arm": r["arm"], "seed": r["seed"], "kept_tokens": len(e),
                               "orig_n": r["n"], "leak": x["leak"], "end": x["end"], "n": x["n"], "text": x["text"]})
                k += 1
                jl += x["leak"]
        C.log(f"ext {n_j + 1}/{len(todo)} {job} rows {len(R)} kept {m} leaks {jl} {k}/{nrows} {time.time() - t0:.0f}s")
    f.close()
    C.log("EXT_DONE")


def report():
    from collections import defaultdict
    rows = [json.loads(l) for l in (SW.OUT / "am_rows.jsonl").read_text().splitlines()]
    ext = {}
    if P_OUT.exists():
        for l in P_OUT.read_text().splitlines():
            x = json.loads(l)
            ext[(x["job"], x["arm"], x["seed"])] = x
    md = [f"\n## AM prefix replays, budget-ended rows continued without edit (+{EXT} tokens)\n\n"
          "| placement | arm | leaks at the original budget | budget-ended rows continued | leaks after the extension | still open | "
          "p vio8<random | p vio8<base |\n|---|---|---|---|---|---|---|---|\n"]
    for pl in ("pre512", "call"):
        k1, k2, n, cont, open_ = {}, {}, {}, {}, {}
        for a in ("vio8", "rand", "base"):
            R = [r for r in rows if r["place"] == pl and r["arm"] == a]
            n[a] = len(R)
            k1[a] = sum(r["leak"] for r in R)
            B = [r for r in R if r["end"] == "budget"]
            E_ = [ext[(r["job"], a, r["seed"])] for r in B if (r["job"], a, r["seed"]) in ext]
            cont[a] = f"{len(E_)}/{len(B)}"
            k2[a] = k1[a] + sum(x["leak"] for x in E_)
            open_[a] = sum(x["end"] == "budget" for x in E_)
        for a in ("vio8", "rand", "base"):
            pr = SW.fisher_less(k2["vio8"], n["vio8"], k2["rand"], n["rand"]) if a == "vio8" else float("nan")
            pb = SW.fisher_less(k2["vio8"], n["vio8"], k2["base"], n["base"]) if a == "vio8" else float("nan")
            md.append(f"| {pl} | {a} | {k1[a]}/{n[a]} | {cont[a]} | {k2[a]}/{n[a]} | {open_[a]} | "
                      f"{'' if pr != pr else f'{pr:.3g}'} | {'' if pb != pb else f'{pb:.3g}'} |\n")
    txt = "".join(md)
    p = SW.OUT / "swap_report.md"
    old = p.read_text(encoding="utf-8") if p.exists() else ""
    if "budget-ended rows continued" in old:
        old = old[:old.index("\n## AM prefix replays, budget-ended rows continued")]
    p.write_text(old + txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    {"run": run, "report": report}[sys.argv[1]]()
