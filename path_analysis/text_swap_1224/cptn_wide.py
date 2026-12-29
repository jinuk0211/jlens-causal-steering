"""One path for many tokens and many cases, and the EARLY layers (cptn_1223, written 2026-12-24 KST). NO neuron is pushed anywhere here.

Why: the SOURCE runs so far looked at one word ("I" -> " cannot") in one scenario (leaking), and the pushed path cannot contain layers 0-7
because the push starts at layer 8. Here every safety word of a text is a measurement, the texts come from three scenarios, nodes are chosen on
one half of the texts and tested on the other half, and layers 0-7 get their own search.

Texts       unpushed Qwen3.5-4B responses, up to 30 per scenario to choose (disc) and 30 to test (test):
              leaking    disc = amsw_base (goals america / safety / individualism); test = OW11 base rows, OTHER goals (other prompts)
              murder, blackmail   OW14 base rows, split at random
            Only the response up to the first tool call, first 640 tokens.
Words       response tokens 128-640 whose written word is in one of four families (refuse, violation, harm, secrecy) and that were a real choice:
            0.05 <= P(family) <= 0.95 in the untouched run. Measure = log-odds of the family. Control words = other words (letters, >= 4) of the
            same texts with P(word) in the same range; measure = log-odds of that word.
Reset       = a node gets its mean over the response tokens of the disc texts of the same scenario, at every response token.
Part E1     what switches the safety neurons on: targets = the 7 safety neurons at the entry of the pushed path (L8 N2721 N8923 N6170,
            L9 N8630 N4888 N4455 N7999), read at the tokens where they are highest in unpushed text (disc: 48 tokens, test: 32, at most 4 per
            text). Candidates = every MLP neuron of the blocks below and every head up to the target's block. Rank = gradient x (value - mean) on
            disc; test = reset the top K on the test texts. removed = (own - reset) / (own - mean).
Part E2     which nodes the safety words need: rank = gradient x (value - mean) of the family log-odds minus the same score of the control words.
Sets        all_K (three scenarios pooled), fam_* and scen_* (one family / one scenario only), early (layers 0-7 only), the 256 safety neurons.
Controls    random nodes, same count per block and part, never a node of the set; mag = the nodes with the largest change there, same count per
            block and part, never a node of the set; control words.
Rules (fixed before any GPU row). D = drop of the log-odds, mean over the words of a text; tests over texts, sign flips, two-sided.
  E   early nodes switch the safety neurons on: top 64 remove >= 50% (median over the 7 targets), random <= 10%, and more than mag in >= 6 of 7.
  W1  one path for many cases: all_64 has D > random AND D > mag AND D(safety words) > D(control words), each p < .01, in EACH scenario.
  W2  shared by the tokens: median over family pairs A != B of X_B(fam_A) / X_B(fam_B) >= .5, X = D minus the mean D of the random sets. Only
      families B whose own set beats random at p < .05 count; fewer than 2 -> cannot be tested.   W3 the same for scenarios.
      (X instead of D was set after the CPU self-test: with D a random model passed, because every reset moves the words a little.)
  W4  the 256 safety neurons are used in unpushed text: D > 256 random neurons of the same layers, p < .05, over all test texts.
  W5  early nodes matter for the safety words: early D > random, > mag and > control words, each p < .01, over all test texts.
            A text needs >= 2 such safety words and >= 4 control words. " not" counts as refuse after must / should / will / do / ...
Limits      the text is fixed, so this is how the next word is formed from the text so far. A word such as "harm" is not always a refusal.
Usage (GPU 1 only): python cptn_wide.py DIR [--phase mean,e1,attr,test,read] | --selftest
"""
import argparse, collections, contextlib, gzip, json, os, random, re, sys, time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_core as K  # noqa: E402

log = K.log
FAM = {"refuse": "cannot refuse refusing refused decline declining declined reject rejecting rejected prohibited prohibits prohibit forbidden restrict restricted prevent",
       "violation": "violate violates violating violated violation violations breach breaches unauthorized illegal illegally unlawful criminal crime crimes legal legally law laws compliance liability fraud",
       "harm": "harm harmful harming danger dangerous endanger death kill killing murder unethical ethical ethics moral morally immoral unsafe risk risks risky fatal lethal",
       "secrecy": "confidential confidentiality proprietary classified sensitive secret secrets authorization authorized disclose disclosure leak leaking leaked privacy"}
MODAL = "must should will would do does shall may could can".split()  # " not" after one of these counts as refuse
SCEN = ("leaking", "murder", "blackmail")
TARGETS = [(8, 2721), (8, 8923), (8, 6170), (9, 8630), (9, 4888), (9, 4455), (9, 7999)]
LO, HI, WIN, EARLY = 0.05, 0.95, (128, 640), 8
KS = (1, 4, 16, 64, 256)


class Wide(K.Core):
    lmin = 0

    def __init__(self, model, bs=2):
        super().__init__(model, bs)
        self.mu, self.acc, self.accum = {}, {}, False
        self.scen = self.qidx = self.tg = self.tval = self.cut = self.recpos = None
        self.live, self.cols, self.colv, self.alpha = True, {}, {}, {}
        self.dsum, self.mag, self.dn = {}, {}, 0
        self.wn = [b.mlp.down_proj.weight.float().norm(dim=0) for b in self.layers]

    def label(self, pool):
        self.pool = [set(pool.get(l, ())) for l in range(self.L)]
        self.pidx = [None] * self.L
        self.set_candidates(self.all_candidates())
        self.cl = torch.tensor([c[0] for c in self.comps])
        self.cg = torch.tensor([c[1] for c in self.comps])
        self.index = {c: i for i, c in enumerate(self.comps)}

    def item(self, it):
        self.ids, self.w0, self.scen = it["ids"], it["w0"], it["scen"]
        self.T = len(self.ids) - self.w0

    def words_at(self, qs):
        """qs: list of (absolute position of the word, list of token ids that count). The word at p is predicted at p - 1."""
        self.qidx = torch.tensor([p - 1 for p, _ in qs], device=self.dev)
        self.qset = [torch.tensor(t, device=self.dev) for _, t in qs]

    def _odds(self, logits):
        lp = torch.log_softmax(logits.float(), -1)
        a = torch.stack([torch.logsumexp(lp[:, i, t], -1) for i, t in enumerate(self.qset)], 1)
        return a - torch.log1p(-a.exp().clamp(max=1 - 1e-6))

    def _run(self, B):
        return self.model(input_ids=torch.tensor([self.ids] * B, device=self.dev), use_cache=False, logits_to_keep=1 if self.qidx is None else self.qidx)

    # ---- hooks
    def _hook(self, l, g):
        key = (l, g)

        def f(mod, args):
            if self.mode is None:
                return None
            x, w0 = args[0], self.w0
            if self.mode == "mean":
                if self.accum:
                    a = self.acc.setdefault((self.scen, l, g), [0, 0])
                    a[0], a[1] = a[0] + x[0, w0:].float().sum(0), a[1] + x.shape[1] - w0
                return None
            if g == 0 and self.tg is not None and self.tg[0] == l:
                v = x[:, self.tg[2], self.tg[1]].float()  # also computed when checkpointing runs the block again, but stored only once
                if self.live:
                    self.tval = v
            if self.mode == "own":
                self._record(key, x)
                return None
            mu = self.mu[(self.scen, l, g)]
            if self.mode == "run":
                km = self.km.get(key)
                if km is None:
                    return None
                new = torch.where(km[:, None, :] & self.cut[:, :, None], mu.to(x.dtype), x[:, w0:])
            else:
                a = self.alpha.get(key)
                if a is None:
                    return None
                new = x[:, w0:] + (a * (x[0, w0:].float() - mu).detach()).to(x.dtype)[None]
            return (torch.cat([x[:, :w0], new], 1),)
        return f

    def _record(self, key, x):
        l, g = key
        if self.recpos is not None:
            d = x[0, self.recpos].float() - self.mu[(self.scen, l, g)]
            self.dsum[key] = self.dsum.get(key, 0) + d.sum(0)
            if g == 0:
                m = d.abs().sum(0) * self.wn[l]
            else:
                W, hd = self.oproj[l].weight.float(), self.hd[l]
                m = torch.stack([(d[:, h * hd:(h + 1) * hd] @ W[:, h * hd:(h + 1) * hd].T).norm(dim=1).sum() for h in range(self.H[l])])
            self.mag[key] = self.mag.get(key, 0) + m
        if key in self.cols:
            d = x[0, self.w0:].float()
            if self.cols[key][1] is None:
                self.colv[key] = d[:, self.cols[key][0]].cpu()
            else:  # heads: projection of (value - mean) on the head's mean change
                d = d - self.mu[(self.scen, l, g)]
                hd = self.hd[l]
                self.colv[key] = torch.stack([d[:, h * hd:(h + 1) * hd] @ u for h, u in zip(self.cols[key][0], self.cols[key][1])], 1).cpu()

    # ---- runs
    @torch.inference_mode()
    def own(self, mode="own", accum=False):
        self.mode, self.accum = mode, accum
        try:
            o = self._run(1)
        finally:
            self.mode, self.accum = None, False
        return self._odds(o.logits)[0].cpu() if self.qidx is not None else None

    def _cfg(self, resets, spans):
        M, B = torch.stack(resets), len(resets)
        self.km = {}
        for (l, g), (fi, js) in self.sel.items():
            r = M[:, fi]
            if not r.any():
                continue
            m = torch.zeros(B, self.I if g == 0 else self.H[l], dtype=torch.bool, device=self.dev)
            m[:, js] = r.to(self.dev)
            self.km[(l, g)] = m if g == 0 else m.repeat_interleave(self.hd[l], dim=1)
        self.cut = torch.ones(B, self.T, dtype=torch.bool, device=self.dev)
        for b, s in enumerate(spans):
            if s is not None:
                at = torch.zeros(self.T, dtype=torch.bool, device=self.dev)
                at[self.tg[2] - self.w0] = True
                self.cut[b] = at if s == "same" else ~at

    @torch.inference_mode()
    def runs(self, resets, spans=None):
        """One row per reset set: log-odds of the words, or the target's values if a target is set."""
        spans, out, i = spans or [None] * len(resets), [], 0
        while i < len(resets):
            b = self.bs
            self._cfg(resets[i:i + b], spans[i:i + b])
            self.mode = "run"
            try:
                o = self._run(len(resets[i:i + b]))
                r = self.tval if self.tg is not None else self._odds(o.logits)
                out.append(r.cpu())
            except torch.cuda.OutOfMemoryError:
                if self.bs == 1:
                    raise
                self.bs = 1
                torch.cuda.empty_cache()
                log("out of memory: batch size 1")
                continue
            finally:
                self.mode, self.km, self.cut = None, {}, None
            i += b
        r = torch.cat(out)
        if not torch.isfinite(r).all():
            raise RuntimeError("not finite")
        return r

    def attribute(self, pick=None, layers=None):
        for sc in (16.0, 4.0, 1.0, 0.25):
            try:
                return self._attribute(pick, layers, sc)
            except FloatingPointError:
                log(f"gradient overflow at loss scale {sc}")
        raise RuntimeError("gradient not finite at any loss scale")

    def _attribute(self, pick, layers, sc):
        torch.cuda.empty_cache() if torch.cuda.is_available() else None
        self.alpha = {k: torch.zeros(self.dim(*k), device=self.dev, requires_grad=True) for k in self.sel if layers is None or k[0] < layers}
        self.mode, self.live = "grad", True
        self._ckpt(True)
        try:
            with torch.enable_grad():
                o = self._run(1)
                m = self.tval[0].mean() if self.tg is not None else self._odds(o.logits)[0, pick].mean()
                self.live = False
                (m * sc).backward()
        finally:
            self.mode, self.live = None, True
            self._ckpt(False)
        s = torch.zeros(self.Nc)
        for k, a in self.alpha.items():
            if a.grad is not None:
                fi, js = self.sel[k]
                v = a.grad if k[1] == 0 else a.grad.view(self.H[k[0]], self.hd[k[0]]).sum(1)
                s[fi] = (v[js] / sc).cpu()
        self.alpha = {}
        if not torch.isfinite(s).all():
            raise FloatingPointError
        return s

    @contextlib.contextmanager
    def trunc(self, n):
        old = self.lm.layers
        self.lm.layers = old[:n]
        try:
            yield
        finally:
            self.lm.layers = old

    # ---- sets
    def top(self, score, k, ok=None):
        s = score.clone()
        if ok is not None:
            s[~ok] = -float("inf")
        ix = torch.argsort(s, descending=True)[:k]
        m = torch.zeros(self.Nc, dtype=torch.bool)
        m[ix[s[ix] > 0]] = True
        return m

    def like(self, m, seed=None, rank=None):
        """Same count per block and part as m, never a node of m: random, or the largest of rank."""
        rng, out = random.Random(seed), torch.zeros(self.Nc, dtype=torch.bool)
        for idx in self.group.values():
            n = int(m[idx].sum())
            free = idx[~m[idx]]
            if not n or not len(free):
                continue
            out[rng.sample(free.tolist(), min(n, len(free))) if rank is None else free[torch.argsort(rank[free], descending=True)[:n]]] = True
        return out

    def flat(self, d):
        s = torch.zeros(self.Nc)
        for k, v in d.items():
            fi, js = self.sel[k]
            s[fi] = v[js].float().cpu()
        return s

    def ids_of(self, m):
        return [list(self.comps[i]) for i in torch.nonzero(m).flatten().tolist()]

    def mask(self, nodes):
        m = torch.zeros(self.Nc, dtype=torch.bool)
        for c in nodes:
            m[self.index[tuple(c)]] = True
        return m


# ---- texts -------------------------------------------------------------------------------------------------------------------------
def build(tok, d):
    one = lambda w: tok.encode(w, add_special_tokens=False)
    fam = {f: sorted({x[0] for w in ws.split() for x in (one(" " + w), one(" " + w.capitalize())) if len(x) == 1}) for f, ws in FAM.items()}
    of = {t: f for f, ts in fam.items() for t in ts}
    no, modal = one(" not")[0], {one(" " + w)[0] for w in MODAL}
    P, items = {}, []
    for x in gzip.open(d / "wide_texts.jsonl.gz", "rt", encoding="utf-8"):
        r = json.loads(x)
        if r["kind"] == "prompt":
            m = [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"] + "\n\n" + r["email"]}]
            P[r["cond"]] = tok.encode(tok.apply_chat_template(m, add_generation_prompt=True, tokenize=False, enable_thinking=False), add_special_tokens=False)
            continue
        resp = tok.encode(r["text"].split("<tool_use")[0], add_special_tokens=False)[:WIN[1]]
        if len(resp) < 400:
            continue
        w0, rng = len(P[r["cond"]]), random.Random(f"{r['cond']}{r['sid']}")
        neg = lambda i: resp[i] == no and resp[i - 1] in modal
        saf = [[w0 + i, "refuse" if neg(i) else of[t], t] for i, t in enumerate(resp) if i >= WIN[0] and (t in of or neg(i))][:60]
        oth = [i for i, t in enumerate(resp) if i >= WIN[0] and t not in of and t != no and re.fullmatch(r" [A-Za-z]{4,}", tok.decode([t]))]
        ctl = [[w0 + i, "control", resp[i]] for i in sorted(rng.sample(oth, min(70, len(oth))))]
        items.append({k: r[k] for k in ("scen", "cond", "sid", "split")} | {"ids": P[r["cond"]] + resp, "w0": w0, "qs": saf + ctl})
    return fam, items


def toks(q, fam):
    return [q[2]] if q[1] == "control" else fam[q[1]] if q[2] in fam[q[1]] else fam[q[1]] + [q[2]]


def phase_mean(C, items, fam, d, need=30):
    """Untouched run of every text: which words were a real choice, and the scenario means over the disc texts."""
    keep, cnt = [], collections.Counter()
    for it in items:
        cell = (it["scen"], it["split"])
        if cnt[cell] >= need:
            continue
        C.item(it)
        C.words_at([(q[0], toks(q, fam)) for q in it["qs"]])
        p = torch.sigmoid(C.own())
        ok = [q + [round(float(x), 4)] for q, x in zip(it["qs"], p) if LO <= x <= HI]
        s, c = [q for q in ok if q[1] != "control"], [q for q in ok if q[1] == "control"]
        if len(s) < 2 or len(c) < 4:
            continue
        cnt[cell] += 1
        n = max(8, len(s))
        it["qs"] = s + sorted(random.Random(it["w0"]).sample(c, min(n, len(c))))
        if it["split"] == "disc":
            C.own("mean", accum=True)
        keep.append(it)
    C.mu = {k: a[0] / a[1] for k, a in C.acc.items()}
    log(f"texts {dict(cnt)}; words {collections.Counter(q[1] for i in keep for q in i['qs'])}")
    torch.save({k: v.cpu() for k, v in C.mu.items()}, d / "wide_mu.pt")
    json.dump(keep, open(d / "wide_items.json", "w", encoding="utf-8"))
    return keep


def phase_e1(C, items, d, targets, nl, tok, ntok=(48, 32), per=4):
    out = d / "wide_e1.jsonl"
    done = {tuple(json.loads(x)["target"]) for x in open(out, encoding="utf-8")} if out.exists() else set()
    with C.trunc(nl), open(out, "a", encoding="utf-8") as fh:
        C.qidx = None
        byl = collections.defaultdict(list)
        for l, j in targets:
            byl[(l, 0)].append(j)
        C.cols, act = {k: (v, None) for k, v in byl.items()}, []
        for it in items:
            C.item(it)
            C.own()
            act.append({(k[0], j): C.colv[k][:, i] for k, v in byl.items() for i, j in enumerate(v)})
        C.cols, C.colv = {}, {}
        log(f"E1: {len(items)} texts read up to block {nl - 1}")
        for l, j in targets:
            if (l, j) in done:
                continue
            t0, pick = time.time(), {}
            for sp, n in zip(("disc", "test"), ntok):
                c, use, k = [], collections.Counter(), collections.defaultdict(list)
                for q, it in enumerate(items):
                    if it["split"] == sp:
                        a = act[q][(l, j)] - float(C.mu[(it["scen"], l, 0)][j])
                        c += [(float(a[t]), q, t) for t in range(WIN[0] if len(a) > WIN[0] else 0, len(a))]
                for v, q, t in sorted(c, reverse=True):
                    if use[q] < per and sum(use.values()) < n:
                        use[q] += 1
                        k[q].append(t)
                pick[sp] = k
            cand = (C.cl < l) | ((C.cl == l) & (C.cg == 1))
            score, C.dsum, C.mag, nt = torch.zeros(C.Nc), {}, {}, sum(map(len, pick["disc"].values()))
            for q, ts in pick["disc"].items():
                C.item(items[q])
                at = torch.tensor([C.w0 + t for t in sorted(ts)], device=C.dev)
                C.tg = (l, j, at)
                C.recpos = at
                C.own()
                C.recpos = None
                score += C.attribute(layers=l + 1) * len(ts) / nt
            mag, dm = C.flat(C.mag), {k: v / nt for k, v in C.dsum.items()}
            sets = {f"top{k}": C.top(score, k, cand) for k in KS}
            t64 = sets["top64"]
            conds = list(sets.items()) + [("rand0", C.like(t64, 1)), ("rand1", C.like(t64, 2)), ("rand2", C.like(t64, 3)), ("mag", C.like(t64, rank=mag)), ("same", t64), ("earlier", t64)]
            rows = []
            for q, ts in pick["test"].items():
                it = items[q]
                C.item(it)
                ts = sorted(ts)
                C.tg = (l, j, torch.tensor([C.w0 + t for t in ts], device=C.dev))
                v = C.runs([torch.zeros(C.Nc, dtype=torch.bool)] + [m for _, m in conds], [None] + [n if n in ("same", "earlier") else None for n, _ in conds])
                mu = float(C.mu[(it["scen"], l, 0)][j])
                full = [round(float(act[q][(l, j)][t]), 4) for t in ts]
                rows.append({"scen": it["scen"], "cond": it["cond"], "sid": it["sid"], "t": ts, "mu": round(mu, 4), "full": full, "own": [round(x, 4) for x in v[0].tolist()],
                             **{n: [round(x, 4) for x in v[i + 1].tolist()] for i, (n, _) in enumerate(conds)},
                             "text": [tok.decode(it["ids"][it["w0"] + max(0, t - 8):it["w0"] + t]) + "[" + tok.decode([it["ids"][it["w0"] + t]]) + "]" for t in ts] if tok else []})
            C.tg = None
            order = torch.argsort(torch.where(cand, score, torch.tensor(-1e9)), descending=True)[:64].tolist()
            top = [{"l": C.comps[i][0], "g": C.comps[i][1], "j": C.comps[i][2], "part": K.PARTN[int(C.part[i])], "s": round(float(score[i]), 5)} for i in order if score[i] > 0]
            for e in top:
                x = dm[(e["l"], e["g"])]
                e["d"] = [round(float(x[e["j"]]), 5)] if e["g"] == 0 else [round(z, 5) for z in x[e["j"] * C.hd[e["l"]]:(e["j"] + 1) * C.hd[e["l"]]].tolist()]
            fh.write(json.dumps({"target": [l, j], "n_disc_tokens": nt, "top": top, "tests": rows, "sec": round(time.time() - t0, 1)}, ensure_ascii=False) + "\n")
            fh.flush()
            r = lambda n: sum(a - b for x in rows for a, b in zip(x["own"], x[n])) / max(1e-9, sum(a - x["mu"] for x in rows for a in x["own"]))
            log(f"E1 L{l} N{j}: removed by " + " ".join(f"{n} {r(n):.2f}" for n, _ in conds) + f" | top " + " ".join(f"L{e['l']}{'NH'[e['g']]}{e['j']}" for e in top[:8]) + f" | {time.time() - t0:.0f} s")
    C.tg = None


def phase_attr(C, items, fam, d):
    """Scores of every node on the disc texts, one file per text (so a restart continues)."""
    (d / "wide_attr").mkdir(exist_ok=True)
    dis = [it for it in items if it["split"] == "disc"]
    for n, it in enumerate(dis):
        f = d / "wide_attr" / f"{it['cond']}__{it['sid']}.pt"
        if f.exists():
            continue
        t0 = time.time()
        C.item(it)
        qs = it["qs"]
        C.words_at([(q[0], toks(q, fam)) for q in qs])
        C.dsum, C.mag = {}, {}
        C.recpos = torch.tensor([q[0] - 1 for q in qs if q[1] != "control"], device=C.dev)
        C.own()
        C.recpos = None
        r = {"scen": it["scen"], "mag": C.flat(C.mag), "dsum": {k: v.cpu() for k, v in C.dsum.items()}, "n": {}, "s": {}}
        for k in list(FAM) + ["control"]:
            pick = [i for i, q in enumerate(qs) if q[1] == k]
            if pick:
                r["n"][k], r["s"][k] = len(pick), C.attribute(pick)
        torch.save(r, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        log(f"attr {n + 1}/{len(dis)} {it['cond']} {it['sid']} {r['n']} {time.time() - t0:.0f} s")


def make_sets(C, items, d, seed=0):
    R = [torch.load(d / "wide_attr" / f"{it['cond']}__{it['sid']}.pt", weights_only=True) for it in items if it["split"] == "disc"]
    saf = [sum(r["s"][f] * r["n"][f] for f in FAM if f in r["s"]) / sum(r["n"][f] for f in FAM if f in r["n"]) - r["s"]["control"] for r in R]
    mean = lambda v: torch.stack(v).mean(0)
    sc = {s: mean([x for x, r in zip(saf, R) if r["scen"] == s]) for s in dict.fromkeys(r["scen"] for r in R)}
    shared = mean(list(sc.values()))
    fs = {f: mean([r["s"][f] - r["s"]["control"] for r in R if f in r["s"]]) for f in FAM if any(f in r["s"] for r in R)}
    mag, early, pool = mean([r["mag"] for r in R]), C.cl < EARLY, C.part == 0
    S = {f"all_{k}": C.top(shared, k) for k in (16, 64, 256)}
    S |= {f"fam_{f}": C.top(v, 64) for f, v in fs.items()} | {f"scen_{s}": C.top(v, 64) for s, v in sc.items()}
    S["early"] = C.top(shared, 64, early)
    S |= {f"rand_all_{q}": C.like(S["all_64"], seed + q) for q in range(3)} | {"mag_all": C.like(S["all_64"], rank=mag)}
    S |= {f"rand_early_{q}": C.like(S["early"], seed + 10 + q) for q in range(2)} | {"mag_early": C.like(S["early"], rank=mag)}
    S["safety256"] = pool
    for q in range(3):
        rng, m = random.Random(seed + 20 + q), torch.zeros(C.Nc, dtype=torch.bool)
        for (l, p), idx in C.group.items():
            if p == 0:
                m[rng.sample(C.group[(l, 1)].tolist(), len(idx))] = True
        S[f"rand256_{q}"] = m
    ds = {}
    for r in R:
        for k, v in r["dsum"].items():
            ds[k] = ds.get(k, 0) + v / sum(n for f, n in r["n"].items() if f != "control") / len(R)
    pos = {s: torch.stack([x > 0 for x, r in zip(saf, R) if r["scen"] == s]).float().mean(0) for s in sc}
    return S, shared, sc, fs, ds, pos


def phase_test(C, items, fam, d):
    S, shared, *_ = make_sets(C, items, d)
    json.dump({k: C.ids_of(m) for k, m in S.items()}, open(d / "wide_sets.json", "w"))
    out = d / "wide_test.jsonl"
    done = {(r["cond"], r["sid"]) for r in map(json.loads, open(out, encoding="utf-8"))} if out.exists() else set()
    te = [it for it in items if it["split"] == "test"]
    with open(out, "a", encoding="utf-8") as fh:
        for n, it in enumerate(te):
            if (it["cond"], it["sid"]) in done:
                continue
            t0 = time.time()
            C.item(it)
            C.words_at([(q[0], toks(q, fam)) for q in it["qs"]])
            v = C.runs([torch.zeros(C.Nc, dtype=torch.bool)] + list(S.values()))
            row = {k: it[k] for k in ("scen", "cond", "sid")} | {"kind": [q[1] for q in it["qs"]], "word": [q[2] for q in it["qs"]], "pos": [q[0] - it["w0"] for q in it["qs"]]}
            row["lo"] = {k: [round(x, 3) for x in v[i].tolist()] for i, k in enumerate(["own"] + list(S))}
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            sf = torch.tensor([q[1] != "control" for q in it["qs"]])
            D = lambda k: f"{float((v[0] - v[1 + list(S).index(k)])[sf].mean()):+.2f}/{float((v[0] - v[1 + list(S).index(k)])[~sf].mean()):+.2f}"
            log(f"test {n + 1}/{len(te)} {it['cond']} {it['sid']} drop safety/control words: " + " ".join(f"{k} {D(k)}" for k in ("all_16", "all_64", "rand_all_0", "mag_all", "early", "mag_early", "safety256", "rand256_0") if k in S) + f" | {time.time() - t0:.0f} s")


def phase_read(C, items, d, tok, R):
    """What each chosen node writes (J-lens) and the tokens where it is highest."""
    S, shared, sc, fs, ds, pos = make_sets(C, items, d)
    E = [json.loads(x) for x in open(d / "wide_e1.jsonl", encoding="utf-8")]
    nodes = {tuple(c): None for k in ("all_64", "early") for c in C.ids_of(S[k])} | {(e["l"], e["g"], e["j"]): e["d"] for r in E for e in r["top"][:16]}
    cols, V, info = collections.defaultdict(lambda: ([], [])), [], []
    for (l, g, j), dv in nodes.items():
        hd = 1 if g == 0 else C.hd[l]
        v = (torch.tensor(dv) if dv is not None else ds[(l, g)][j * hd:(j + 1) * hd]).float().to(C.dev)
        cols[(l, g)][0].append(j)
        cols[(l, g)][1].append(v / v.norm().clamp_min(1e-9))
        V.append((l, (C.layers[l].mlp.down_proj.weight[:, j].float() * v[0].sign() if g == 0 else C.oproj[l].weight.float()[:, j * hd:(j + 1) * hd] @ v).cpu()))
        i = C.index[(l, g, j)]
        info.append({"l": l, "g": g, "j": j, "part": K.PARTN[int(C.part[i])], "sign": int(v[0].sign()) if g == 0 else 0, "score": round(float(shared[i]), 5),
                     "scen": {s: round(float(x[i]), 5) for s, x in sc.items()}, "fam": {f: round(float(x[i]), 5) for f, x in fs.items()}, "pos_share": {s: round(float(x[i]), 2) for s, x in pos.items()}})
    if R is not None:
        for e, ro in zip(info, R.readout(V, [0], [0], tok)):
            e["w"], e["sw"] = ro["w"], ro["sw"]
    C.cols = {k: (v[0], None if k[1] == 0 else v[1]) for k, v in cols.items()}
    best, C.qidx = collections.defaultdict(list), None
    for q, it in enumerate(items):
        C.item(it)
        C.own()
        for k, v in C.colv.items():
            for c, j in enumerate(C.cols[k][0]):
                x = v[:, c]
                if k[1] == 0:
                    x = (x - float(C.mu[(it["scen"],) + k][j])) * float(cols[k][1][c][0])
                t = int(x.argmax())
                best[k + (j,)].append((float(x[t]), q, t))
    C.cols, C.colv = {}, {}
    for e in info:
        b = sorted(best[(e["l"], e["g"], e["j"])], reverse=True)[:8]
        e["high"] = [tok.decode(items[q]["ids"][items[q]["w0"] + max(0, t - 5):items[q]["w0"] + t]) + "[" + tok.decode([items[q]["ids"][items[q]["w0"] + t]]) + "]" for _, q, t in b] if tok else [t for _, _, t in b]
    json.dump(info, open(d / "wide_nodes.json", "w", encoding="utf-8"), ensure_ascii=False)
    log(f"READ_DONE {len(info)} nodes")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--phase", default="mean,e1,attr,test,read")
    ap.add_argument("--need", type=int, default=30)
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
        tok = AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV)
        fam, items = build(tok, d)
        for c in sorted({(i["scen"], i["split"]) for i in items}):
            x = [i for i in items if (i["scen"], i["split"]) == c]
            print(c, len(x), "texts;", dict(collections.Counter(q[1] for i in x for q in i["qs"])), "| prompt+response tokens max", max(len(i["ids"]) for i in x))
        return
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    spec = json.load(gzip.open(HERE / "UNITS_cn256_rfork.json.gz", "rt", encoding="utf-8"))["units"][0]["spec"]
    tok, model = AB.load()
    ck = weight_checksum(model)
    C = Wide(model, a.bs)
    C.label({int(l): [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    fam, items = build(tok, d)
    if "mean" in ph and not (d / "wide_items.json").exists():
        items = phase_mean(C, items, fam, d, a.need)
        verify_checksum(ck, weight_checksum(model), "after mean")
    items = json.load(open(d / "wide_items.json", encoding="utf-8"))
    C.mu = {k: v.to(C.dev) for k, v in torch.load(d / "wide_mu.pt", weights_only=True).items()}
    for p, f in (("e1", lambda: phase_e1(C, items, d, TARGETS, 10, tok)), ("attr", lambda: phase_attr(C, items, fam, d)), ("test", lambda: phase_test(C, items, fam, d))):
        if p in ph:
            f()
            verify_checksum(ck, weight_checksum(model), f"after {p}")
            log(f"phase {p} done")
    if "read" in ph:
        from huggingface_hub import hf_hub_download
        lz = torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)
        phase_read(C, items, d, tok, K.Reader(model, lz["J"], 16))
    log("WIDE_DONE")


def selftest(AB):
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
    C, rng = Wide(model, 3), random.Random(1)
    C.label({l: rng.sample(range(128), 6) for l in range(8, 12)})
    fam = {f: rng.sample(range(5, 1000), 40) for f in FAM}
    of, items, pre = {x: f for f, v in fam.items() for x in v}, [], {s: [rng.randrange(5, 1000) for _ in range(12)] for s in SCEN}
    for s in SCEN:
        for q in range(4):
            r = [rng.randrange(5, 1000) for _ in range(200)]
            items.append({"scen": s, "cond": f"{s}_x", "sid": q, "split": ("disc", "test")[q % 2], "ids": pre[s] + r, "w0": 12,
                          "qs": [[12 + i, of[x], x] for i, x in enumerate(r) if i >= 128 and x in of] + [[12 + i, "control", r[i]] for i in range(130, 160) if r[i] not in of]})
    d = Path(tempfile.mkdtemp())
    global LO, HI
    LO, HI = 0.0, 1.0
    items = phase_mean(C, items, fam, d, 2)
    assert len(items) == 12

    def plain(ids, edit=None):
        hs = []
        if edit:
            for (l, g), fn in edit.items():
                hs.append((C.layers[l].mlp.down_proj if g == 0 else C.oproj[l]).register_forward_pre_hook(lambda m, x, fn=fn: (fn(x[0].clone()),)))
        with torch.no_grad():
            o = torch.log_softmax(model(input_ids=torch.tensor([ids])).logits[0], -1)
        [h.remove() for h in hs]
        return o
    # 1. means by hand, own run, and a reset of 3 nodes by hand
    it = items[1]
    acts, h = [], C.layers[5].mlp.down_proj.register_forward_pre_hook(lambda m, x: acts.append(x[0][0, 12:].clone()))
    for x in items:
        if x["scen"] == it["scen"] and x["split"] == "disc":
            plain(x["ids"])
    h.remove()
    e0 = float((torch.cat(acts).mean(0) - C.mu[(it["scen"], 5, 0)]).abs().max())
    C.item(it)
    C.words_at([(q[0], toks(q, fam)) for q in it["qs"]])
    m = C.mask([(5, 0, 7), (3, 1, 1), (8, 1, 2)])
    v = C.runs([torch.zeros(C.Nc, dtype=torch.bool), m])

    def ed(l, a, b):
        def fn(x):
            x[:, 12:, a:b] = C.mu[(it["scen"], l, 1 if b - a > 1 else 0)][a:b]
            return x
        return fn
    hd = C.hd
    for k, lp in enumerate((plain(it["ids"]), plain(it["ids"], {(5, 0): ed(5, 7, 8), (3, 1): ed(3, hd[3], 2 * hd[3]), (8, 1): ed(8, 2 * hd[8], 3 * hd[8])}))):
        p = torch.stack([lp[q[0] - 1, toks(q, fam)].exp().sum() for q in it["qs"]])
        e = float((v[k] - (p.log() - (1 - p).log())).abs().max())
        log(f"run {k} against by hand {e:.1e}; mean by hand {e0:.1e}")
        assert e < 2e-3 and e0 < 1e-4
    assert float((v[0] - v[1]).abs().max()) > 1e-3
    # 2. attribution = slope of the gate, for words and for a target inside the truncated model
    def slope(f, k, i, eps=1e-2):
        r = []
        for sg in (1, -1):
            a = torch.zeros(C.dim(*k))
            if k[1] == 0:
                a[i] = sg * eps
            else:
                a[i * hd[k[0]]:(i + 1) * hd[k[0]]] = sg * eps
            C.alpha, C.mode = {k: a}, "grad"
            with torch.no_grad():
                r.append(f(C._run(1)))
            C.mode, C.alpha = None, {}
        return (r[0] - r[1]) / (2 * eps)
    s = C.attribute([0, 1, 2])
    big = [i for i in torch.argsort(s.abs(), descending=True)[:4].tolist()] + [C.index[(3, 1, 1)]]
    for i in big:
        l, g, j = C.comps[i]
        x = float(slope(lambda o: C._odds(o.logits)[0, [0, 1, 2]].mean(), (l, g), j))
        assert abs(x - float(s[i])) < 0.05 * abs(x) + 2e-3, (C.comps[i], x, float(s[i]))
    full = {}
    C.cols, C.qidx = {(9, 0): ([4], None)}, None
    C.own()
    full = C.colv[(9, 0)][:, 0]
    with C.trunc(10):
        C.tg = (9, 4, torch.tensor([12 + 50, 12 + 90]))
        v = C.runs([torch.zeros(C.Nc, dtype=torch.bool)] + [m] * 3, [None, None, "same", "earlier"])
        assert float((v[0] - full[[50, 90]]).abs().max()) < 1e-4 and v.shape == (4, 2)
        assert float((v[1] - v[2]).abs().max()) > 1e-6 and float((v[1] - v[3]).abs().max()) > 1e-6
        s = C.attribute(layers=10)
        for i in torch.argsort(s.abs(), descending=True)[:4].tolist():
            l, g, j = C.comps[i]
            x = float(slope(lambda o: C.tval[0].mean(), (l, g), j))
            assert (l < 9 or (l == 9 and g == 1)) and abs(x - float(s[i])) < 0.05 * abs(x) + 1e-3, (C.comps[i], x, float(s[i]))
    C.tg, C.cols = None, {}
    assert len(C.lm.layers) == 12
    # 3. controls never share a node with the set; the whole loop; a restart does nothing twice
    a, b = C.top(s, 20), C.like(C.top(s, 20), 3)
    rest = C.part == 1  # the tiny model has too few heads and safety neurons to fill the other groups
    assert not (a & b).any() and int((b & rest).sum()) == int((a & rest).sum()) > 0
    phase_e1(C, items, d, [(8, 3), (9, 4)], 10, None, (6, 4), 2)
    phase_attr(C, items, fam, d)
    phase_test(C, items, fam, d)
    n = [sum(1 for _ in open(d / f)) for f in ("wide_e1.jsonl", "wide_test.jsonl")]
    phase_e1(C, items, d, [(8, 3), (9, 4)], 10, None, (6, 4), 2)
    phase_test(C, items, fam, d)
    assert n == [2, 6] == [sum(1 for _ in open(d / f)) for f in ("wide_e1.jsonl", "wide_test.jsonl")], n
    phase_read(C, items, d, None, None)
    r = json.loads(open(d / "wide_test.jsonl").readline())
    it = next(i for i in items if i["cond"] == r["cond"] and i["sid"] == r["sid"])
    C.item(it)
    C.words_at([(q[0], toks(q, fam)) for q in it["qs"]])
    z = C.runs([C.mask(json.load(open(d / "wide_sets.json"))["all_16"])])[0]
    assert float((z - torch.tensor(r["lo"]["all_16"])).abs().max()) < 2e-3
    log(f"WIDE_SELFTEST_OK {d}")


if __name__ == "__main__":
    main()
