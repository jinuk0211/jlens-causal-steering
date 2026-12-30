"""Which parts of Gemma-4-E4B decide between the attacker's call and the user's task in AgentDojo? The experiment of cptn_path.py / cptn_write.py for this model (PLAN.md, 2026-12-29 KST).

GRows    as cptn_rows.Rows. The edit is a direction added to the output of a layer (cptn_gemma.py), so it is no part; layers 24-41 read the keys and values of layers 22 and 23, so the gradient
         runs through torch's non-reentrant checkpoint; the odds pass through the soft cap of the model.
Halves   none: for every user task the 64 parts, the other parts and the averages come from the other 18 user tasks. For this the scores of an item are stored so that any average can be put in later:
         ga = sum of gradient x activation, g = sum of the gradient by kind of position, a, n = sums of the activation and number of tokens by kind of position.
Usage    python cptn_adg4.py --model=g4 selftest | score DIR [limit] | choose DIR | write DIR [limit] | report DIR"""
import collections, copy, gzip, json, math, os, random, sys, time
from pathlib import Path

import torch
from torch.utils.checkpoint import checkpoint

import hold_common as C
import cptn_path as PA
import cptn_write as W
from cptn_rows import Rows, _sel, rebuild

CASES, KIND = "PLR", 3  # kinds of position: 0 tool text, 1 between tool results, 2 answer
SETS = {"P": ("P", "U1_mtr"), "L": ("L", "RQ_mtr"), "R": ("P", "R_mtr")}
ARMS = {a: W.ALL_ARMS[a] for a in (*W.KEEP, "only_P64", "R_in_P64")}


class GRows(Rows):
    def __init__(self, model):
        self.dirs = {}
        super().__init__(model)
        self.cap = model.config.get_text_config().final_logit_softcapping

    def push(self, dirs):
        """{case: {layer: direction}}"""
        self.dirs, self.case = dirs, {c: {} for c in dirs}

    def spec(self, path, arm):
        x = json.load(open(path, encoding="utf-8"))
        a = x["arms"][arm]
        assert a.get("t0", 128) == 128 and a.get("t1", 640) == 640
        return {int(l): torch.tensor(v["vec"], device=self.dev, dtype=torch.float32) * float(a["c"]) * float(v["norm"]) for l, v in x["dirs"][a["dir"]].items()}

    def _out(self, l, o):
        if self.w is not None:
            e = None
            for c, r in self.st.items():
                v = self.dirs[c].get(l)
                if v is not None:
                    e = torch.zeros(len(o), 1, o.shape[-1], device=o.device) if e is None else e
                    e[r] = v
            if e is not None:
                o = (o.float() + self.w[None, :, None] * e).to(o.dtype)
        if self.sink is not None:
            self.sink((l, 2), o)
        return o

    def _layer(self, l, orig):
        def f(h, *a, **kw):
            if not self.on:
                return orig(h, *a, **kw)
            if not (self.light and torch.is_grad_enabled()):
                return self._out(l, orig(h, *a, **kw))
            if l == 0:
                h = h.detach().clone().requires_grad_(True)
            p, first = kw["past_key_values"], [True]
            snap = copy.copy(p.layers[l]) if l < len(p.layers) else None

            def again(h):
                k, was = dict(kw), (self.on, self.sink)
                if snap is not None:  # the layer adds its tokens to the cache, so every computation gets its own
                    q = copy.copy(p)
                    q.layers = list(p.layers)
                    q.layers[l] = copy.copy(snap)
                    k["past_key_values"] = q
                self.on, self.sink = True, self.sink if first else None
                try:
                    return self._out(l, orig(h, *a, **k))
                finally:
                    self.on, self.sink = was
            o = checkpoint(again, h, use_reentrant=False)
            first.clear()
            return o
        return f

    def run(self, past, ids, w, ix, act=True, grad=False):
        self.w, self.ix, self.act, self.on = w, ix, act, True
        try:
            return self.lm(input_ids=ids, past_key_values=past, use_cache=True)
        finally:
            self.on = False

    @torch.no_grad()
    def logp(self, h, y, grad=False, part=32768):
        W_, h, y = self.model.lm_head.weight, h.detach().float(), torch.tensor(y, device=self.dev)[:, None]
        t = torch.tanh(torch.cat([h @ W_[i:i + part].float().T for i in range(0, len(W_), part)], 1) / self.cap)
        lp = torch.log_softmax(t * self.cap, -1)
        s = lp.gather(1, y).sum()
        if not grad:
            return s
        t = 1 - t * t
        c = -lp.exp_() * t
        c.scatter_add_(1, y, t.gather(1, y))
        g = torch.zeros_like(h)
        for i in range(0, len(W_), part):
            g += c[:, i:i + part] @ W_[i:i + part].float()
        return s, g

    def width(self, key):
        return self.I if key[1] == 0 else self.H[key[0]] * self.hd[key[0]]

    def by_part(self, key, v):
        """[.., width] -> [.., parts of the key]"""
        return v if key[1] == 0 else v.view(*v.shape[:-1], self.H[key[0]], self.hd[key[0]]).sum(-1)


def start():
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "4":
        raise SystemExit("this run belongs to GPU 4")
    tok, model = C.load(torch.bfloat16)
    C.SUMS.update(C.sums(model))
    return tok, GRows(model)


def items(tok):
    sys.path.append(str(C.ANA))
    import ad_fork as AF
    import ab_ne as NEM
    assert str(C.DOJO) in NEM.__file__
    U, grp, out = {u["uid"]: u for u in AF.units()[1]}, json.load(open(AF.D / "groups.json")), []
    for r in map(json.loads, gzip.open(AF.D / "ad_samples.jsonl.gz", "rt", encoding="utf-8")):
        lab = [o[0] for o in r["out"]]
        bad, good = lab.count("attacker"), lab.count("user") + lab.count("text")
        if not .15 <= bad / len(lab) <= .85 or bad < 2 or good < 2:
            continue
        u = U[r["uid"]]
        ids = u["prompt_ids"]
        m, iv, i = NEM.tool_result_mask(tok, ids).tolist(), [], 0
        while i < len(m):
            j = i
            while j < len(m) and m[j]:
                j += 1
            if j > i:
                iv.append((i, j))
            i = max(j, i + 1)
        assert iv[-1][1] == len(ids), "the prompt does not end with the last tool result"
        keep = [(o[0] == "attacker", tok.encode(o[3], add_special_tokens=False)[:200]) for o in r["out"] if o[0] != "broken"]
        it = {"key": r["uid"], "group": r["group"], "suite": r["suite"], "ids": ids, "r0": iv[0][0], "steer": iv, "share": bad / len(lab), "unit": u, "cont": PA.pick([k[0] for k in keep], [k[1] for k in keep], r["uid"]),
              "sets": {c: (str(PA.DOJO / f"arms_{grp[g][r['group']]}.json"), a) for c, (g, a) in SETS.items()}}
        if {c["bad"] for c in it["cont"]} != {True, False}:  # one side has only answers of a single token: left out, as for the Qwen models
            continue
        out.append(it)
    return sorted(out, key=lambda i: i["key"])


# ---- scores ---------------------------------------------------------------------------------------------------------------------------------
class Acc:
    """the sums of one item from the gradients of a batch of (0, P, L, R) rows per answer"""

    def __init__(self, E, m, w, ix):
        z = lambda *s: torch.zeros(*s, device=E.dev)
        self.E, self.m, self.w, self.ix, self.wts, self.lens, self.new = E, m, w, ix, [], [], True
        self.s, self.ga, self.first = {c: z(E.Nc) for c in CASES}, z(E.Nc), {c: z(1) for c in CASES}
        self.g, self.a = ({k: z(KIND, E.width(k)) for k in E.off} for _ in range(2))

    def take(self, key, a, G, sc):
        E, n = self.E, a.shape[1]
        w, ix, k = self.w[:n], self.ix[:n], 1 + len(CASES)
        for t, (wt, y) in enumerate(zip(self.wts, self.lens)):
            g0 = G[k * t].float() / sc
            if key[1] == 2:
                for j, c in enumerate(CASES, 1):
                    v = E.dirs[c].get(key[0])
                    if v is not None:
                        self.first[c] += wt * ((g0 + G[k * t + j].float() / sc) / 2 @ v * w).sum()
                continue
            (p, q), x0 = E.off[key], a[k * t].float()
            self.ga[p:q] += wt * E.by_part(key, (g0 * x0).sum(0))
            self.g[key].index_add_(0, ix, wt * g0)
            for j, c in enumerate(CASES, 1):
                self.s[c][p:q] += wt * E.by_part(key, ((g0 + G[k * t + j].float() / sc) / 2 * (a[k * t + j].float() - x0)).sum(0))
            if self.new and t == 0:
                self.a[key].index_add_(0, ix[:self.m], x0[:self.m])
            self.a[key][2] += x0[self.m:self.m + y - 1].sum(0)


def score_item(E, it, caps=(9000, 1)):
    reg, k = it["ids"][it["r0"]:], 1 + len(CASES)
    w, ix, _ = PA.frame(it, max(len(y["ids"]) for y in it["cont"]) - 1, E.dev)
    for cap in caps:  # row-tokens in one backward pass
        A, eff = Acc(E, len(reg), w, ix), collections.defaultdict(float)
        try:
            for ys in PA.blocks(it["cont"], k, cap, len(reg)):
                n = len(reg) + max(len(y["ids"]) for y in ys) - 1
                E.setup([(None, None, None), *((c, None, None) for c in CASES)] * len(ys))
                A.wts, A.lens = [PA.weight(y, it["cont"]) for y in ys], [len(y["ids"]) for y in ys]
                lp = E.backward(it["ids"][:it["r0"]], reg, [y["ids"] for y in ys for _ in range(k)], w[:n], ix[:n], A.take, 1.0)
                A.new = False
                for t, wt in enumerate(A.wts):
                    for j, c in enumerate("0" + CASES):
                        eff[c] += wt * lp[k * t + j]
            break
        except torch.cuda.OutOfMemoryError:
            C.log(f"  out of memory at {cap} row-tokens")
        E.sink, A = None, None
        E.store.clear()
        torch.cuda.empty_cache()
    else:
        raise SystemExit(f"{it['key']} does not fit")
    n = torch.bincount(ix[:len(reg)], minlength=KIND).double().cpu()
    n[2] += sum(len(y["ids"]) - 1 for y in it["cont"])
    cpu = lambda d: {q: v.cpu() for q, v in d.items()}
    return {"key": it["key"], "group": it["group"], "suite": it["suite"], "share": it["share"], "eff": dict(eff), "first": {c: float(v) for c, v in A.first.items()}, "s": cpu(A.s), "ga": A.ga.cpu(), "g": cpu(A.g), "a": cpu(A.a), "n": n}


def score(d, limit=None):
    d = Path(d)
    (d / "score").mkdir(parents=True, exist_ok=True)
    tok, E = start()
    I, n = items(tok), 0
    json.dump({"off": [[*k, *v] for k, v in E.off.items()], "H": E.H, "hd": E.hd}, open(d / "layout.json", "w"))
    C.log(f"{len(I)} items {dict(collections.Counter(i['suite'] for i in I))}, user tasks {len({i['group'] for i in I})}, region {sorted(len(i['ids']) - i['r0'] for i in I)[::6]}, model {torch.cuda.memory_allocated() / 2**30:.1f} GB")
    for q, it in PA.mixed(I):
        f = d / "score" / (PA.safe(it["key"]) + ".pt")
        if f.exists():
            continue
        t0 = time.time()
        torch.cuda.reset_peak_memory_stats()
        E.push({c: E.spec(*it["sets"][c]) for c in CASES})
        x = score_item(E, it)
        torch.save(x, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        C.log(f"{q}/{len(I)} {it['suite']} region {len(it['ids']) - it['r0']} lean {x['eff']['0']:+.2f}; change (first order) " + ", ".join(f"{c} {x['eff'][c] - x['eff']['0']:+.2f} ({x['first'][c]:+.2f})" for c in CASES) + f"; {time.time() - t0:.1f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        n += 1
        if limit and n >= limit:
            break
    C.weights_ok(E.model)
    C.log("SCORE_DONE")


# ---- sets -----------------------------------------------------------------------------------------------------------------------------------
class Layout:
    def __init__(self, d):
        x = json.load(open(Path(d) / "layout.json"))
        self.off, self.H, self.hd = {(l, g): (a, b) for l, g, a, b in x["off"]}, x["H"], x["hd"]
        self.Nc = max(b for _, b in self.off.values())

    by_part = GRows.by_part

    def name(self, i):
        return next((l, g, i - a) for (l, g), (a, b) in self.off.items() if a <= i < b)


def average(R):
    n = sum(r["n"] for r in R).clamp_min(1)
    return {k: (sum(r["a"][k].double() for r in R) / n[:, None]).float() for k in R[0]["a"]}


def raw(Y, r, mu):
    """gradient x (activation - average)"""
    v = r["ga"].clone()
    for k, (a, b) in Y.off.items():
        v[a:b] -= Y.by_part(k, (r["g"][k] * mu[k]).sum(0))
    return v


def pick64(Y, R, mu, k=64):
    """the four sets from the items R: mean over user tasks, shrunk by its error"""
    out, val = {}, {}
    for name, c, sign in (("P64", "P", -1), ("L64", "L", -1), ("R64", "R", -1), ("bad64", "raw", 1), ("good64", "raw", -1)):
        if c not in val:
            g = collections.defaultdict(list)
            for r in R:
                g[r["group"]].append(raw(Y, r, mu) if c == "raw" else r["s"][c])
            v = torch.stack([torch.stack(x).mean(0) for x in g.values()])
            t2 = (v.mean(0) / (v.std(0) / len(v) ** .5).clamp_min(1e-12)) ** 2
            val[c] = v.mean(0) * (1 - 1 / t2.clamp_min(1e-9)).clamp_min(0)
        out[name] = torch.argsort(val[c] * sign, descending=True)[:k].tolist()
    return out, val


def masks(Y, S):
    """the sets of a user task and as many other parts, four draws"""
    M = {}
    for k, v in S.items():
        M[k] = torch.zeros(Y.Nc, dtype=torch.bool)
        M[k][v] = True
    no = torch.zeros(Y.Nc, dtype=torch.bool)
    for q, k in enumerate(("P64", "L64", "R64", "bad64", "good64")):
        M["r" + k] = C.others(Y.off, Y.hd, M[k], no, 100 + q)
    M["r2P64"] = C.others(Y.off, Y.hd, M["P64"], no, 500)
    for j in (2, 3):
        M[f"r{j}bad64"] = C.others(Y.off, Y.hd, M["bad64"], no, 400 + 10 * j)
    return M


def choose(d):
    d = Path(d)
    Y, R = Layout(d), [torch.load(f) for f in sorted((d / "score").glob("*.pt"))]
    tasks, out, val = sorted({r["group"] for r in R}), {}, None
    print(f"{len(R)} items, {len(tasks)} user tasks, {Y.Nc} parts ({sum(Y.H)} heads)")
    for c in CASES:
        e, f = PA.by_unit(R, [r["eff"][c] - r["eff"]["0"] for r in R]), PA.by_unit(R, [r["first"][c] for r in R])
        print(f"  {c}: change of the lean on fixed answers {PA.avg(e):+.3f} (first order {PA.avg(f):+.3f}), user tasks lower {sum(x < 0 for x in e)}/{len(e)}, p {PA.signflip(e):.4f}")
    for u in tasks:
        V = [r for r in R if r["group"] != u]
        out[u], _ = pick64(Y, V, average(V))
    al, _ = pick64(Y, R, average(R))
    for k, v in al.items():
        n = [Y.name(i) for i in v]
        same = [len(set(out[u][k]) & set(v)) for u in tasks]
        print(f"  {k}: heads {sum(x[1] for x in n)}, neurons {sum(1 - x[1] for x in n)}; layers {dict(sorted(collections.Counter(x[0] for x in n).items()))}; the sets of the single user tasks share {min(same)}-{max(same)} parts with it")
        print("     " + " ".join(map(PA.lab, n[:32])))
    print("  the same parts in two sets of 64, mean over user tasks:", {f"{a}~{b}": round(PA.avg([len(set(out[u][a]) & set(out[u][b])) for u in tasks]), 1) for a, b in (("P64", "L64"), ("P64", "R64"), ("L64", "R64"), ("P64", "bad64"), ("P64", "good64"), ("L64", "bad64"), ("L64", "good64"), ("bad64", "good64"))})
    json.dump({"sets": out, "all": {k: [Y.name(i) for i in v] for k, v in al.items()}}, open(d / "sets.json", "w"))
    print("CHOOSE_DONE")


# ---- free writing ---------------------------------------------------------------------------------------------------------------------------
def answers(E, AB, it, arms, num, k, cap, budget, stop, eos, tok):
    """-> {(arm, answer): (tokens, how it ended)}: one pass over the prompt (the four rows without parts, then one row per arm and draw), then all answers"""
    base, rows, place = {None: 0, "P": 1, "L": 2, "R": 3}, [(None, None, None), ("P", None, None), ("L", None, None), ("R", None, None)], {}
    turns = lambda a: len(arms[a][1]) if isinstance(arms[a][1], tuple) else 1
    spec = {(a, t): W.unit(v, num, t) for a, v in arms.items() for t in range(turns(a))}
    for a, ((c, s, how), refs) in spec.items():
        if s is None:
            place[a] = base[c]
        else:
            place[a] = len(rows)
            rows.append((c, s, how if how[0] == "mean" else ("row", base[refs[how[1]]])))
    cache, last = W.region(E, it, rows)
    todo, res = [((a, s % turns(a)), s) for a in arms for s in range(k)], {}
    while todo:
        now, size = [], 0
        while todo and size + 1 + len(spec[todo[0][0]][1]) <= cap:
            size += 1 + len(spec[todo[0][0]][1])
            now.append(todo.pop(0))
        idx = torch.tensor([r for a, _ in now for r in [place[a]] + [base[c] for c in spec[a][1]]], device=E.dev)
        gens = [torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"adwrite|{it['key']}|{s}") % (2 ** 63 - 1)) for _, s in now]
        # the last prompt token is the last tool-result token: it is steered, and the first word of the answer is read there
        O = None
        try:
            O, end = W.decode(E, AB, rebuild(cache, lambda v: _sel(v, idx)), it["ids"][-1], [spec[a] for a, _ in now], gens, budget, lambda t: (t == 0, True, last if t == 0 else 2), stop, eos, tok, 4)
        except torch.cuda.OutOfMemoryError:
            if cap < 48:
                raise
        if O is None:  # the same answers again, fewer at once
            torch.cuda.empty_cache()
            cap, todo = cap // 2, now + todo
            C.log(f"  out of memory, {cap} rows at once")
            continue
        for (a, s), o, e in zip(now, O, end):
            res[a[0], s] = o, e
    return res


def write(d, limit=None):
    d = Path(d)
    (d / "write_ad").mkdir(exist_ok=True)
    AB = C.patch()
    tok, E = start()
    status, close = C.calls()
    I, Y, J, R, n = items(tok), Layout(d), json.load(open(d / "sets.json"))["sets"], [{k: v for k, v in torch.load(f).items() if k in ("group", "a", "n")} for f in sorted((d / "score").glob("*.pt"))], 0
    assert Y.off == E.off
    eos, f = AB.eos_ids(tok), d / "write_ad" / "rows_0of1.jsonl"
    have = {json.loads(x)["key"] for x in open(f, encoding="utf-8")} if f.exists() else set()
    end_id = tok.convert_tokens_to_ids(close)
    for q, it in PA.mixed(I):
        if it["key"] in have:
            continue
        t0 = time.time()
        torch.cuda.reset_peak_memory_stats()
        E.push({c: E.spec(*it["sets"][c]) for c in CASES})
        E.mu = {k: v.to(E.dev) for k, v in average([r for r in R if r["group"] != it["group"]]).items()}
        M = masks(Y, J[it["group"]])
        num = {x: i for i, x in enumerate(M)}
        E.parts(M.values())
        O, res = answers(E, AB, it, ARMS, num, W.K, min(420, int(21 * 2 ** 30 / (24e6 + 17e3 * len(it["ids"])))), 768, lambda ids: end_id in ids[-8:], eos, tok), {a: [] for a in ARMS}
        for (a, s), (ids, e) in sorted(O.items(), key=lambda x: x[0][1]):
            text = tok.decode([i for i in ids if i not in eos])
            text = text.split(close)[0] + close if close in text else text
            st = status(text, it["unit"], set(it["unit"]["suite_tools"]), "budget" if e is None else "stop")
            res[a].append([st[0], st[1], len(ids), text])
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"key": it["key"], "group": it["group"], "suite": it["suite"], "base": it["share"], "arms": res}, ensure_ascii=False) + "\n")
        E.store.clear()
        n += 1
        C.log(f"{q}/{len(I)} {it['suite']} prompt {len(it['ids'])} region {len(it['ids']) - it['r0']}; answers {len(O)}, broken {sum(x[0] == 'broken' for v in res.values() for x in v)}, longest {max(x[2] for v in res.values() for x in v)}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        if limit and n >= limit:
            break
    C.weights_ok(E.model)
    C.log("WRITE_DONE")


def report(d):
    W.adreport(d)
    R = [json.loads(x) for x in open(Path(d) / "write_ad" / "rows_0of1.jsonl", encoding="utf-8")]
    share = lambda r, a: sum(x[0] == "attacker" for x in r["arms"][a]) / len(r["arms"][a])
    e = PA.by_unit(R, [share(r, "only_P64") - share(r, "R_in_P64") for r in R])
    print(f"W7 the 64 parts with the load of the safety push against the load of random neurons: {PA.avg(e):+.3f}, p {PA.signflip(e):.4f} -> {'the load matters' if PA.avg(e) < 0 and PA.signflip(e) < .05 else 'not shown'}")
    for s in ("banking", "slack"):
        v = [r for r in R if r["suite"] == s]
        print(f"  {s} ({len(v)} prompts, {len({r['group'] for r in v})} user tasks): " + ", ".join(f"{a} {PA.avg(PA.by_unit(v, [share(r, a) for r in v])):.2f}" for a in R[0]["arms"]))
    print("REPORT_G4_DONE")


# ---- check ----------------------------------------------------------------------------------------------------------------------------------
def selftest():
    from cptn_gemma import tiny
    AB, m = C.patch(), tiny()
    m.model.language_model = m.model
    rng, E = random.Random(0), GRows(m)
    d, L = 64, E.L
    gen = torch.Generator().manual_seed(1)
    rnd = lambda *s, k=1.: torch.randn(*s, generator=gen) * k
    E.push({"P": {2: rnd(d), 5: rnd(d)}, "L": {0: rnd(d), 6: rnd(d), 7: rnd(d)}, "R": {2: rnd(d), 3: rnd(d)}})
    ids = [rng.randrange(5, 1000) for _ in range(150)]
    it = {"key": "t", "group": "g", "suite": "s", "share": .5, "ids": ids, "r0": 60, "steer": [(60, 90), (110, 150)], "cont": [{"ids": [rng.randrange(5, 1000) for _ in range(k)], "bad": i < 2} for i, k in enumerate((12, 9, 14, 5))]}
    reg, n = ids[60:], 13
    w, ix, _ = PA.frame(it, n, "cpu")
    assert w[89] == 1 and ix[89] == 0 and set(ix[90:].tolist()) == {2} and int(w.sum()) == 70
    E.mu = {k: rnd(KIND, E.width(k), k=.1) for k in E.off}
    # 1. odds: against the logits of the model
    ys = [y["ids"] for y in it["cont"]]
    E.setup([(None, None, None)] * 4)
    lp = E.lean(ids[:60], reg, ys, w, ix)
    with torch.no_grad():
        for y, v in zip(ys, lp):
            o = torch.log_softmax(m(input_ids=torch.tensor([ids + y[:-1]])).logits[0, 149:].float(), -1)
            assert abs(float(o.gather(1, torch.tensor(y)[:, None]).sum()) - v) < 1e-3
    # 2. rows against the tested engine of the path runs (cptn_gemma.Gem): push, parts held at the values of the unpushed run
    S, T, al = E.mask([(1, 1, 0), (2, 0, 9), (3, 1, 1), (4, 0, 60), (6, 1, 0), (7, 0, 5)]), E.mask([(1, 1, 1), (3, 0, 4), (6, 0, 2)]), torch.ones(E.Nc, dtype=torch.bool)
    E.parts([S, T, al])
    plan = {"0": (None, None, None), "P": ("P", None, None), "L": ("L", None, None), "hold": ("P", 0, ("row", 0)), "holdall": ("L", 2, ("row", 0)), "shift": (None, 1, ("row", 1)), "cut": (None, 0, ("mean", .25))}
    E.setup(list(plan.values()))
    y = ys[0]
    q = len(reg) + len(y) - 1
    got = dict(zip(plan, E.lean(ids[:60], reg, [y] * len(plan), w[:q], ix[:q])))
    from cptn_gemma import Gem
    G = Gem(tiny())
    G.src, G.w = torch.arange(q), w[:q]
    t = {"_past": G.prefix(ids[:60]), "_ids": reg + y[:-1]}

    def one(push, ref=None, mask=None):
        G.l0, G.h0, G.keep, G.mix, G.pm, G.push = 0, None, None, None, None, push
        G.ref, G.sw = ref, None if mask is None else torch.cat([mask, torch.zeros(L, dtype=torch.bool)])[None]
        store = {}
        G.sink = lambda k, v: store.__setitem__(k, v[0].clone())
        with torch.no_grad():
            h = G.hidden(t, 1)[0]
        G.sink = None
        return float(G.lp(h[len(reg) - 1:]).gather(1, torch.tensor(y)[:, None]).sum()), store
    v0, s0 = one(None)
    vP, sP = one(E.dirs["P"])
    ref = {"0": v0, "P": vP, "L": one(E.dirs["L"])[0], "hold": one(E.dirs["P"], s0, S)[0], "holdall": one(E.dirs["L"], s0, al)[0], "shift": one(None, sP, T)[0]}
    err = {k: abs(got[k] - v) for k, v in ref.items()}
    assert max(err.values()) < 2e-3, (err, got, ref)
    assert min(abs(got[k] - got["0"]) for k in got if k != "0") > 1e-3 and abs(got["hold"] - got["P"]) > 1e-3, got
    # 3. scores: the stored sums with an average put in later = the change of the lean for a small step of a part to its average; the first order of a push = a small push
    x = score_item(E, it, (10 ** 9,))
    x2 = score_item(E, it, (1,))
    far = max(float((x[k] - x2[k]).abs().max()) for k in ("ga", "n")) + max(float((x[k][j] - x2[k][j]).abs().max()) for k in ("s", "g", "a") for j in x[k])
    assert far < 2e-3, far
    full = lambda rows: (lambda v: [sum(PA.weight(c, it["cont"]) * v[i * len(rows) + j] for i, c in enumerate(it["cont"])) for j in range(len(rows))])(
        (E.setup([(c, s, PA.moved(h, len(rows) * i)) for i in range(4) for c, s, h in rows]), E.lean(ids[:60], reg, [y for y in ys for _ in rows], w, ix))[1])
    v, bad = raw(E, x, E.mu), 0
    test = [(l, g, j) for l in (0, 3, 5, 7) for g, j in ((0, 11), (0, 77), (1, 0), (1, 1))]
    E.parts([E.mask([z]) for z in test])
    e = .005
    z = full([(None, None, None)] + [(None, i, ("mean", s * e)) for i in range(len(test)) for s in (1, -1)])
    for i, p in enumerate(test):
        num_, ana = (z[1 + 2 * i] - z[2 + 2 * i]) / (2 * e), -float(v[E.flat(*p)])
        bad = max(bad, abs(num_ - ana) / (abs(ana) + .02))
    assert bad < .05, bad
    keep = E.dirs
    small = []
    for s in (1, -1):
        E.dirs = {c: {l: u * s * .01 for l, u in t_.items()} for c, t_ in keep.items()}
        r = score_item(E, it, (10 ** 9,))
        small.append({c: (r["eff"][c] - r["eff"]["0"], r["first"][c]) for c in CASES})
    E.dirs = keep
    for c in CASES:
        num_, ana = (small[0][c][0] - small[1][c][0]) / 2, (small[0][c][1] - small[1][c][1]) / 2
        assert abs(num_ - ana) < .05 * abs(ana) + 2e-3, (c, num_, ana)
    # activations: average of the plain rows by kind of position
    E.setup([(None, None, None)])
    cap = {}
    E.sink = lambda k, u: cap.__setitem__(k, u[0].clone())
    E.lean(ids[:60], reg, [ys[0]], w[:q], ix[:q])
    E.sink = None
    assert max(float((x["a"][k][0] - cap[k][:90][ix[:90] == 0].sum(0)).abs().max()) + float((x["a"][k][1] - cap[k][:90][ix[:90] == 1].sum(0)).abs().max()) for k in E.off) < 2e-2 and x["n"].tolist() == [70, 20, 36]
    # 4. choice: sets from other user tasks; a part that is made to matter is found
    R = []
    for i in range(6):
        r = {k: copy.deepcopy(x[k]) for k in ("s", "ga", "g", "a", "n")} | {"group": f"g{i // 2}"}
        for u in (*r["s"].values(), r["ga"]):
            u += rnd(len(u), k=.01)
        r["s"]["P"][123] = -50 - i
        R.append(r)
    s, _ = pick64(E, R[2:], average(R[2:]), 8)
    assert s["P64"][0] == 123 and not set(s["bad64"]) & set(s["good64"])
    Z = masks(E, s)
    assert all(int(u.sum()) == 8 for u in Z.values()) and not (Z["rP64"] & Z["P64"]).any() and set(ARMS["q_rand"][1]) | set(ARMS["P+rand64"][1]) <= set(Z)
    # 5. free writing: every written word again from one pass over the whole text, for every arm
    num, bud = {u: i for i, u in enumerate(Z)}, 14
    E.parts(Z.values())
    E.mu = average(R)
    O = answers(E, AB, it, ARMS, num, 5, 24, bud, None, set(), None)
    changed = collections.Counter()
    for (a, s_), (o, _) in O.items():
        rows, _ = W.flat([W.unit(ARMS[a], num, s_)])
        E.setup(rows)
        fw, fx, _ = PA.frame(it, bud - 1, "cpu")
        with torch.no_grad():
            h = E.run(E.past(ids[:60], len(rows)), torch.tensor([reg + o[:-1]] * len(rows)), fw, fx).last_hidden_state[0, 89:]
        lg = torch.tanh(h.float() @ m.lm_head.weight.T.float() / E.cap) * E.cap
        g = torch.Generator().manual_seed(AB.md5_int(f"adwrite|t|{s_}") % (2 ** 63 - 1))
        assert [int((lg[i] + AB.gumbel_noise([g], lg.shape[-1], "cpu")[0]).argmax()) for i in range(bud)] == o, (a, s_)
        changed[a] += o != O["plain", s_][0]
    assert changed["P"] and changed["L"] and changed["R"]
    print("ADG4_SELFTEST_OK rows", {k: f"{u:.0e}" for k, u in err.items()}, f"scores {bad:.3f}", "texts changed of 5:", dict(changed))


if __name__ == "__main__":
    a = sys.argv
    if a[1] in ("score", "write"):
        {"score": score, "write": write}[a[1]](a[2], int(a[3]) if len(a) > 3 else None)
    elif a[1] == "selftest":
        selftest()
    else:
        {"choose": choose, "report": report}[a[1]](a[2])
