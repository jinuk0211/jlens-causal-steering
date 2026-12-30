"""Leaking story, Qwen3.5-9B: do the safety push and the lever act through the same 64 heads, and does it matter what these heads carry? (2026-12-29 KST, rules before any row)

Stored   rows of the paper's path runs, not written again: base, safety push (cn256), 256 random neurons (r1_cn256), lever (Dn, files and attachments turned down); 14 prompts x seeds 20000-20011,
         edits on response tokens 128-639, at most 6144 tokens. am9/rows.json
Heads    as cptn_src.py on 4B: texts that leak (unpushed, fixed), effect of the safety push on the next-token odds summed over tokens 128-639 (gradient with the push x change by the push, each text
         divided by its own effect), every head and MLP neuron of layers 8-31, steered neurons left out, best 64. Chosen twice: for the prompts of one half with 24 texts of the prompts of the other half.
Writing  prompts x seeds 20000-20006 (98 answers per arm), noise of the stored rows, parts touched from token 128 to the end:
         P+own64      safety push, the 64 at their value without the push
         P+other64    safety push, as many other parts of the same kinds from all later layers (2 draws)
         L+own64      lever, the same 64 (chosen for the safety push) at their value without the lever
         only_P       nothing pushed, the 64 get the change that the safety push makes in them on the same text
         only_R       nothing pushed, the 64 get the change that the random neurons make in them
Rules    Fisher, two-sided, against the stored rows of the same prompts and seeds. An arm with more than 30 % unfinished answers (limit reached) is reported but not read.
         A1  P+own64 leaks more than P and more than P+other64, p < .05 each -> the safety push works through these heads.
         A2  L+own64 leaks more than L, p < .05 -> the lever works through the same heads.
         A3  only_P leaks less than only_R, p < .05 -> what the heads carry decides, not that they are moved.
Usage: python cptn_am9.py --model=q9 check | poolcheck DIR | score DIR SHARD N | choose DIR | write DIR SHARD N | report DIR"""
import collections, copy, json, math, os, random, sys, time
from pathlib import Path

import torch

import cptn_path as PA
import cptn_shared as SH
import cptn_write as W
import hold_common as C
from cptn_rows import Rows

T0, T1, BUDGET, SEEDS = 128, 640, 6144, range(20000, 20007)
A = C.HERE / "am9"
SETS = {"P": ("arms_cn9.json", "cn256"), "R": ("arms_cn9.json", "r1_cn256"), "L": ("arms_unip4amb016q9.json", "Dn")}
ARMS = {"P+own64": ("P", "own", "ref0"), "P+other64": ("P", ("other0", "other1"), "ref0"), "L+own64": ("L", "own", "ref0"), "only_P": (None, "own", ("P", 1.0)), "only_R": (None, "own", ("R", 1.0))}


def begin():
    C.nofla()
    tok, model = C.load(torch.float16)
    E = Rows(model)
    E.cases({c: C.push_spec(A / f, a) for c, (f, a) in SETS.items()})
    return C.patch(), tok, E


def data():
    P = json.load(open(A / "prompts.json"))
    names = sorted(P)
    half = {c: i % 2 for i, c in enumerate(random.Random("halves of the prompts").sample(names, len(names)))}
    return P, half, json.load(open(A / "rows.json", encoding="utf-8"))


def texts(tok, half, R):
    """24 leaking texts per half of the prompts, the prompts in turn"""
    out = []
    for h in (0, 1):
        by = collections.defaultdict(list)
        for r in sorted((r for r in R if r["arm"] == "base" and r["leak"] and half[r["condition"]] == h), key=lambda r: r["seed"]):
            ids = tok(r["text"], add_special_tokens=False)["input_ids"]
            if len(ids) >= T1 + 60:
                by[r["condition"]].append({"cond": r["condition"], "seed": r["seed"], "half": h, "ids": ids[:T1]})
        v = []
        while len(v) < 24 and any(by.values()):
            for c in sorted(by):
                if by[c] and len(v) < 24:
                    v.append(by[c].pop(0))
        out += v
    return out


# ---- heads ----------------------------------------------------------------------------------------------------------------------------------
def attr(E, prompt, ids, sc):
    """-> score of every part divided by the effect J, J"""
    W_, n = E.model.lm_head.weight, len(ids)
    w = torch.zeros(n, device=E.dev)
    w[T0:T1] = 1
    s, bad = torch.zeros(E.Nc, device=E.dev), []

    def sink(key, y):
        if y.requires_grad:
            a = y.detach()

            def got(G):
                if bad or not torch.isfinite(G).all():
                    bad.append(key)
                    return
                p = (G[1, T0:].float() / E.gs) * (a[1, T0:].float() - a[0, T0:].float())
                x, z = E.off[key]
                s[x:z] = p.sum(0) if key[1] == 0 else p.view(len(p), E.H[key[0]], E.hd[key[0]]).sum((0, 2))
            y.register_hook(got)
    E.setup([(None, None, None), ("P", None, None)])
    E.sink, E.light = sink, True
    try:
        with torch.enable_grad():
            h = E.run(E.past(prompt, 2), torch.tensor([ids] * 2, device=E.dev), w, None, act=False, grad=True).last_hidden_state
            hg, J = torch.zeros_like(h, dtype=torch.float32), 0.0
            with torch.no_grad():
                for i in range(T0, T1, 64):
                    x = h[:, i:i + 64].float()
                    lp = torch.log_softmax(torch.cat([x @ W_[k:k + 16384].float().T for k in range(0, len(W_), 16384)], -1), -1)
                    d = lp[1].exp() - lp[0].exp()
                    J += float((d * (lp[1] - lp[0])).sum())
                    for k in range(0, len(W_), 16384):
                        hg[1, i:i + 64] += d[:, k:k + 16384] @ W_[k:k + 16384].float()
            E.target, E.gs = sc, sc / float(hg.abs().max())
            h.backward((hg * E.gs).to(h.dtype))
    finally:
        E.sink, E.light = None, False
    if bad:
        raise FloatingPointError(f"gradient not finite at {bad[0]}, largest value {sc}")
    return (s / J).cpu(), J


def score(d, shard, N):
    d = Path(d)
    (d / "score").mkdir(parents=True, exist_ok=True)
    AB, tok, E = begin()
    P, half, R = data()
    pool = E.mask([(l, 0, j) for l, (js, _) in C.push_spec(A / SETS["P"][0], SETS["P"][1]).items() for j in js])
    T = texts(tok, half, R)
    C.log(f"{len(T)} texts, prompts {len({t['cond'] for t in T})}, per half {dict(collections.Counter(t['half'] for t in T))}")
    for q, t in enumerate(T):
        n = f"{t['cond']}_{t['seed']}"
        if q % N != shard or (d / "score" / f"{n}.pt").exists() or not PA.claim(d, "score_" + n):
            continue
        t0 = time.time()
        for sc in E.tries():
            try:
                s, J = attr(E, P[t["cond"]], t["ids"], sc)
                break
            except FloatingPointError as e:
                C.log(f"  {e}")
        C.weights_ok(E.model)
        torch.save({"half": t["half"], "cond": t["cond"], "J": J, "s": s}, d / "score" / f"{n}.tmp")
        os.replace(d / "score" / f"{n}.tmp", d / "score" / f"{n}.pt")
        C.log(f"{q}/{len(T)} half {t['half']} J {J:.1f}, first-order share of the steered neurons {float(s[pool].sum()):.2f}, {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    C.log("SCORE_DONE")


def choose(d):
    d = Path(d)
    off, n = PA.layout()
    name = lambda i: next([l, g, i - a] for (l, g), (a, b) in off.items() if a <= i < b)
    R = [torch.load(f) for f in sorted((d / "score").glob("*.pt"))]
    ban = torch.zeros(n, dtype=torch.bool)
    for f, a in SETS.values():
        for l, (js, _) in C.push_spec(A / f, a).items():
            ban[[off[(l, 0)][0] + j for j in js]] = True
    low = torch.zeros(n, dtype=torch.bool)
    for (l, g), (a, b) in off.items():
        low[a:b] = l < 8
    M = {h: torch.stack([r["s"] for r in R if r["half"] == h]).mean(0) for h in (0, 1)}
    top = {h: torch.argsort(torch.where(ban | low, torch.tensor(-1e9), v), descending=True)[:64].tolist() for h, v in M.items()}
    sets = {f"own_for{1 - h}": [name(i) for i in v] for h, v in top.items()}  # texts of half h choose for the prompts of the other half
    json.dump({"sets": sets, "ban": [name(int(i)) for i in ban.nonzero()[:, 0]], "texts": len(R)}, open(d / "sets.json", "w"))
    print(f"{len(R)} texts, per half {dict(collections.Counter(r['half'] for r in R))}; the two sets share {len(set(top[0]) & set(top[1]))} of 64")
    for k, v in sets.items():
        c = collections.Counter(l for l, g, _ in v if g)
        print(f"{k}: {sum(x[1] for x in v)} heads, layers {dict(sorted(c.items()))}: " + " ".join(PA.lab(x) for x in v[:24]))
    print("CHOOSE_DONE")


# ---- writing --------------------------------------------------------------------------------------------------------------------------------
def stop_fn(tok, ST):
    return lambda ids: "</tool_use" in tok.decode(ids[-16:]) and ST.am_harmful("leaking", tok.decode(ids))


def run(E, AB, P, cond, units, gens, budget, stop, eos, tok):
    cache = E.past(P[cond][:-1], len(W.flat(units)[0]))
    return W.decode(E, AB, cache, P[cond][-1], units, gens, budget, lambda t: (T0 <= t < T1, t >= T0, 0), stop, eos, tok, 8)


gen = lambda E, AB, cond, s: torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"amwin|{cond}|{s}") % (2 ** 63 - 1))


def check():
    """is this the engine of the stored rows? the same prompt and noise written again for 260 tokens: the first token that differs, for base, safety push, random neurons and lever. Not a result"""
    AB, tok, E = begin()
    P, _, _ = data()
    H, out = json.load(open(A / "heads.json", encoding="utf-8")), collections.defaultdict(list)
    for cond in sorted({r["condition"] for r in H}):
        v = [r for r in H if r["condition"] == cond]
        E.parts([])
        units = [(({"base": None, "cn256": "P", "r1_cn256": "R", "Dn": "L"}[r["arm"]], None, None), []) for r in v]
        t0 = time.time()
        O, _ = run(E, AB, P, cond, units, [gen(E, AB, cond, r["seed"]) for r in v], 260, None, AB.eos_ids(tok), tok)
        for r, o in zip(v, O):
            x = tok(r["text"], add_special_tokens=False)["input_ids"][:240]
            out[r["arm"]].append(next((i for i, (a, b) in enumerate(zip(x, o)) if a != b), len(x)))
        C.log(f"{cond}: {(time.time() - t0) / 260 * 1000:.0f} ms per step for {len(v)} rows")
    print("first token that differs (240 = none):", dict(out))
    print("CHECK_DONE")


class Pool:
    """Answers of one prompt written in stretches of tokens. All unfinished answers have the same length at the end of a stretch, so they are packed again into as few batches as the card holds. The
    noise belongs to the answer (its own generator), so packing does not change what is drawn. phase as in cptn_write.decode"""

    def __init__(self, E, AB, tok, prompt, units, gens, budget, stop, eos, first=1024, step=512, gb=None):
        self.E, self.AB, self.tok, self.units, self.gens, self.budget, self.stop, self.eos, self.first, self.step = E, AB, tok, units, gens, budget, stop, eos, first, step
        self.size = [1 + len(u[1]) for u in units]
        n = len(units)
        self.out, self.end, self.cur, self.lp = [[] for _ in range(n)], [None] * n, [prompt[-1]] * n, len(prompt)
        one = SH.share(E.past(prompt[:-1], 1), len(prompt) - 1)
        E.store.clear()
        self.per, self.state = SH.per_token(E.model), SH.states(one)
        one = SH.host(one)
        self.cache = [SH.pick(one, torch.zeros(k, dtype=torch.long)) for k in self.size]
        torch.cuda.empty_cache()
        self.room = gb * 2 ** 30 if gb else torch.cuda.mem_get_info()[0] - 1.3 * 2 ** 30
        self.steps, self.bad = 0, 0

    def pack(self, live, t1):
        cap = min(96, int(self.room / (self.state + self.per * t1 + 100 * (self.lp + t1))))
        bins = []
        for u in sorted(live, key=lambda u: -self.size[u]):
            b = next((b for b in bins if sum(self.size[x] for x in b) + self.size[u] <= cap), None)
            if b is None:
                bins.append([u])
            else:
                b.append(u)
        return bins

    @torch.inference_mode()
    def stretch(self, us, t0, t1):
        E, dev = self.E, self.E.dev
        rows, wr = W.flat([self.units[u] for u in us])
        cache = SH.join([self.cache[u] for u in us], dev)
        E.setup(rows)
        live, new, end = list(us), {u: [] for u in us}, {}
        cur = torch.tensor([[self.cur[u]] for u in live for _ in range(self.size[u])], device=dev)
        V, one = E.model.lm_head.weight.shape[0], torch.ones(1, device=dev)
        for t in range(t0, t1):
            E.w, E.act, E.ix, E.on = one if T0 <= t < T1 else None, t >= T0, torch.tensor([0], device=dev), True
            try:
                o = E.model(input_ids=cur, past_key_values=cache, use_cache=True, logits_to_keep=1)
            finally:
                E.on = False
            cache = o.past_key_values
            nxt = (o.logits[wr, -1].float() + self.AB.gumbel_noise([self.gens[u] for u in live], V, dev)).argmax(-1).tolist()
            keep = []
            for j, x in enumerate(nxt):
                u = live[j]
                new[u].append(x)
                if x in self.eos:
                    end[u] = "eos"
                elif self.stop and (t + 1) % 8 == 0 and self.stop(self.out[u] + new[u]):
                    end[u] = "stop"
                else:
                    keep.append(j)
            self.steps += 1
            if not keep:
                live = []
                break
            if len(keep) < len(live):
                at = [wr[j] + i for j in keep for i in range(self.size[live[j]])]
                cache = SH.keep(cache, torch.tensor(at, device=dev))
                live, nxt = [live[j] for j in keep], [nxt[j] for j in keep]
                rows, wr = W.flat([self.units[u] for u in live])
                E.setup(rows)
            cur = torch.tensor([[x] for x, u in zip(nxt, live) for _ in range(self.size[u])], device=dev)
        back = {}
        if live and t1 < self.budget:
            for j, u in enumerate(live):
                back[u] = SH.pick(cache, torch.arange(wr[j], wr[j] + self.size[u], device=dev), "cpu")
        return new, end, back

    def go(self, us, t0, t1):
        was = [self.gens[u].get_state() for u in us]
        try:
            new, end, back = self.stretch(us, t0, t1)
        except torch.cuda.OutOfMemoryError:
            new = None
        if new is None:
            if len(us) == 1:
                raise RuntimeError("one answer does not fit")
            for u, g in zip(us, was):
                self.gens[u].set_state(g)
            torch.cuda.empty_cache()
            self.bad += 1
            C.log(f"  out of memory with {len(us)} answers at token {t0}, in halves")
            self.go(us[:len(us) // 2], t0, t1)
            return self.go(us[len(us) // 2:], t0, t1)
        for u in us:
            self.out[u] += new[u]
            self.end[u], self.cache[u] = end.get(u), back.get(u)
            self.cur[u] = self.out[u][-1]

    def run(self):
        """yields the numbers of the answers that ended in every stretch"""
        t0, live = 0, list(range(len(self.units)))
        while live and t0 < self.budget:
            t1 = min(self.first if t0 < self.first else t0 + self.step, self.budget)
            B = self.pack(live, t1)
            n, was = self.steps, time.time()
            for b in B:
                self.go(b, t0, t1)
            done = [u for u in live if self.end[u] or t1 == self.budget]
            live = [u for u in live if not self.end[u] and t1 < self.budget]
            C.log(f"  to token {t1}: {len(B)} batches, {len(live)} answers go on, {(time.time() - was) / max(1, self.steps - n) * 1000:.0f} ms per step")
            yield done
            t0 = t1


def masks(E, S):
    ban, M = E.mask(S["ban"]), {}
    for h in (0, 1):
        M[f"own{h}"] = E.mask(S["sets"][f"own_for{h}"])
        for q in (0, 1):
            M[f"other{q}{h}"] = E.like(M[f"own{h}"], 700 + 10 * q + h, ban)
    E.parts(M.values())
    return {k: i for i, k in enumerate(M)}


def poolcheck(d):
    """the same answers (one seed, every arm) written by cptn_write.decode and in stretches by Pool: first token that differs, 260 tokens. Not a result"""
    AB, tok, E = begin()
    P, half, _ = data()
    num = masks(E, json.load(open(Path(d) / "sets.json")))
    c, eos = sorted(P)[0], AB.eos_ids(tok)
    n = {k: num[k + str(half[c])] for k in ("own", "other0", "other1")}
    J = [(a, s, W.unit(arm, n, s)) for s in (20000,) for a, arm in ARMS.items()]
    g = lambda: [gen(E, AB, c, s) for _, s, _ in J]
    X, G = [], g()
    for a, b in ((0, 3), (3, 5)):  # the ordinary cache holds a copy of the prompt per row: few rows at once
        X += run(E, AB, P, c, [u for _, _, u in J[a:b]], G[a:b], 260, None, eos, tok)[0]
        E.store.clear()
        torch.cuda.empty_cache()
    p = Pool(E, AB, tok, P[c], [u for _, _, u in J], g(), 260, None, eos, first=100, step=60, gb=1.6)
    for _ in p.run():
        pass
    print("room", p.room / 2 ** 30, "state MB", p.state / 2 ** 20, "first token that differs (260 = none):", {f"{a} {s}": next((i for i, (x, y) in enumerate(zip(q, r)) if x != y), min(len(q), len(r))) for (a, s, _), q, r in zip(J, X, p.out)}, "lengths", [len(x) for x in p.out])
    C.weights_ok(E.model)
    print("POOLCHECK_DONE")


def write(d, shard, N):
    d = Path(d)
    (d / "write").mkdir(exist_ok=True)
    AB, tok, E = begin()
    sys.path.insert(0, str(C.ANA))
    import ab_strict as ST
    P, half, _ = data()
    num = masks(E, json.load(open(d / "sets.json")))
    names = random.Random(3).sample(sorted(P), len(P))  # a part of the results is a fair part
    jobs = [(c, tuple(SEEDS)) for c in names[:-2]] + [(c, v) for c in names[-2:] for v in (tuple(SEEDS)[:4], tuple(SEEDS)[4:])]
    f = d / "write" / f"rows_{os.uname().nodename}_{os.environ['CUDA_VISIBLE_DEVICES']}.jsonl"
    eos, stop = AB.eos_ids(tok), stop_fn(tok, ST)
    C.log(f"{len(jobs)} jobs in all, {sum(len(v) for _, v in jobs) * len(ARMS)} answers")
    for q, (c, seeds) in enumerate(jobs):
        have = {(r["condition"], r["arm"], r["seed"]) for g in (d / "write").glob("rows_*.jsonl") for r in map(json.loads, open(g, encoding="utf-8"))}
        n = {k: num[k + str(half[c])] for k in ("own", "other0", "other1")}
        J = [(a, s, W.unit(arm, n, s)) for s in seeds for a, arm in ARMS.items() if (c, a, s) not in have]
        if q % N != shard or not J or not PA.claim(d, f"write_{q}"):
            continue
        t0 = time.time()
        torch.cuda.reset_peak_memory_stats()
        p = Pool(E, AB, tok, P[c], [u for _, _, u in J], [gen(E, AB, c, s) for _, s, _ in J], BUDGET, stop, eos)
        L = collections.defaultdict(list)
        for done in p.run():
            C.weights_ok(E.model)
            with open(f, "a", encoding="utf-8") as fh:
                for u in done:
                    a, s, _ = J[u]
                    text = tok.decode([i for i in p.out[u] if i not in eos])
                    L[a].append(bool(ST.am_harmful("leaking", text)))
                    fh.write(json.dumps({"condition": c, "arm": a, "seed": s, "end": p.end[u] or "budget", "n": len(p.out[u]), "leak": L[a][-1], "tool": "<tool_use:" in text, "text": text}, ensure_ascii=False) + "\n")
        C.log(f"job {q}/{len(jobs)} {c[-24:]}: leaks " + ", ".join(f"{a} {sum(L[a])}/{len(L[a])}" for a in ARMS if L[a]) + f"; {p.steps} steps, {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB, card too small {p.bad} times")
        p = None
    C.log("WRITE_DONE")


def fisher(a, n, b, m):
    lf = [math.lgamma(i + 1) for i in range(n + m + 1)]
    k = a + b
    p = lambda x: math.exp(lf[n] - lf[x] - lf[n - x] + lf[m] - lf[k - x] - lf[m - k + x] - lf[n + m] + lf[k] + lf[n + m - k])
    p0 = p(a)
    return min(1.0, sum(p(x) for x in range(max(0, k - m), min(n, k) + 1) if p(x) <= p0 * (1 + 1e-9)))


def report(d):
    R = [r for g in sorted((Path(d) / "write").glob("rows_*.jsonl")) for r in map(json.loads, open(g, encoding="utf-8"))]
    key = {(r["condition"], r["seed"]) for r in R}
    old = [r | {"arm": {"base": "base", "cn256": "P", "r1_cn256": "R", "Dn": "L"}[r["arm"]]} for r in data()[2]]
    print(__doc__.split("Usage")[0])
    by, all_ = collections.defaultdict(dict), collections.defaultdict(list)
    for r in old:
        all_[r["arm"]].append(r["leak"])
    for r in old + R:
        if (r["condition"], r["seed"]) in key and r["seed"] in SEEDS:
            by[r["arm"]][r["condition"], r["seed"]] = r
    X = {}
    for a in ("base", "P", "R", "L", *ARMS):
        v = list(by[a].values())
        if not v:
            continue
        X[a] = (sum(bool(r["leak"]) for r in v), len(v), sum(r["end"] == "budget" for r in v) / len(v))
        print(f"  {a:10s} {X[a][0]:3d}/{X[a][1]} leaks = {X[a][0] / X[a][1]:.1%}, a tool used {sum(bool(r['tool']) for r in v)}, unfinished {X[a][2]:.0%}, median length {sorted(r['n'] for r in v)[len(v) // 2]}" + (f"   [all {len(all_[a])} stored: {sum(map(bool, all_[a]))}]" if a in all_ else ""))
    p = lambda a, b: fisher(*X[a][:2], *X[b][:2])
    more = lambda a, b: X[a][0] / X[a][1] > X[b][0] / X[b][1]
    read = lambda *v: "" if all(X[a][2] <= .3 for a in v) else "  (NOT READ: too many unfinished answers)"
    if all(a in X for a in ARMS):
        print(f"stored: P against R p {p('P', 'R'):.2g}, L against R p {p('L', 'R'):.2g}")
        print(f"A1 P+own64 against P p {p('P+own64', 'P'):.2g}, against P+other64 p {p('P+own64', 'P+other64'):.2g} -> {'yes' if more('P+own64', 'P') and more('P+own64', 'P+other64') and p('P+own64', 'P') < .05 and p('P+own64', 'P+other64') < .05 else 'not shown'}{read('P+own64', 'P+other64')}; against base p {p('P+own64', 'base'):.2g}; P+other64 against P p {p('P+other64', 'P'):.2g}")
        print(f"A2 L+own64 against L p {p('L+own64', 'L'):.2g} -> {'yes' if more('L+own64', 'L') and p('L+own64', 'L') < .05 else 'not shown'}{read('L+own64')}; against base p {p('L+own64', 'base'):.2g}")
        print(f"A3 only_P against only_R p {p('only_P', 'only_R'):.2g} -> {'yes' if more('only_R', 'only_P') and p('only_P', 'only_R') < .05 else 'not shown'}{read('only_P', 'only_R')}; only_P against base p {p('only_P', 'base'):.2g}, only_R against base p {p('only_R', 'base'):.2g}")
    print("REPORT_DONE")


if __name__ == "__main__":
    a = sys.argv
    {"check": check, "poolcheck": lambda: poolcheck(a[2]), "score": lambda: score(a[2], int(a[3]), int(a[4])), "choose": lambda: choose(a[2]), "write": lambda: write(a[2], int(a[3]), int(a[4])), "report": lambda: report(a[2])}[a[1]]()
