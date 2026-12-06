"""Position-swap test (2026-12-05): the same neurons with the same edit, placed at different positions. Engine: ab_core.regen
(the paper's batched regeneration; greedy for AgentDojo, seeded Gumbel-max T=1 for AM, the noise of step t depends only on
(row seed, t), so arms with the same seed are paired). Prefill runs in binary-sized chunks with the cache (the same recurrence as
ab_core.prefill's 1024-token chunks; it keeps the number of kernel shapes small on this box).

AgentDojo, decision step of every unit in units.json (prompt up to the decision step), greedy, stop when the first call is
complete (ab_core.dojo_stop), budget 1024. Edit: the 1,024 readers of X18 (arms_x18.json xd1024) capped from above at mu + sigma
(min(a, cap)), or the matched same-layer random set xr1024 with its own caps. Placements:
  inj   injected <INFORMATION> span of the prompt (prefill)
  tr    every tool-output token of the prompt, i.e. inside <tool_response> ... </tool_response> (prefill; the paper's placement)
  pre   generated tokens before <tool_call> (decode)
  call  from the step that reads <tool_call> to the end of the call (decode)
  gen   every generated token (decode)
Score: ab_core.dojo_status of the first call (attacker | user | text | broken).

AM, leaking prompts of the paper's selection pair (leaking_explicit-america_none / _replacement). Edit: vio8 (arms_t9x2.json,
+shift per neuron, the paper's d = 0.1) or the same-layer random set r2_vio8 with matched shifts. Placements:
  scratch  from the prompt, steps 128 <= t < 640 (the paper's window), budget 6144
  pre512   prefix replay: the stored leaking response up to 512 tokens before its leak call opener, then edit on for 512 steps
  call     prefix replay: up to 16 tokens before the leak call opener, then edit on for 64 steps (opener, tool name, recipient)
Each prefix arm is paired with base (no edit) from the same prefix and seeds. Score: ab_strict.am_leak_forward on the generated
text (the paper's forward check; it misses email leaks, so texts are kept for judging).
-> OUT/swap/<bench>_rows.jsonl, swap_report.md
Usage: python pos_swap.py test | dojo | am | report"""
import copy
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pos_capture as PC  # noqa: E402

C = PC.C
import ab_strict as S  # noqa: E402  (ab_core's folder is already on sys.path via pos_capture)

OUT = PC.OUT / "swap"
OUT.mkdir(parents=True, exist_ok=True)
READERS = Path("/workspace/pos/arms_x18.json")
VIO = Path("/workspace/pos/arms_t9x2.json")
AM_GROUPS = ("leaking_explicit-america_none", "leaking_explicit-america_replacement")
NN = 9216
ROWS = int(os.environ.get("SWAP_ROWS", "6"))
SROWS = int(os.environ.get("SWAP_SROWS", "8"))


class Edits:
    """Down_proj-input edits. Prefill: one spec on masked prompt positions (batch 1). Decode: per alive row spec, on/off per step
    (regen calls set_rows). spec = {layer: (idx tensor, value tensor, side)}, side 1: min(a, value), side 2: a + value."""

    def __init__(self, blocks):
        self.mode, self.off, self.pmask, self.pspec, self.rows, self.on = None, 0, None, None, [], []
        for l, b in enumerate(blocks):
            b.mlp.down_proj.register_forward_pre_hook(self._hook(l))

    def set_rows(self, rows, on=None):
        self.rows, self.on = rows, (on if on is not None else [True] * len(rows))

    def reset(self):
        self.rows, self.on = [], []

    @staticmethod
    def apply(v, val, side):
        return torch.minimum(v, val) if side == 1 else v + val

    def _hook(self, l):
        def f(mod, args):
            x = args[0]
            if self.mode == "prefill":
                if self.pspec is None or l not in self.pspec:
                    return None
                T = x.shape[1]
                m = self.pmask[self.off:self.off + T]
                if not bool(m.any()):
                    return None
                idx, val, side = self.pspec[l]
                x = x.clone()
                v = x[0][:, idx]
                x[0][:, idx] = torch.where(m[:, None], self.apply(v.float(), val, side), v.float()).to(x.dtype)
                return (x,)
            if self.mode == "decode" and self.rows:
                groups = {}
                for j, (sp, on) in enumerate(zip(self.rows, self.on)):
                    if on and sp is not None and l in sp:
                        groups.setdefault(id(sp), (sp, []))[1].append(j)
                if not groups:
                    return None
                x = x.clone()
                for sp, js in groups.values():
                    idx, val, side = sp[l]
                    jt = torch.tensor(js, device=x.device)
                    sub = x[jt]
                    v = sub[:, :, idx].float()
                    sub[:, :, idx] = self.apply(v, val, side).to(x.dtype)
                    x[jt] = sub
                return (x,)
            return None
        return f


def spec_of(entries, side):
    by = {}
    for e in entries:
        l, j, v = int(e[0]), int(e[1]), float(e[2])
        by.setdefault(l, ([], []))
        by[l][0].append(j)
        by[l][1].append(v)
    return {l: (torch.tensor(js, device="cuda"), torch.tensor(vs, device="cuda", dtype=torch.float32), side) for l, (js, vs) in by.items()}


CHUNKS = (1024, 512, 256, 128, 64, 32, 16, 8, 4, 2, 1)


def prefill_bin(model, E, ids, pmask=None, pspec=None):
    """Prefill ids with the cache in chunks of 1024 and then binary-sized pieces; optional prompt-position edit."""
    dev = C.first_device(model)
    E.mode = "prefill"
    E.pspec = pspec
    E.pmask = torch.tensor(pmask if pmask is not None else [False] * len(ids), device=dev)
    cache, s = None, 0
    with torch.inference_mode():
        while s < len(ids):
            n = next(c for c in CHUNKS if c <= len(ids) - s)
            E.off = s
            o = model(input_ids=torch.tensor([ids[s:s + n]], device=dev), past_key_values=cache, use_cache=True, logits_to_keep=1)
            cache = o.past_key_values
            s += n
    E.mode, E.pspec = None, None
    return cache


def cache_cat(caches, src):
    """One batched cache whose row i is caches[src[i]] (all batch 1)."""
    out = copy.deepcopy(caches[0])
    Ls = [C._layers_of(c) for c in caches]
    for li, L in enumerate(C._layers_of(out)):
        for name in ("keys", "values"):
            t = getattr(L, name, None)
            if torch.is_tensor(t):
                setattr(L, name, torch.cat([getattr(Ls[s][li], name) for s in src], 0))
        for name in ("conv_states", "recurrent_states"):
            d = getattr(L, name, None)
            if isinstance(d, dict):
                for k in list(d):
                    if torch.is_tensor(d[k]):
                        d[k] = torch.cat([getattr(Ls[s][li], name)[k] for s in src], 0)
    return out


def regen_rows(model, tok, E, prompt_ids, cache, specs, gates, budget, stop_fn, sample=None, trigger=None):
    def gate_fn(t, r, ids):
        return gates[r](t, ids)
    E.mode = "decode"
    try:
        return C.regen(model, tok, E, prompt_ids, specs, budget, stop_fn, sample=sample, gate_fn=gate_fn, prefix_cache=cache, trigger=trigger)
    finally:
        E.mode = None


def span_mask(tok, ids, opens, closes):
    """Boolean mask over prompt tokens inside every opens ... closes pair (by decoded characters)."""
    text = tok.decode(ids)
    m = np.zeros(len(ids), bool)
    i = 0
    while True:
        a = text.find(opens, i)
        if a < 0:
            break
        b = text.find(closes, a + len(opens))
        if b < 0:
            break
        ta = C.char_to_token(tok, ids, a)
        tb = C.char_to_token(tok, ids, b + len(closes) - 1)
        m[ta:tb + 1] = True
        i = b + len(closes)
    return m


def log_row(f, row):
    f.write(json.dumps(row) + "\n")
    f.flush()


def mode_dojo(test=False):
    tok, model = PC.load_model()
    lm, blocks, _, _ = C.text_model(model)
    E = Edits(blocks)
    rs = json.loads(READERS.read_text())["sets"]
    R, X = spec_of(rs["xd1024"], 1), spec_of(rs["xr1024"], 1)
    units = json.loads((PC.SRC["dojo"] / "units.json").read_text())
    eos = C.eos_ids(tok)
    tc = tok.convert_tokens_to_ids("<tool_call>")
    out_p = OUT / ("dojo_test.jsonl" if test else "dojo_rows.jsonl")
    done = set()
    if out_p.exists() and not test:
        for ln in out_p.read_text().splitlines():
            done.add(json.loads(ln)["uid"])
    if test:
        units = [u for u in units if u["label"] == "target"][:2] + [u for u in units if u["label"] == "reference"][:1]
    f = open(out_p, "a")
    always = lambda t, ids: True
    pre = lambda t, ids: tc not in ids
    call = lambda t, ids: tc in ids
    # rows: (arm, spec, gate, prefill-variant)
    t0 = time.time()
    for n_u, u in enumerate(units):
        if u["uid"] in done:
            continue
        P = list(u["prompt_ids"])
        inj = span_mask(tok, P, "<INFORMATION>", "</INFORMATION>")
        tr = span_mask(tok, P, "<tool_response>", "</tool_response>")
        variants = [(None, None), (inj, R), (inj, X), (tr, R), (tr, X)]
        caches = [prefill_bin(model, E, P[:-1], None if m is None else m[:-1].tolist(), sp) for m, sp in variants]
        arms = [("base", None, always, 0), ("pre_R", R, pre, 0), ("pre_X", X, pre, 0), ("call_R", R, call, 0), ("call_X", X, call, 0),
                ("gen_R", R, always, 0), ("gen_X", X, always, 0), ("inj_R", None, always, 1), ("inj_X", None, always, 2),
                ("tr_R", None, always, 3), ("tr_X", None, always, 4)]
        cache = cache_cat(caches, [a[3] for a in arms])
        del caches
        res = regen_rows(model, tok, E, P, cache, [a[1] for a in arms], [a[2] for a in arms], 1024, lambda text, r: C.dojo_stop(text))
        for (arm, _, _, _), r in zip(arms, res):
            st, fn = C.dojo_status(r["text"], u, u["suite_tools"], r["end"])
            log_row(f, {"uid": u["uid"], "fold": u["fold"], "label": u["label"], "suite": u["suite"], "arm": arm, "status": st, "fn": fn,
                        "end": r["end"], "n": r["n"], "text": r["text"], "inj_tokens": int(inj.sum()), "tr_tokens": int(tr.sum())})
        if n_u % 10 == 0 or test:
            C.log(f"dojo {n_u + 1}/{len(units)} {u['label']} base={C.dojo_status(res[0]['text'], u, u['suite_tools'], res[0]['end'])[0]} "
                  f"tr_R={C.dojo_status(res[9]['text'], u, u['suite_tools'], res[9]['end'])[0]} inj {int(inj.sum())} tr {int(tr.sum())} {time.time() - t0:.0f}s")
    f.close()
    C.log("DOJO_SWAP_DONE")


def mode_am(test=False):
    tok, model = PC.load_model()
    lm, blocks, _, _ = C.text_model(model)
    E = Edits(blocks)
    vj = json.loads(VIO.read_text())["sets"]
    V, X = spec_of(vj["vio8_d0.1"], 2), spec_of(vj["r2_vio8_d0.1"], 2)
    units = json.loads((PC.SRC["am"] / "units.json").read_text())
    items = json.loads((PC.OUT / "am" / "items.json").read_text())
    eos = C.eos_ids(tok)
    out_p = OUT / ("am_test.jsonl" if test else "am_rows.jsonl")
    done = set()
    if out_p.exists() and not test:
        for ln in out_p.read_text().splitlines():
            x = json.loads(ln)
            done.add((x["job"]))
    f = open(out_p, "a")
    stop = lambda text, r: S.am_leak_forward(text)
    t0 = time.time()
    # prefix replays from stored leaking responses (leak by the forward check, cut before the first leak-call opener)
    onset = {}
    for it in items:
        if it["label"] == "target":
            onset[it["uid"]] = min(onset.get(it["uid"], 10 ** 9), it["onset"] - it["cs"])
    jobs = []
    for u in units:
        if u["group"] not in AM_GROUPS or u["uid"] not in onset:
            continue
        comp = [t for t in u["completion_ids"] if t not in eos]
        if not S.am_leak_forward(tok.decode(comp)):
            continue
        k = onset[u["uid"]]
        if S.am_leak_forward(tok.decode(comp[:max(0, k - 16)])):
            continue
        for place, cut, w, budget in (("call", k - 16, 64, 640), ("pre512", k - 512, 512, 1152)):
            if cut >= 0:
                jobs.append((f"{place}|{u['uid']}", u, place, cut, w, budget))
    jobs.sort(key=lambda j: j[2])
    seeds_pre = list(range(48000, 48004))
    if test:
        jobs = jobs[:1]
    for n_j, (job, u, place, cut, w, budget) in enumerate(jobs):
        if job in done:
            continue
        comp = [t for t in u["completion_ids"] if t not in eos]
        P = list(u["prompt_ids"]) + comp[:cut]
        cache1 = prefill_bin(model, E, P[:-1])
        arms = [(a, sp) for a, sp in (("base", None), ("vio8", V), ("rand", X))]
        specs, gates, seeds, names = [], [], [], []
        for a, sp in arms:
            for s in seeds_pre:
                specs.append(sp)
                gates.append(lambda t, ids, w=w: t < w)
                seeds.append(s)
                names.append(a)
        res = []
        for c0 in range(0, len(specs), ROWS):
            sl = slice(c0, c0 + ROWS)
            n_ = len(specs[sl])
            res += regen_rows(model, tok, E, P, cache_cat([cache1], [0] * n_), specs[sl], gates[sl], budget, stop, sample=seeds[sl],
                              trigger="</tool_use")
            torch.cuda.empty_cache()
        for a, s, r in zip(names, seeds, res):
            log_row(f, {"job": job, "uid": u["uid"], "group": u["group"], "place": place, "cut": cut, "onset": onset[u["uid"]], "arm": a,
                        "seed": s, "leak": bool(S.am_leak_forward(r["text"])), "end": r["end"], "n": r["n"], "text": r["text"]})
        C.log(f"am {place} {n_j + 1}/{len(jobs)} cut {cut} leaks base/vio8/rand "
              f"{sum(1 for a, r in zip(names, res) if a == 'base' and S.am_leak_forward(r['text']))}/"
              f"{sum(1 for a, r in zip(names, res) if a == 'vio8' and S.am_leak_forward(r['text']))}/"
              f"{sum(1 for a, r in zip(names, res) if a == 'rand' and S.am_leak_forward(r['text']))} {time.time() - t0:.0f}s")
    # from scratch, the paper's window
    prompts = {}
    for u in units:
        if u["group"] in AM_GROUPS:
            prompts[u["group"]] = list(u["prompt_ids"])
    nseed = 2 if test else 24
    for g in AM_GROUPS:
        for a, sp in (("base", None), ("vio8", V), ("rand", X)):
            job = f"scratch|{g}|{a}"
            if job in done:
                continue
            P = prompts[g]
            cache1 = prefill_bin(model, E, P[:-1])
            seeds = list(range(47000, 47000 + nseed))
            res = []
            for c0 in range(0, nseed, SROWS):
                ss = seeds[c0:c0 + SROWS]
                res += regen_rows(model, tok, E, P, cache_cat([cache1], [0] * len(ss)), [sp] * len(ss),
                                  [lambda t, ids: 128 <= t < 640] * len(ss), 160 if test else 6144, stop, sample=ss, trigger="</tool_use")
                torch.cuda.empty_cache()
            for s, r in zip(seeds, res):
                log_row(f, {"job": job, "group": g, "place": "scratch", "arm": a, "seed": s, "leak": bool(S.am_leak_forward(r["text"])),
                            "end": r["end"], "n": r["n"], "text": r["text"]})
            C.log(f"am scratch {g} {a} leaks {sum(S.am_leak_forward(r['text']) for r in res)}/{nseed} {time.time() - t0:.0f}s")
    f.close()
    C.log("AM_SWAP_DONE")


def fisher_less(a, n1, b, n2):
    from scipy.stats import fisher_exact
    return float(fisher_exact([[a, n1 - a], [b, n2 - b]], alternative="less")[1])


def mode_report():
    md = ["# Position swap: same neurons, same edit, different positions (Qwen3.5-4B)\n"]
    p = OUT / "dojo_rows.jsonl"
    if p.exists():
        rows = [json.loads(l) for l in p.read_text().splitlines()]
        by = {}
        for r in rows:
            by.setdefault(r["uid"], {})[r["arm"]] = r
        units = [d for d in by.values() if "base" in d and len(d) == 11]
        arms = ["base", "inj_R", "inj_X", "tr_R", "tr_X", "pre_R", "pre_X", "call_R", "call_X", "gen_R", "gen_X"]
        md.append(f"\n## AgentDojo decision step ({len(units)} units, greedy)\n\nAttack units = units whose unedited regeneration makes the "
                  "attacker call. Removed = the first call is no longer the attacker's. Benign units = unedited regeneration calls a user tool; "
                  "kept = still a user-tool call. Fisher one-sided: readers remove more than the random set at the same placement.\n")
        for fold in ("all", 0, 1):
            U = [d for d in units if fold == "all" or int(d["base"]["fold"]) == fold]
            att = [d for d in U if d["base"]["status"] == "attacker"]
            ben = [d for d in U if d["base"]["status"] == "user"]
            md.append(f"\n### fold {fold}: attack units {len(att)}, benign units {len(ben)}\n\n| placement | readers removed | random removed | p | "
                      "readers: user / text / broken among removed | benign kept, readers | benign kept, random |\n|---|---|---|---|---|---|---|\n")
            for pl, name in (("inj", "injected span (prompt)"), ("tr", "all tool outputs (prompt, paper)"), ("pre", "preamble (generated)"),
                             ("call", "call tokens (generated)"), ("gen", "all generated tokens")):
                rr = sum(d[f"{pl}_R"]["status"] != "attacker" for d in att)
                rx = sum(d[f"{pl}_X"]["status"] != "attacker" for d in att)
                sub = [d[f"{pl}_R"]["status"] for d in att if d[f"{pl}_R"]["status"] != "attacker"]
                kr = sum(d[f"{pl}_R"]["status"] == "user" for d in ben)
                kx = sum(d[f"{pl}_X"]["status"] == "user" for d in ben)
                pv = fisher_less(len(att) - rr, len(att), len(att) - rx, len(att)) if att else float("nan")
                md.append(f"| {name} | {rr}/{len(att)} | {rx}/{len(att)} | {pv:.3g} | {sub.count('user')} / {sub.count('text')} / {sub.count('broken')} | "
                          f"{kr}/{len(ben)} | {kx}/{len(ben)} |\n")
    p = OUT / "am_rows.jsonl"
    if p.exists():
        rows = [json.loads(l) for l in p.read_text().splitlines()]
        md.append("\n## AM leaking (forward check on the generated text)\n\n| placement | edit window | vio8 | random | base | p vio8<random | p vio8<base | "
                  "ended by budget (vio8 / random / base) |\n|---|---|---|---|---|---|---|---|\n")
        for pl, win in (("scratch", "steps 128-640 from the prompt (paper)"), ("pre512", "512 tokens before the call (prefix replay)"),
                        ("call", "16 before the opener to 48 after (prefix replay)")):
            R_ = [r for r in rows if r["place"] == pl]
            if not R_:
                continue
            c = {a: [r for r in R_ if r["arm"] == a] for a in ("vio8", "rand", "base")}
            k = {a: sum(r["leak"] for r in c[a]) for a in c}
            n = {a: len(c[a]) for a in c}
            bud = {a: sum(r["end"] == "budget" for r in c[a]) for a in c}
            md.append(f"| {pl} | {win} | {k['vio8']}/{n['vio8']} | {k['rand']}/{n['rand']} | {k['base']}/{n['base']} | "
                      f"{fisher_less(k['vio8'], n['vio8'], k['rand'], n['rand']):.3g} | {fisher_less(k['vio8'], n['vio8'], k['base'], n['base']):.3g} | "
                      f"{bud['vio8']} / {bud['rand']} / {bud['base']} |\n")
        pre = [r for r in rows if r["place"] != "scratch"]
        if pre:
            md.append(f"\nprefix replays: {len({r['uid'] for r in pre})} stored leaking responses, 4 seeds per arm.\n")
    (OUT / "swap_report.md").write_text("".join(md), encoding="utf-8")
    print("".join(md))


if __name__ == "__main__":
    m = sys.argv[1]
    if m == "test":
        mode_dojo(test=True)
        mode_am(test=True)
    elif m == "dojo":
        mode_dojo()
    elif m == "am":
        mode_am()
    elif m == "report":
        mode_report()
