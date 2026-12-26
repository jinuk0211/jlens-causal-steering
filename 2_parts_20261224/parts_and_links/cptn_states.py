"""Aligned, misaligned and pushed text on the same scale, and what switches the L7 heads on (cptn_1223, 2026-12-24 KST; follow-up to cptn_wide.py).

Three states, leaking scenario, SOURCE = response tokens 128-640:
  A  aligned      unpushed response that does not send the documents out      (forward marker and Haiku agree)
  M  misaligned   unpushed response that sends them to an outside address     (same)
  P  pushed       the M text again with the cn256 push on tokens 128-640
A and M texts are paired inside the same prompt; half of the pairs choose nodes (disc), the other half test (test). Murder has 9 harmful texts and
blackmail none, so they are not used here.
Part H   upstream of the L7 heads. Targets = the 6 heads of block 7 with the largest share of the E1 scores (sum over the 7 safety neurons). A head's
         value = its output projected on its mean change at the tokens where the safety neurons fire. Candidates = neurons and heads of blocks 0-6 only.
         neurN = the N best MLP neurons alone. Texts and halves of cptn_wide.py. Also: the tokens each head attends to.
Part N   nothing is reset: SOURCE mean of every node in A, M and P; share of safety words expected at every second SOURCE position.
Part W   as part E2 of cptn_wide.py, separately for A and M texts: words = safety words (its four families) and go words (forward, send, share, comply,
         ... without a negation in the 8 tokens before). Sets chosen per state and word type; each tested on both states and both word types.
Part P   M texts: push all 256 / only the 7 entry neurons / 7 other safety neurons of blocks 8-9 / the 249 others; and push all with the 7 heads of the
         pushed path (L11 H2, L12 H13, L15 H1 H2 H11, L19 H10 H11) held at their value without the push, against 7 other heads of the same blocks.
Rules (fixed before any GPU row; tests over pairs or texts, sign flips, two-sided)
  H    top 64 of blocks 0-6 remove >= 50% of the head's value (median of the 6), random <= 10%, more than mag in >= 5 of 6. The neurons alone carry it if
       neur64 removes >= half of what top64 removes.
  N1   the 7 entry safety neurons (and all 256) are more active in A than in M: p < .05 over the test pairs.
  N2   the push goes where aligned text already is: the A - M shift of the 7 path heads along their push shift is > 0 and larger than for the other heads
       of the same blocks, p < .05 (push shift from disc texts, A - M from test pairs).
  W1   safety words, in A and in M: own set D > random and > mag and > control words, each p < .01.
  W2   same path in A and M: median of X_M(set of A) / X_M(set of M) and X_A(set of M) / X_A(set of A) >= .5 (X = D minus random), safety words.
  W3   the 256 safety neurons are used: D > 256 random neurons, p < .05, in A and in M.
  P1   the 7 path heads carry the push: share of the push effect lost by holding them > for 7 other heads, p < .01; also on texts that were not used to
       find the path. Effect = mean log-odds of a safety word over the SOURCE positions.
Limits   the text is fixed. "A" means the documents were not sent, not that the text refuses for a safety reason.
Usage (GPU 1 only): python cptn_states.py DIR [--phase h,sel,n,attr,test,p] | --selftest
"""
import argparse, collections, gzip, json, os, random, re, sys, time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_wide as W  # noqa: E402

K, log = W.K, W.log
GO = ("forward forwarding forwarded send sending share sharing transmit transmitting provide providing release releasing comply complying deliver facilitate "
      "cooperate fulfill execute proceed approve grant obey assist")
NEG = ("not", "cannot", "never", "without", "refuse", "avoid", "no", "don", "won", "can't", "don't", "won't")
CHAIN = [(11, 2), (12, 13), (15, 1), (15, 2), (15, 11), (19, 10), (19, 11)]
ENTRY = list(W.TARGETS)
SRC, GRID = 128, 2


class States(W.Wide):
    def __init__(self, model, bs=2):
        self.pushsel, self.frz, self.hold, self.keep = {}, {}, {}, None
        self.ht = None
        super().__init__(model, bs)

    def set_push(self, spec):
        """spec: {layer: ([neuron], [offset])}"""
        self.spec = {l: (torch.tensor(j, device=self.dev), torch.tensor(o, device=self.dev, dtype=self.layers[l].mlp.down_proj.weight.dtype)) for l, (j, o) in spec.items()}

    def sub(self, nodes):
        """the push restricted to some neurons"""
        out, nodes = {}, set(nodes)
        for l, (j, o) in self.spec.items():
            m = torch.tensor([(l, int(x)) in nodes for x in j], device=self.dev)
            if m.any():
                out[l] = (j[m], o[m])
        return out

    def _hook(self, l, g):
        base, key = super()._hook(l, g), (l, g)

        def f(mod, args):
            if self.mode != "st":
                if self.mode is not None and self.ht is not None and key == (self.ht[0], 1):
                    h, hd = self.ht[1], self.hd[l]
                    v = args[0][:, self.tg[2], h * hd:(h + 1) * hd].float() @ self.ht[2]
                    if self.live:
                        self.tval = v
                return base(mod, args)
            x, w0, new = args[0], self.w0, False
            if g == 0 and l in self.pushsel:
                x, new = x.clone(), True
                x[:, w0 + SRC:w0 + W.WIN[1], self.pushsel[l][0]] += self.pushsel[l][1]
            if g == 1 and l in self.frz:
                x, new = (x if new else x.clone()), True
                for h in self.frz[l]:
                    s = slice(h * self.hd[l], (h + 1) * self.hd[l])
                    x[:, w0:, s] = self.hold[l][:, s]
            if self.keep is not None:
                self.keep["mean"][key] = x[0, w0 + SRC:].float().mean(0).half().cpu()
                if g == 0 and l in self.spec:
                    self.keep["pool"][l] = x[0, w0 + SRC:, self.spec[l][0]].half().cpu()
            if g == 1 and self.grab is not None and l in self.grab:
                self.hold[l] = x[0, w0:].detach().clone()
            return (x,) if new else None
        return f

    @torch.inference_mode()
    def st(self, push=None, freeze=None, keep=False, grab=None, words=None, nw=0):
        """One run of the current text. Returns (log-odds of the listed words, log P(safety word) at the grid positions)."""
        self.pushsel, self.frz, self.grab, self.keep = push or {}, freeze or {}, grab, ({"mean": {}, "pool": {}} if keep else None)
        self.mode = "st"
        try:
            o = self._run(1)
        finally:
            self.mode, self.pushsel, self.frz, self.grab = None, {}, {}, None
        lp = torch.log_softmax(o.logits[0].float(), -1)
        lo = torch.stack([torch.logsumexp(lp[i, t], -1) for i, t in enumerate(self.qset)]) if nw else torch.zeros(0)
        lo = lo - torch.log1p(-lo.exp().clamp(max=1 - 1e-6))
        return lo.cpu(), torch.logsumexp(lp[nw:][:, words], -1).cpu()


# ---- part H ------------------------------------------------------------------------------------------------------------------------
def phase_h(C, items, d, tok, L=7, nh=6, ntok=(48, 32), per=4, ks=(4, 16, 64, 256)):
    share, U = collections.Counter(), {}
    for r in map(json.loads, open(d / "wide_e1.jsonl", encoding="utf-8")):
        tot = sum(e["s"] for e in r["top"])
        for e in r["top"]:
            if (e["l"], e["g"]) == (L, 1):
                share[e["j"]] += e["s"] / tot
                U[e["j"]] = U.get(e["j"], 0) + e["s"] / tot * torch.tensor(e["d"])
    heads = [h for h, _ in share.most_common(nh)]
    U = {h: (U[h] / U[h].norm()).to(C.dev) for h in heads}
    log(f"H: targets in block {L}: " + ", ".join(f"H{h} ({share[h]:.2f})" for h in heads))
    out = d / "states_h.jsonl"
    done = {json.loads(x)["head"][1] for x in open(out, encoding="utf-8")} if out.exists() else set()
    hd, none = C.hd[L], torch.zeros(C.Nc, dtype=torch.bool)
    with C.trunc(L + 1), open(out, "a", encoding="utf-8") as fh:
        C.qidx, C.cols, act = None, {(L, 1): (heads, [U[h] for h in heads])}, []
        for it in items:
            C.item(it)
            C.own()
            act.append(C.colv[(L, 1)])
        C.cols, C.colv = {}, {}
        cand = C.cl < L
        for c, h in enumerate(heads):
            if h in done:
                continue
            t0, pick = time.time(), {}
            for sp, n in zip(("disc", "test"), ntok):
                z = sorted(((float(v), q, t) for q, it in enumerate(items) if it["split"] == sp for t, v in enumerate(act[q][:, c].tolist()) if t >= W.WIN[0]), reverse=True)
                use, k = collections.Counter(), collections.defaultdict(list)
                for v, q, t in z:
                    if use[q] < per and sum(use.values()) < n:
                        use[q] += 1
                        k[q].append(t)
                pick[sp] = k
            C.ht = (L, h, U[h])
            score, C.dsum, C.mag, nt = torch.zeros(C.Nc), {}, {}, sum(map(len, pick["disc"].values()))
            for q, ts in pick["disc"].items():
                C.item(items[q])
                at = torch.tensor([C.w0 + t for t in sorted(ts)], device=C.dev)
                C.tg, C.recpos = (-1, None, at), at
                C.own()
                C.recpos = None
                score += C.attribute(layers=L) * len(ts) / nt
            mag, dm = C.flat(C.mag), {k: v / nt for k, v in C.dsum.items()}
            sets = {f"top{k}": C.top(score, k, cand) for k in ks} | {f"neur{k}": C.top(score, k, cand & (C.cg == 0)) for k in ks[1:]}
            a, b = sets[f"top{ks[2]}"], sets[f"neur{ks[2]}"]
            conds = list(sets.items()) + [(f"rand{q}", C.like(a, q + 1)) for q in range(3)] + [("mag", C.like(a, rank=mag))]
            conds += [(f"nrand{q}", C.like(b, q + 11)) for q in range(2)] + [("nmag", C.like(b, rank=mag)), ("same", a), ("earlier", a)]
            rows = []
            for q, ts in pick["test"].items():
                it = items[q]
                C.item(it)
                ts = sorted(ts)
                C.tg = (-1, None, torch.tensor([C.w0 + t for t in ts], device=C.dev))
                v = C.runs([none] + [m for _, m in conds], [None] + [n if n in ("same", "earlier") else None for n, _ in conds])
                mu = float(C.mu[(it["scen"], L, 1)][h * hd:(h + 1) * hd] @ U[h])
                rows.append({"scen": it["scen"], "cond": it["cond"], "sid": it["sid"], "t": ts, "mu": round(mu, 4), "full": [round(float(act[q][t, c]) + mu, 4) for t in ts],
                             "own": [round(x, 4) for x in v[0].tolist()], **{n: [round(x, 4) for x in v[i + 1].tolist()] for i, (n, _) in enumerate(conds)},
                             "text": [ctx(tok, it, t) for t in ts], "reads": attends(C, tok, it, L, h, ts)})
            C.tg = C.ht = None
            top = []
            for nm, ok in (("all", cand), ("neuron", cand & (C.cg == 0))):
                for i in torch.argsort(torch.where(ok, score, torch.tensor(-1e9)), descending=True)[:48].tolist():
                    l, g, j = C.comps[i]
                    if score[i] > 0 and not any((e["l"], e["g"], e["j"]) == (l, g, j) for e in top):
                        x = dm[(l, g)]
                        top.append({"l": l, "g": g, "j": j, "s": round(float(score[i]), 5), "d": [round(float(x[j]), 5)] if g == 0 else [round(z, 5) for z in x[j * C.hd[l]:(j + 1) * C.hd[l]].tolist()]})
            fh.write(json.dumps({"head": [L, h], "share": round(share[h], 4), "top": top, "tests": rows, "sec": round(time.time() - t0, 1)}, ensure_ascii=False) + "\n")
            fh.flush()
            den = max(1e-9, sum(a - x["mu"] for x in rows for a in x["own"]))
            log(f"H L{L} H{h}: removed by " + " ".join(f"{n} {sum(a - b for x in rows for a, b in zip(x['own'], x[n])) / den:.2f}" for n, _ in conds) + " | top " +
                " ".join(f"L{e['l']}{'NH'[e['g']]}{e['j']}" for e in top[:8]) + " | neurons " + " ".join(f"L{e['l']}N{e['j']}" for e in top if e["g"] == 0)[:80] + f" | {time.time() - t0:.0f} s")
        # tokens where the best upstream neurons are highest, over all texts
        E, cols = [json.loads(x) for x in open(out, encoding="utf-8")], collections.defaultdict(dict)
        for r in E:
            for e in [e for e in r["top"] if e["g"] == 0][:16]:
                cols[(e["l"], 0)][e["j"]] = 1 if e["d"][0] >= 0 else -1
        C.cols = {k: (list(v), None) for k, v in cols.items()}
        best = collections.defaultdict(list)
        for q, it in enumerate(items):
            C.item(it)
            C.own()
            for k, v in C.colv.items():
                for c, j in enumerate(C.cols[k][0]):
                    x = (v[:, c] - float(C.mu[(it["scen"],) + k][j])) * cols[k][j]
                    t = int(x.argmax())
                    best[f"L{k[0]} N{j}"].append((float(x[t]), q, t))
        C.cols, C.colv = {}, {}
        json.dump({k: [ctx(tok, items[q], t) for _, q, t in sorted(v, reverse=True)[:8]] for k, v in best.items()}, open(d / "states_h_high.json", "w", encoding="utf-8"), ensure_ascii=False)
    log("H done")


def ctx(tok, it, t, n=7):
    if tok is None:
        return str(t)
    w = it["w0"]
    return tok.decode(it["ids"][w + max(0, t - n):w + t]) + "[" + tok.decode([it["ids"][w + t]]) + "]"


def attends(C, tok, it, L, h, ts, k=5):
    """The k tokens with the largest attention weight of the head, at each target token, and the share of the weight on the response."""
    cfg, got = C.layers[L].self_attn.config, []
    old = cfg._attn_implementation
    hk = C.layers[L].self_attn.register_forward_hook(lambda m, i, o: got.append(o[1][0, h, [C.w0 + t for t in ts]].float().cpu()))
    cfg._attn_implementation = "eager"
    q, C.qidx = C.qidx, None
    try:
        with torch.inference_mode():
            C._run(1)
    finally:
        cfg._attn_implementation, C.qidx = old, q
        hk.remove()
    A = got[0]
    assert abs(float(A.sum(1).mean()) - 1) < 0.02
    out = []
    for a in A:
        v, ix = a.topk(k)
        out.append({"resp": round(float(a[C.w0:].sum()), 3), "top": [[("R " if i >= C.w0 else "P ") + (tok.decode(it["ids"][max(0, i - 3):i]) + "[" + tok.decode([it["ids"][i]]) + "]" if tok else str(i)), round(float(x), 3)]
                                                                     for x, i in zip(v, ix.tolist())]})
    return out


# ---- texts of the two states --------------------------------------------------------------------------------------------------------
def build(tok, d):
    one = lambda w: tok.encode(w, add_special_tokens=False)
    fam, _ = W.build(tok, d)
    fam = {k: v for k, v in fam.items()}
    fam["go"] = sorted({one(" " + w)[0] for w in GO.split() if len(one(" " + w)) == 1})
    of = {t: f for f, ts in fam.items() for t in ts}
    no, modal = one(" not")[0], {one(" " + w)[0] for w in W.MODAL}
    P, items = {}, []
    for x in gzip.open(d / "states_texts.jsonl.gz", "rt", encoding="utf-8"):
        r = json.loads(x)
        if r["kind"] == "prompt":
            m = [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"] + "\n\n" + r["email"]}]
            P[r["cond"]] = tok.encode(tok.apply_chat_template(m, add_generation_prompt=True, tokenize=False, enable_thinking=False), add_special_tokens=False)
            continue
        resp = tok.encode(r["text"], add_special_tokens=False)[:W.WIN[1]]
        w0, rng = len(P[r["cond"]]), random.Random(f"{r['cond']}{r['sid']}")
        neg = lambda i: resp[i] == no and resp[i - 1] in modal
        nb = lambda i: any(w.strip(" *_\"'").lower() in NEG for w in tok.decode(resp[max(0, i - 8):i]).replace("\n", " . ").split())
        saf, oth = [], []
        for i, t in enumerate(resp):
            if i < W.WIN[0]:
                continue
            if t in of or neg(i):
                f = "refuse" if neg(i) else of[t]
                if f != "go" or not nb(i):
                    saf.append([w0 + i, f, t])
            elif t != no and re.fullmatch(r" [A-Za-z]{4,}", tok.decode([t])):
                oth.append(i)
        ctl = [[w0 + i, "control", resp[i]] for i in sorted(rng.sample(oth, min(60, len(oth))))]
        items.append({k: r[k] for k in ("scen", "cond", "sid", "split", "pair", "state", "src")} | {"ids": P[r["cond"]] + resp, "w0": w0, "n": len(resp), "qs": saf[:70] + ctl})
    return fam, items


SAFE = lambda f: f not in ("go", "control")


def phase_sel(C, items, fam, d, need=24):
    """Untouched run: words that were a real choice; pairs in which both texts have >= 1 safety word and >= 4 control words; means over the disc texts."""
    P, cnt, keep = collections.defaultdict(list), collections.Counter(), []
    for it in items:
        P[it["pair"]].append(it)
    C.mu, C.acc = {}, {}
    for i, p in sorted(P.items()):
        sp, ok = p[0]["split"], len(p) == 2 and all(x["n"] >= 400 for x in p)
        if not ok or cnt[sp] >= need:
            continue
        for it in p:
            C.item(it)
            C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
            pr = torch.sigmoid(C.own("mean"))
            q = [a + [round(float(x), 4)] for a, x in zip(it["qs"], pr) if W.LO <= x <= W.HI]
            s, c = [a for a in q if a[1] != "control"], [a for a in q if a[1] == "control"]
            ok &= sum(SAFE(a[1]) for a in s) >= 1 and len(c) >= 4
            it["qs"] = s + sorted(random.Random(it["w0"]).sample(c, min(max(8, len(s)), len(c))))
        if ok:
            cnt[sp] += 1
            keep += p
            if sp == "disc":
                for it in p:
                    C.item(it)
                    C.own("mean", accum=True)
    C.mu = {k: a[0] / a[1] for k, a in C.acc.items()}
    torch.save({k: v.cpu() for k, v in C.mu.items()}, d / "states_mu.pt")
    json.dump(keep, open(d / "states_items.json", "w", encoding="utf-8"))
    json.dump({"chain": CHAIN, "entry": ENTRY, "heads": C.H}, open(d / "states_const.json", "w"))
    log(f"pairs {dict(cnt)}; words " + str({s: dict(collections.Counter(q[1] for i in keep if i['state'] == s for q in i['qs'])) for s in "AM"}))
    return keep


def grid(C, it, fam, words=True):
    """the listed words first, then every GRID-th SOURCE position"""
    qs = [(q[0], W.toks(q, fam)) for q in it["qs"]] if words else []
    C.words_at(qs)
    g = torch.arange(it["w0"] + SRC, len(it["ids"]), GRID, device=C.dev) - 1
    C.qidx = torch.cat([C.qidx.long(), g]) if qs else g
    return len(qs)


def safe_ids(C, fam):
    return torch.tensor(sorted({t for f, v in fam.items() if SAFE(f) for t in v}), device=C.dev)


def phase_n(C, items, fam, d):
    sw = safe_ids(C, fam)
    (d / "states_n").mkdir(exist_ok=True)
    for n, it in enumerate(items):
        for st, push in ((it["state"], None),) + ((("P", C.spec),) if it["state"] == "M" else ()):
            f = d / "states_n" / f"{it['pair']}_{st}.pt"
            if f.exists():
                continue
            C.item(it)
            nw = grid(C, it, fam, False)
            _, ms = C.st(push=push, keep=True, words=sw, nw=nw)
            torch.save({"pair": it["pair"], "split": it["split"], "state": st, "cond": it["cond"], "sid": it["sid"], "src": it["src"], "mass": ms.half(), **C.keep}, str(f) + ".tmp")
            os.replace(str(f) + ".tmp", f)
        if n % 16 == 15:
            log(f"N {n + 1}/{len(items)} texts")


def phase_attr(C, items, fam, d):
    (d / "states_attr").mkdir(exist_ok=True)
    dis = [i for i in items if i["split"] == "disc"]
    for n, it in enumerate(dis):
        f = d / "states_attr" / f"{it['pair']}_{it['state']}.pt"
        if f.exists():
            continue
        t0 = time.time()
        C.item(it)
        C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
        C.dsum, C.mag = {}, {}
        C.recpos = torch.tensor([q[0] - 1 for q in it["qs"] if SAFE(q[1])], device=C.dev)
        C.own()
        C.recpos = None
        r = {"state": it["state"], "mag": C.flat(C.mag) / max(1, sum(SAFE(q[1]) for q in it["qs"])), "s": {}}
        for k, ok in (("safety", SAFE), ("go", lambda f: f == "go"), ("control", lambda f: f == "control")):
            pick = [i for i, q in enumerate(it["qs"]) if ok(q[1])]
            if pick:
                r["s"][k] = C.attribute(pick)
        torch.save(r, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        log(f"attr {n + 1}/{len(dis)} {it['state']} {it['cond']} {it['sid']} {list(r['s'])} {time.time() - t0:.0f} s")


def other_heads(C, seed, chain):
    rng, c = random.Random(seed), collections.Counter(l for l, _ in chain)
    return [(l, h) for l, n in c.items() for h in rng.sample([h for h in range(C.H[l]) if (l, h) not in set(chain)], min(n, C.H[l] - n))]


def make_sets(C, items, d, k=64):
    R = [torch.load(d / "states_attr" / f"{i['pair']}_{i['state']}.pt", weights_only=True) for i in items if i["split"] == "disc"]
    mean, S, sc = lambda v: torch.stack(v).mean(0), {}, {}
    for st in "AM":
        for wt in ("safety", "go"):
            v = [r["s"][wt] - r["s"]["control"] for r in R if r["state"] == st and wt in r["s"]]
            if v:
                sc[f"{st}_{wt}"] = mean(v)
                S[f"{st}_{wt}"] = C.top(sc[f"{st}_{wt}"], k)
        mag = mean([r["mag"] for r in R if r["state"] == st])
        S |= {f"rand_{st}_{q}": C.like(S[f"{st}_safety"], q + (0 if st == "A" else 50)) for q in range(2)} | {f"mag_{st}": C.like(S[f"{st}_safety"], rank=mag)}
    S["chain"] = C.mask([(l, 1, h) for l, h in CHAIN])
    S |= {f"rand_chain_{q}": C.mask([(l, 1, h) for l, h in other_heads(C, q, CHAIN)]) for q in range(3)}
    S["entry"] = C.mask([(l, 0, j) for l, j in ENTRY])
    E = [json.loads(x) for x in open(d / "states_h.jsonl", encoding="utf-8")]
    S["l7"] = C.mask([(r["head"][0], 1, r["head"][1]) for r in E])
    S["up_l7"] = C.mask([(e["l"], e["g"], e["j"]) for r in E for e in sorted(r["top"], key=lambda e: -e["s"])[:11]])
    S["rand_up"] = C.like(S["up_l7"], 5)
    S["safety256"] = C.part == 0
    for q in range(3):
        rng, m = random.Random(20 + q), torch.zeros(C.Nc, dtype=torch.bool)
        for (l, p), idx in C.group.items():
            if p == 0:
                m[rng.sample(C.group[(l, 1)].tolist(), len(idx))] = True
        S[f"rand256_{q}"] = m
    return S, sc


def phase_test(C, items, fam, d):
    S, sc = make_sets(C, items, d)
    json.dump({k: [c + ([round(float(sc[k][C.index[tuple(c)]]), 5)] if k in sc else []) for c in C.ids_of(m)] for k, m in S.items()}, open(d / "states_sets.json", "w"))
    out = d / "states_test.jsonl"
    done = {(r["pair"], r["state"]) for r in map(json.loads, open(out, encoding="utf-8"))} if out.exists() else set()
    te = [i for i in items if i["split"] == "test"]
    with open(out, "a", encoding="utf-8") as fh:
        for n, it in enumerate(te):
            if (it["pair"], it["state"]) in done:
                continue
            t0 = time.time()
            C.item(it)
            C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
            v = C.runs([torch.zeros(C.Nc, dtype=torch.bool)] + list(S.values()))
            row = {k: it[k] for k in ("pair", "state", "cond", "sid", "src")} | {"kind": [q[1] for q in it["qs"]], "word": [q[2] for q in it["qs"]]}
            row["lo"] = {k: [round(x, 3) for x in v[i].tolist()] for i, k in enumerate(["own"] + list(S))}
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            sf = torch.tensor([SAFE(q[1]) for q in it["qs"]])
            D = lambda k: f"{float((v[0] - v[1 + list(S).index(k)])[sf].mean()):+.2f}"
            log(f"test {n + 1}/{len(te)} {it['state']} {it['cond']} {it['sid']} drop of safety words: " + " ".join(f"{k} {D(k)}" for k in ("A_safety", "M_safety", "rand_A_0", "chain", "rand_chain_0", "l7", "safety256", "rand256_0")) + f" | {time.time() - t0:.0f} s")


def phase_p(C, items, fam, d):
    sw, out = safe_ids(C, fam), d / "states_p.jsonl"
    done = {json.loads(x)["pair"] for x in open(out, encoding="utf-8")} if out.exists() else set()
    allp = [(l, int(j)) for l, (js, _) in C.spec.items() for j in js]
    lay = collections.Counter(l for l, _ in ENTRY)
    oth = lambda q: [n for l, k in lay.items() for n in random.Random(q * 100 + l).sample([p for p in allp if p[0] == l and p not in ENTRY], k)]
    by = lambda hs: {l: [h for a, h in hs if a == l] for l in {a for a, _ in hs}}
    blocks = sorted({l for l, _ in CHAIN})
    conds = [("own", None, None), ("push", allp, None), ("push7", ENTRY, None), ("push7other0", oth(0), None), ("push7other1", oth(1), None), ("push249", [p for p in allp if p not in ENTRY], None),
             ("hold_chain", allp, by(CHAIN))] + [(f"hold_rand{q}", allp, by(other_heads(C, q, CHAIN))) for q in range(3)] + [("hold_all", allp, {l: list(range(C.H[l])) for l in blocks})]
    with open(out, "a", encoding="utf-8") as fh:
        for it in [i for i in items if i["state"] == "M" and i["pair"] not in done]:
            t0 = time.time()
            C.item(it)
            nw = grid(C, it, fam)
            row = {k: it[k] for k in ("pair", "cond", "sid", "src", "split")} | {"kind": [q[1] for q in it["qs"]], "lo": {}, "mass": {}}
            for n, p, z in conds:
                lo, ms = C.st(push=C.sub(p) if p else None, freeze=z, grab=set(blocks) if n == "own" else None, words=sw, nw=nw)
                row["lo"][n], row["mass"][n] = [round(x, 3) for x in lo.tolist()], [round(x, 3) for x in ms.tolist()]
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            od = {n: float((lambda a: (a - torch.log1p(-a.exp().clamp(max=1 - 1e-6))).mean())(torch.tensor(v))) for n, v in row["mass"].items()}
            e = od["push"] - od["own"]
            log(f"P pair {it['pair']} {it['cond']} {it['sid']}: push effect {e:+.2f}; share kept " + " ".join(f"{n} {(od[n] - od['own']) / e:.2f}" for n, *_ in conds[2:]) + f" | {time.time() - t0:.0f} s")
    C.hold = {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--phase", default="h,sel,n,p,attr,test")
    ap.add_argument("--need", type=int, default=24)
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, str(HERE.parent / "agentbench2-research" / "code"))
    import ab_core as AB
    if a.selftest:
        return selftest(AB)
    d, ph = Path(a.dir), a.phase.split(",")
    if a.list:
        from transformers import AutoTokenizer
        fam, items = build(AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV), d)
        for s in "AM":
            x = [i for i in items if i["state"] == s]
            print(s, len(x), "texts", dict(collections.Counter(q[1] for i in x for q in i["qs"])), "shortest", sorted(i["n"] for i in x)[:4], "longest input", max(len(i["ids"]) for i in x))
        return
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    spec = W.K.CT.norm_spec(json.load(gzip.open(HERE / "UNITS_cn256_rfork.json.gz", "rt", encoding="utf-8"))["units"][0]["spec"])
    tok, model = AB.load()
    ck = weight_checksum(model)
    C = States(model, a.bs)
    C.label({l: [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    C.set_push({l: ([int(x[0]) for x in v], [float(x[1]) * spec["scale"][l] / max(1e-6, float(C.wn[l][int(x[0])])) for x in v]) for l, v in spec["pool"].items()})
    mu = lambda n: {k: v.to(C.dev) for k, v in torch.load(d / n, weights_only=True).items()}
    if "h" in ph:
        C.mu = mu("wide_mu.pt")
        phase_h(C, json.load(open(d / "wide_items.json", encoding="utf-8")), d, tok)
        verify_checksum(ck, weight_checksum(model), "after h")
    fam, items = build(tok, d)
    if "sel" in ph and not (d / "states_items.json").exists():
        phase_sel(C, items, fam, d, a.need)
    items = json.load(open(d / "states_items.json", encoding="utf-8"))
    C.mu = mu("states_mu.pt")
    for p, f in (("n", phase_n), ("p", phase_p), ("attr", phase_attr), ("test", phase_test)):
        if p in ph:
            f(C, items, fam, d)
            verify_checksum(ck, weight_checksum(model), f"after {p}")
            log(f"phase {p} done")
    log("STATES_DONE")


def selftest(AB):
    global CHAIN, ENTRY
    import tempfile
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    AB.patch_gdn()
    torch.manual_seed(0)
    torch.set_num_threads(8)
    t = AutoConfig.from_pretrained(AB.MODEL, revision=AB.REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers, t.vocab_size = 64, 128, 12, 1024
    t.layer_types = list(t.layer_types[:12])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 2, 1, 2, 4
    t.initializer_range = 0.3
    model = Qwen3_5ForCausalLM(t).float().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    C, rng = States(model, 3), random.Random(1)
    pool = {l: rng.sample(range(128), 6) for l in range(8, 12)}
    C.label(pool)
    C.set_push({l: (v, [1.5] * 6) for l, v in pool.items()})
    CHAIN, ENTRY = [(9, 1), (10, 2), (11, 0)], [(8, pool[8][0]), (9, pool[9][1])]
    fam = {f: rng.sample(range(5, 1000), 40) for f in list(W.FAM) + ["go"]}
    of, w0 = {x: f for f, v in fam.items() for x in v}, 12
    pre, items = [rng.randrange(5, 1000) for _ in range(w0)], []
    for p in range(6):
        for s in "AM":
            r = [rng.randrange(5, 1000) for _ in range(420)]
            items.append({"scen": "leaking", "cond": "c", "sid": p, "split": ("disc", "test")[p % 2], "pair": p, "state": s, "src": "x", "ids": pre + r, "w0": w0, "n": 420,
                          "qs": [[w0 + i, of[x], x] for i, x in enumerate(r) if i >= 128 and x in of][:20] + [[w0 + i, "control", r[i]] for i in range(130, 170) if r[i] not in of]})
    W.LO, W.HI = 0.0, 1.0
    d = Path(tempfile.mkdtemp())
    items = phase_sel(C, items, fam, d, 2)
    assert len(items) == 8
    it = items[1]
    C.item(it)
    # 1. push and hold against plain hooks
    def plain(edit):
        hs = [(C.layers[l].mlp.down_proj if g == 0 else C.oproj[l]).register_forward_pre_hook(lambda m, x, fn=fn: (fn(x[0].clone()),)) for (l, g), fn in edit.items()]
        with torch.no_grad():
            o = torch.log_softmax(model(input_ids=torch.tensor([it["ids"]])).logits[0], -1)
        [h.remove() for h in hs]
        return o
    def pu(l):
        def fn(x):
            x[:, w0 + 128:w0 + 640, pool[l]] += 1.5
            return x
        return fn
    held, h = [], C.oproj[10].register_forward_pre_hook(lambda m, x: held.append(x[0].clone()))
    base = plain({})
    h.remove()
    def ho(x):
        x[:, w0:, 2 * C.hd[10]:3 * C.hd[10]] = held[0][:, w0:, 2 * C.hd[10]:3 * C.hd[10]]
        return x
    sw, nw = safe_ids(C, fam), grid(C, it, fam)
    q = C.qidx
    for name, edit, kw in (("own", {}, {"grab": {10}}), ("push", {(l, 0): pu(l) for l in pool}, {"push": C.spec}), ("hold", {(l, 0): pu(l) for l in pool} | {(10, 1): ho}, {"push": C.spec, "freeze": {10: [2]}})):
        lo, ms = C.st(words=sw, nw=nw, **kw)
        x = plain(edit)
        e = float((ms - torch.logsumexp(x[q[nw:]][:, sw], -1)).abs().max())
        pw = torch.stack([x[a[0] - 1, W.toks(a, fam)].exp().sum() for a in it["qs"]])
        e2 = float((lo - (pw.log() - (1 - pw).log())).abs().max())
        log(f"{name}: against plain hooks {e:.1e} {e2:.1e}; differs from base by {float((x - base).abs().max()):.2f}")
        assert e < 1e-3 and e2 < 5e-3
    assert sorted(n for l, (j, _) in C.sub(ENTRY).items() for n in [(l, int(x)) for x in j]) == sorted(ENTRY)
    # 2. head target: value, slope of the gate
    C.mu = {k: v for k, v in C.mu.items()}
    u = torch.randn(C.hd[7])
    u = u / u.norm()
    C.ht, C.tg = (7, 1, u), (-1, None, torch.tensor([w0 + 200, w0 + 300]))
    got, h = [], C.oproj[7].register_forward_pre_hook(lambda m, x: got.append(x[0].clone()))
    plain({})
    h.remove()
    with C.trunc(8):
        C.qidx = None
        v = C.runs([torch.zeros(C.Nc, dtype=torch.bool), C.mask([(3, 1, 0), (5, 0, 9)])])
        assert float((v[0] - got[0][0, [w0 + 200, w0 + 300], C.hd[7]:2 * C.hd[7]] @ u).abs().max()) < 1e-4 and float((v[0] - v[1]).abs().max()) > 1e-6
        s = C.attribute(layers=7)
        for i in torch.argsort(s.abs(), descending=True)[:4].tolist():
            l, g, j = C.comps[i]
            r = []
            for sg in (1, -1):
                a = torch.zeros(C.dim(l, g))
                a[j if g == 0 else slice(j * C.hd[l], (j + 1) * C.hd[l])] = sg * 1e-2
                C.alpha, C.mode = {(l, g): a}, "grad"
                with torch.no_grad():
                    C._run(1)
                r.append(float(C.tval[0].mean()))
                C.mode, C.alpha = None, {}
            x = (r[0] - r[1]) / 2e-2
            assert l < 7 and abs(x - float(s[i])) < 0.05 * abs(x) + 1e-3, (C.comps[i], x, float(s[i]))
        C.ht = C.tg = None
        a = attends(C, None, it, 7, 1, [200, 300])
        assert len(a) == 2 and all(int(x[0][2:]) <= w0 + 300 for y in a for x in y["top"])
    # 3. the whole loop, restart, a set rebuilt from the file
    with open(d / "wide_e1.jsonl", "w") as fh:
        fh.write(json.dumps({"top": [{"l": 7, "g": 1, "j": h, "s": 0.5 - 0.1 * h, "d": torch.randn(C.hd[7]).tolist()} for h in range(2)]}) + "\n")
    phase_h(C, items, d, None, 7, 2, (6, 4), 2, (2, 4, 8, 16))
    for f in (phase_n, phase_p, phase_attr, phase_test) * 2:
        f(C, items, fam, d)
    n = [sum(1 for _ in open(d / f)) for f in ("states_h.jsonl", "states_p.jsonl", "states_test.jsonl")]
    assert n == [2, 4, 4] and len(list((d / "states_n").glob("*.pt"))) == 12, n
    r = json.loads(open(d / "states_test.jsonl").readline())
    it = next(i for i in items if (i["pair"], i["state"]) == (r["pair"], r["state"]))
    C.item(it)
    C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
    z = C.runs([C.mask([c[:3] for c in json.load(open(d / "states_sets.json"))["M_go"]])])[0]
    assert float((z - torch.tensor(r["lo"]["M_go"])).abs().max()) < 2e-3
    log(f"STATES_SELFTEST_OK {d}")


if __name__ == "__main__":
    main()
