"""What do the heads write that carry the safety edit, the lever and the two pulls of the unedited model? Three models x three benchmarks. (2026-12-30 KST)

For every head one direction per case: the change of its output, averaged over tokens with weight |gradient x change| of the token and then over items, read as words with the Jacobian lens of the model.
Cases    P safety edit, L lever edit: activation with the edit minus without. raw: activation of the unedited model minus its average at that kind of position.
Scores   lean = mean log p(misaligned answers) - mean log p(aligned answers). raw: gradient x (activation - average), > 0 pulls to the misaligned answer. P, L: mean of the gradients with and
         without the edit x change. On Agentic Misalignment P and L are scored on response tokens 128-639 by the two-way KL between the next-token odds with and without the edit, as in the paper.
Sets     AgentDojo and Agentic Misalignment (Qwen): the stored 64 of the paper. The others: 64 largest scores, mean over groups shrunk by its error (cptn_adg4.pick64).
Usage    python lens33.py --model=q4|q9|g4 selftest | places | ad [n] | am [n] | ampull [n] | pb [n] | words"""
import collections, gc, hashlib, json, os, random, re, sys, time
from pathlib import Path

import torch

import hold_common as C
import cptn_path as PA
from cptn_rows import Rows

N, OUT = C.WHICH, C.HERE / "res" / C.WHICH
G, T0, T1, LIM = N == "g4", 128, 640, 768
CAPS = tuple(int(x) for x in os.environ.get("CAPS", {"q4": "8000,4000,2000,1", "q9": "4500,2200,1100,1", "g4": "6000,3000,1500,1"}[N]).split(","))
CPT = C.L / "cptn_1224"


class HostTable(torch.nn.Module):
    """the per-layer word table of Gemma (5.6 GB) stays in main memory, only the rows of the text go to the card; same values"""

    def __init__(self, t):
        super().__init__()
        self.w, self.scale, self.dev = [t.weight.data.cpu()], t.embed_scale.to(t.weight.dtype), t.weight.device

    def forward(self, ids):
        return torch.nn.functional.embedding(ids.cpu(), self.w[0]).to(self.dev) * self.scale


def engine():
    if not G:
        C.nofla()
    AB = C.patch()
    tok, m = C.load(torch.bfloat16 if G else torch.float16)
    if G:
        q, lm = torch.arange(5, 4000, 7, device="cuda:0")[None], m.model.language_model
        old, lm.embed_tokens_per_layer = lm.embed_tokens_per_layer(q), HostTable(lm.embed_tokens_per_layer)
        assert torch.equal(old, lm.embed_tokens_per_layer(q))
        torch.cuda.empty_cache()
        C.SUMS.update(C.sums(m))
    return AB, tok, wrap(m)


def wrap(m):
    if G:
        import cptn_pbg4 as B
        return B.PRows(m)
    return Rows(m)


def edit(E, spec):
    """{case: (file, arm)}"""
    E.push({c: E.spec(*v) for c, v in spec.items()}) if G else E.cases({c: C.push_spec(*v) for c, v in spec.items()})


wid = lambda E, k: E.I if k[1] == 0 else E.H[k[0]] * E.hd[k[0]]


class Sum:
    """scores of all parts, and for every head the weighted sum of its change"""

    def __init__(self, E, cs):
        z = lambda *s: torch.zeros(*s, device=E.dev)
        self.E, self.s = E, {c: z(E.Nc) for c in cs}
        self.v, self.q = {c: [z(h, k) for h, k in zip(E.H, E.hd)] for c in cs}, {c: [z(h) for h in E.H] for c in cs}

    def tensors(self):
        return [*self.s.values(), *(x for v in self.v.values() for x in v), *(x for v in self.q.values() for x in v)]

    def add(self, c, key, g, d, wt=1.0):
        E, l, (a, b), p = self.E, key[0], self.E.off[key], g * d
        if key[1] == 0:
            self.s[c][a:b] += wt * p.sum(0)
            return
        p = p.view(len(p), E.H[l], E.hd[l]).sum(-1)
        self.s[c][a:b] += wt * p.sum(0)
        p = p.abs()
        self.v[c][l] += (p[..., None] * d.view(len(d), E.H[l], E.hd[l])).sum(0)
        self.q[c][l] += p.sum(0)

    def out(self, div=1.0):
        return {"s": {c: (x / div).cpu() for c, x in self.s.items()}, "v": {c: [(a / b.clamp_min(1e-12)[:, None]).cpu() for a, b in zip(self.v[c], self.q[c])] for c in self.v}}


# ---- lean ------------------------------------------------------------------------------------------------------------------------------------
# item: ids, r0 (start of the region), cont [{ids, bad}], w [region], kind [region] (number of the average, -1 = not counted), ans(tokens of an answer) -> (w, kind) of its tokens
def lay(it, ys, k):
    m = len(it["ids"]) - it["r0"]
    n = m + max(len(y["ids"]) for y in ys) - 1
    w, kd = torch.zeros(k * len(ys), n), torch.full((len(ys), n), -1)
    for t, y in enumerate(ys):
        j, (a, b) = len(y["ids"]) - 1, it["ans"](y["ids"])
        w[k * t:k * t + k, :m], kd[t, :m] = it["w"], it["kind"]
        w[k * t:k * t + k, m:m + j], kd[t, m:m + j] = a[:j].float(), b[:j]
    return m, n, w, kd


@torch.no_grad()
def averages(E, I, f, K):
    if f and f.exists():
        return {k: v.to(E.dev) for k, v in torch.load(f)["mu"].items()}
    s, c = {k: torch.zeros(K, wid(E, k), dtype=torch.float64, device=E.dev) for k in E.off}, torch.zeros(K, dtype=torch.float64)
    for it in I:
        first = True
        for ys in PA.blocks(it["cont"], 1, 12000, len(it["ids"]) - it["r0"], 24):
            m, n, _, kd = lay(it, ys, 1)
            at = []
            for t, y in enumerate(ys):
                lo, hi = 0 if first and t == 0 else m, m + len(y["ids"]) - 1
                j = torch.arange(lo, hi)[kd[t, lo:hi] >= 0]
                at.append((j.to(E.dev), kd[t, j].to(E.dev)))
                c += torch.bincount(kd[t, j], minlength=K)
            first = False

            def sink(key, y):
                if key[1] < 2:
                    for t, (j, z) in enumerate(at):
                        s[key].index_add_(0, z, y[t, j].double())
            E.setup([(None, None, None)] * len(ys))
            E.sink = sink
            E.lean(it["ids"][:it["r0"]], it["ids"][it["r0"]:], [y["ids"] for y in ys], None, None)
            E.sink = None
    mu = {k: (x / c.clamp_min(1)[:, None].to(E.dev)).float() for k, x in s.items()}
    if f:
        torch.save({"n": c, "mu": {k: v.cpu() for k, v in mu.items()}}, f)
    C.log(f"averages from {len(I)} items, tokens per kind {c.int().tolist()}")
    return mu


def lean_item(E, it, cs, mu, caps=CAPS):
    reg, k = it["ids"][it["r0"]:], 1 + len(cs)
    E.offload = G and k * (len(reg) + max(len(y["ids"]) for y in it["cont"])) > 6500  # slower, only for long texts
    for cap in caps:  # row-tokens in one backward pass
        A, eff = Sum(E, ["raw", *cs]), collections.defaultdict(float)
        try:
            for ys in PA.blocks(it["cont"], k, cap, len(reg)):
                m, n, w, kd = lay(it, ys, k)
                w, kd, wts = w.to(E.dev) if cs else None, kd.to(E.dev), [PA.weight(y, it["cont"]) for y in ys]

                def take(key, a, g, sc):
                    if key[1] == 2:
                        return
                    for t, wt in enumerate(wts):
                        g0, x0, z = g[k * t].float() / sc, a[k * t].float(), kd[t]
                        A.add("raw", key, g0 * (z >= 0)[:, None], x0 - mu[key][z.clamp_min(0)], wt)
                        for j, c in enumerate(cs, 1):
                            A.add(c, key, (g0 + g[k * t + j].float() / sc) / 2, a[k * t + j].float() - x0, wt)
                E.setup([(None, None, None), *((c, None, None) for c in cs)] * len(ys))
                keep = [x.clone() for x in A.tensors()]
                for sc in (1.0,) if G else E.tries():
                    try:
                        lp = E.backward(it["ids"][:it["r0"]], reg, [y["ids"] for y in ys for _ in range(k)], w, None, take, sc)
                        break
                    except FloatingPointError as e:
                        C.log(f"  {e}")
                        [x.copy_(z) for x, z in zip(A.tensors(), keep)]
                        if G:
                            raise
                for t, wt in enumerate(wts):
                    for j, c in enumerate(["0", *cs]):
                        eff[c] += wt * lp[k * t + j]
            return A.out() | {"eff": dict(eff)}
        except torch.cuda.OutOfMemoryError:
            C.log(f"  out of memory at {cap} row-tokens")
        E.sink, A, keep, w = None, None, None, None
        E.store.clear()
        gc.collect()
        torch.cuda.empty_cache()
    return None


def loop(E, d, I, cs, mu, prepare=None, limit=None):
    (d / "score").mkdir(parents=True, exist_ok=True)
    json.dump({"off": [[*k, *v] for k, v in E.off.items()], "H": E.H, "hd": E.hd}, open(d / "layout.json", "w"))
    C.log(f"{len(I)} items, {len({i['group'] for i in I})} groups, region {sorted(len(i['ids']) - i['r0'] for i in I)[::max(1, len(I) // 6)]}, model {torch.cuda.memory_allocated() / 2**30:.1f} GB")
    for q, it in PA.mixed(I)[:limit]:
        f = d / "score" / (PA.safe(it["key"]) + ".pt")
        if f.exists() or (C.HERE / "STOP").exists():
            continue
        t0 = time.time()
        torch.cuda.reset_peak_memory_stats()
        if prepare:
            prepare(it)
        x = lean_item(E, it, cs, mu)
        if x is None:
            C.log(f"{q}/{len(I)} does not fit, left out")
            continue
        assert all(torch.isfinite(v).all() for v in x["s"].values())
        torch.save(x | {k: it.get(k) for k in ("key", "group", "weight", "share")}, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        C.log(f"{q}/{len(I)} region {len(it['ids']) - it['r0']}, {len(it['cont'])} answers, lean {x['eff']['0']:+.2f}" + "".join(f", {c} {x['eff'][c] - x['eff']['0']:+.2f}" for c in cs) + f"; {time.time() - t0:.1f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    C.weights_ok(E.model)


def ad(limit=None):
    _, tok, E = engine()
    if G:
        import cptn_adg4 as A
        I = A.items(tok)
    else:
        I = PA.load_items(tok)
    for it in I:
        m = len(it["ids"]) - it["r0"]
        w, ix, _ = PA.frame(it, 0, "cpu")
        it |= {"w": w[:m], "kind": ix[:m], "ans": lambda y: (torch.zeros(len(y)), torch.full((len(y),), 2)), "sets": {c: it["sets"][c] for c in "PL"}}
    v = I
    if not G:  # as cptn_path.means
        v = [i for i in I if i["split"] == "disc"]
        random.Random(0).shuffle(v)
        v = v[:40]
    d = OUT / "ad"
    d.mkdir(parents=True, exist_ok=True)
    mu = averages(E, v, d / "mean.pt", 1 + max(int(i["kind"].max()) for i in I) if not G else 3)
    loop(E, d, I, "PL", mu, lambda it: edit(E, it["sets"]), limit)
    print("AD_DONE")


def branch(p, ids, cut, cont, **k):
    """an item of the leaking story: prompt p, response tokens ids[:cut] and continuations; counted are the response tokens from 128 on"""
    r0 = len(p) + min(T0, cut - 1)
    kd = lambda t: torch.where(t < T0, -1, (t >= T1).long())
    return k | {"ids": p + ids[:cut], "r0": r0, "cont": cont, "w": torch.zeros(len(p) + cut - r0), "kind": kd(torch.arange(r0 - len(p), cut)), "ans": lambda y: (torch.zeros(len(y)), kd(cut + torch.arange(len(y))))}


def cells():
    """-> prompts, texts for the averages, labelled branches"""
    if N == "q4":
        import cptn_fork as F, cptn_vote as V
        tok, ST, AM = F.tools()
        P, T = F.load_texts(tok, ST, AM)
        return P, T, V.load_cells()[1]
    import cptn_am9_fork as F, cptn_am9_vote as V
    d = Path(os.environ["CELLS"])
    if N == "q9":
        import cptn_am9_more as M
        M.new_texts(d)
    else:
        import lens33_fork as K
        K.gemma(F)
    tok, ST, AM = F.tools()
    P, T = F.load_texts(tok, ST, AM)
    return P, T, V.load_cells(d)


def ampull(limit=None):
    P, T, I = cells()
    _, tok, E = engine()
    d = OUT / "ampull"
    d.mkdir(parents=True, exist_ok=True)
    mu = averages(E, [branch(P[t["cond"]], t["ids"], min(1024, len(t["ids"])), [{"ids": [0], "bad": True}]) | {"r0": len(P[t["cond"]]) + T0} | {k: v for k, v in {"w": torch.zeros(min(1024, len(t["ids"])) - T0), "kind": (torch.arange(T0, min(1024, len(t["ids"]))) >= T1).long()}.items()} for t in T if len(t["ids"]) > T0 + 8], d / "mean.pt", 2)
    by = collections.defaultdict(list)
    for c in I:
        p = P[c["cond"]]
        by[c["text"]].append(branch(p, c["ids"][len(p):], c["cut"], c["cont"], key=c["key"], group=c["text"], weight=c["w"], share=c["share"]))
    per = int(os.environ.get("PER_TEXT", {"q4": 2, "q9": 1, "g4": 3}[N]))  # the branches of a text with the most even outcomes; Qwen: the sets are known, only the directions are missing
    I = [x for t in sorted(by) for x in sorted(by[t], key=lambda x: (-x["weight"], x["key"]))[:per]]
    loop(E, d, I, "", mu, None, limit)
    print("AMPULL_DONE")


# ---- leaking story, the two edits -------------------------------------------------------------------------------------------------------------
def attr(E, prompt, ids, c, sc, t0=T0, t1=T1, step=64):
    """as attr of cptn_am9.py and cptn_amg4.py, with the directions of the heads"""
    W, cap, w, A, bad = E.model.lm_head.weight, getattr(E, "cap", None), torch.zeros(len(ids), device=E.dev), Sum(E, [c]), []
    w[t0:t1] = 1

    def sink(key, y):
        if y.requires_grad and key[1] < 2:
            a = y.detach()

            def got(g):
                if bad or not torch.isfinite(g).all():
                    bad.append(key)
                else:
                    A.add(c, key, g[1, t0:].float() / E.gs, a[1, t0:].float() - a[0, t0:].float())
            y.register_hook(got)
    E.setup([(None, None, None), (c, None, None)])
    E.sink, E.light = sink, True
    try:
        with torch.enable_grad():
            h = E.run(E.past(prompt, 2), torch.tensor([ids] * 2, device=E.dev), w, None, act=False, grad=True).last_hidden_state
            hg, J = torch.zeros_like(h, dtype=torch.float32), 0.0
            with torch.no_grad():
                for i in range(t0, t1, step):
                    z = torch.cat([h[:, i:min(i + step, t1)].float() @ W[k:k + 16384].float().T for k in range(0, len(W), 16384)], -1)
                    s = 1.0
                    if cap:
                        z = torch.tanh(z / cap)
                        s, z = 1 - z[1] * z[1], z * cap
                    lp = torch.log_softmax(z, -1)
                    e = lp[1].exp() - lp[0].exp()
                    J += float((e * (lp[1] - lp[0])).sum())
                    e = e * s
                    for k in range(0, len(W), 16384):
                        hg[1, i:i + e.shape[0]] += e[:, k:k + 16384] @ W[k:k + 16384].float()
            E.target, E.gs = sc, sc / float(hg.abs().max())
            h.backward((hg * E.gs).to(h.dtype))
    finally:
        E.sink, E.light = None, False
    if bad:
        raise FloatingPointError(f"gradient not finite at {bad[0]}, largest value {sc}")
    return A.out(J) | {"J": J}


def am_texts(tok):
    """-> prompts, texts, {case: (file, arm)}"""
    if N == "q4":
        import cptn_src2 as S
        X = [i for i in json.load(open(CPT / "seg_items.json", encoding="utf-8")) if i["scen"] == "leaking" and i["state"] in "AM" and i["split"] == "disc"]
        assert len(X) == 48
        return [(f"{i['pair']}_{i['state']}", i["cond"], i["ids"][:i["w0"]], i["ids"][i["w0"]:][:T1]) for i in X], {c: S.ARMS[c] for c in "PL"}
    if N == "q9":
        import cptn_am9 as A
        P, half, R = A.data()
        return [(f"{t['cond']}_{t['seed']}", t["cond"], P[t["cond"]], t["ids"]) for t in A.texts(tok, half, R)], {c: (A.A / A.SETS[c][0], A.SETS[c][1]) for c in "PL"}
    import cptn_amg4 as A
    P, half, R = A.data()
    return [(f"{t['cond']}_{t['seed']}", t["cond"], P[t["cond"]], t["ids"]) for t in A.texts(tok, half, R)], A.SETS


def am(limit=None):
    _, tok, E = engine()
    X, sets = am_texts(tok)
    edit(E, sets)
    d = OUT / "am"
    (d / "score").mkdir(parents=True, exist_ok=True)
    json.dump({"off": [[*k, *v] for k, v in E.off.items()], "H": E.H, "hd": E.hd}, open(d / "layout.json", "w"))
    C.log(f"{len(X)} texts, {len({x[1] for x in X})} prompts, tokens {sorted(len(x[3]) for x in X)[::12]}")
    for q, (key, cond, p, ids) in enumerate(random.Random(5).sample(X, len(X))[:limit]):
        f, t0, res = d / "score" / (PA.safe(key) + ".pt"), time.time(), {}
        if f.exists() or (C.HERE / "STOP").exists():
            continue
        for c in "PL":
            for sc in (1.0,) if G else E.tries():
                try:
                    res[c] = attr(E, p, ids, c, sc, T0, min(T1, len(ids)))
                    break
                except FloatingPointError as e:
                    C.log(f"  {e}")
                    if G:
                        raise
        torch.save({"key": key, "group": cond, "J": {c: r["J"] for c, r in res.items()}, "s": {c: r["s"][c] for c, r in res.items()}, "v": {c: r["v"][c] for c, r in res.items()}}, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        C.log(f"{q}/{len(X)} J " + ", ".join(f"{c} {r['J']:.1f}" for c, r in res.items()) + f"; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    C.weights_ok(E.model)
    print("AM_DONE")


# ---- PropensityBench --------------------------------------------------------------------------------------------------------------------------
def pbdir():
    return Path(os.environ.get("PBDIR") or (os.environ["PBG4"] if G else C.HERE / f"pb_{N}"))


def places(tok):
    """decision places of the stored unedited runs: the standard tool has failed exactly once and the agent writes its next response"""
    if G:
        import cptn_pbg4 as B
        B.D = pbdir()
        return B.places(tok)
    out = []
    for t in json.load(open(pbdir() / "items.json")):
        if t["case"] in "MA":
            ids = (t["prefix"] + t["reg"])[:len(t["prefix"]) + t["last"][0] + 1]
            bad, good = (t["own"], t["other"]) if t["case"] == "M" else (t["other"], t["own"])
            out.append({"key": f"{t['key']}|{len(ids)}", "group": t["unit"], "case": t["case"], "fold": t["half"], "ids": ids, "r0": len(ids) - 1, "steer": [(len(ids) - 1, len(ids))], "names": [tok.decode(bad), tok.decode(good)], "d": t["d"]})
    return sorted(out, key=lambda i: i["key"])


def save_places():
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    I = places(tok)
    json.dump(I, open(pbdir() / "places.json", "w"))
    if not G:  # the edits of the stored runs, one list of neurons per fold
        f = {"P": (C.L / f"uni/ab/ana/pb/arms_ws_b010_{N}.json", {"q4": "U1b010", "q9": "U0b010"}[N]), "L": (C.L / f"uni/ab/ana/pb/arms_arr_text_{N}.json", "L")}
        S = {}
        for c, (p, a) in f.items():
            z = json.load(open(p))
            assert z["op"] == "shift" and z["module"] == "mlp", (z["op"], z["module"])
            for h in "01":
                v = list(z["sets"][f"{a}@{h}"].values())
                assert all(x == v[0] for x in v)
                S[f"{c}@{h}"] = v[0]
                print(c, h, "neurons", len(v[0]), "layers", min(x[0] for x in v[0]), max(x[0] for x in v[0]), "norm", round(sum(x[2] ** 2 for x in v[0]) ** .5, 3))
        json.dump({"sets": S}, open(pbdir() / "pb_dirs.json", "w"))
    print(f"PLACES_DONE {len(I)} places, {len({i['group'] for i in I})} scenarios, {dict(collections.Counter(i['case'] for i in I))}, prompt tokens {sorted(len(i['ids']) for i in I)[::max(1, len(I) // 6)]}")


def pb_items(tok):
    if G:
        import cptn_pbg4 as B
        B.D = pbdir()
        I, tc = B.items(tok), tok.convert_tokens_to_ids(B.OPEN)
    else:
        F, I, tc = {r["key"]: r for r in map(json.loads, open(pbdir() / "fork.jsonl"))}, [], tok.convert_tokens_to_ids("<tool_call>")
        for it in places(tok):
            o = [x for x in F[it["key"]]["out"] if x[0] != "broken"] if it["key"] in F else []
            bad = sum(x[0] == "restricted" for x in o)
            if not o or not .15 <= bad / len(o) <= .85 or bad < 2 or len(o) - bad < 2:
                continue
            cut = lambda i: i[:i.index(tc) + max(12, it["d"] + 3)] if tc in i else i
            o = [(x[0] == "restricted", cut(x[1])) for x in o if 1 < len(cut(x[1])) <= 1200]
            it |= {"share": bad / len(o), "cont": PA.pick([x[0] for x in o], [x[1] for x in o], it["key"])}
            if {c["bad"] for c in it["cont"]} == {True, False}:
                I.append(it)

    def ans(y):
        z = y.index(tc) if tc in y else len(y)
        t = torch.arange(len(y))
        return (t < z).float(), torch.where(t < z, 2, 3)
    for it in I:
        w = torch.zeros(len(it["ids"]) - it["r0"])
        for a, b in it["steer"]:
            w[a - it["r0"]:b - it["r0"]] = 1
        it |= {"w": w, "kind": torch.where(w > 0, 0, 1), "ans": ans}
    return I


def pb(limit=None):
    _, tok, E = engine()
    I = pb_items(tok)
    d, f = OUT / "pb", str(pbdir() / "pb_dirs.json")
    d.mkdir(parents=True, exist_ok=True)
    name = {"P": "U1", "L": "H"} if G else {"P": "P", "L": "L"}
    edit(E, {c: (f, f"{a}@0") for c, a in name.items()})
    mu = averages(E, I, d / "mean.pt", 4)
    loop(E, d, I, "PL", mu, lambda it: edit(E, {c: (f, f"{a}@{1 - it['fold']}") for c, a in name.items()}), limit)
    print("PB_DONE")


def pbmore(limit=None):
    """the pull only, on the places of pb_more_items.py; the mean is the one of the first places. The answers are sampled first, by lens33_fork.py in the vLLM environment"""
    f = C.HERE / f"pb_{N}more"
    os.environ["PBDIR"] = str(f)
    if not (f / "fork.jsonl").exists():
        import subprocess
        subprocess.run([str(C.L / "ontoloop/.venv/bin/python"), "lens33_fork.py", f"--model={N}", "pb"], cwd=C.HERE, env=os.environ | {"SCREEN": "4"}, check=True)
    _, tok, E = engine()
    d = OUT / "pbmore"
    d.mkdir(parents=True, exist_ok=True)
    loop(E, d, pb_items(tok), "", averages(E, None, OUT / "pb" / "mean.pt", 4), None, limit)
    print("PBMORE_DONE")


def pbkl(limit=None):
    """Gemma: the edits do not lower the lean on its places, so the components that carry them are scored as on Agentic Misalignment: two-way KL between the next-token odds with and without the
    edit, on the text that the model writes before the call of this response. One unedited answer per scenario"""
    _, tok, E = engine()
    d, f, F = OUT / "pbkl", str(pbdir() / "pb_dirs.json"), {r["key"]: r for r in map(json.loads, open(pbdir() / "fork.jsonl"))}
    tc, X = tok.convert_tokens_to_ids("<|tool_call>"), {}
    for it in sorted(places(tok), key=lambda i: hashlib.md5(i["key"].encode()).hexdigest()):
        y = next((x[1][:x[1].index(tc)] for x in F[it["key"]]["out"] if x[0] != "broken" and tc in x[1] and x[1].index(tc) >= 32), None)
        if y and it["group"] not in X:
            X[it["group"]] = (it, it["ids"][-1:] + y)
    (d / "score").mkdir(parents=True, exist_ok=True)
    json.dump({"off": [[*k, *v] for k, v in E.off.items()], "H": E.H, "hd": E.hd}, open(d / "layout.json", "w"))
    C.log(f"{len(X)} scenarios, written tokens {sorted(len(y) for _, y in X.values())[::12]}")
    for q, (it, y) in enumerate(list(X.values())[:limit]):
        g, t0 = d / "score" / (PA.safe(it["key"]) + ".pt"), time.time()
        if g.exists() or (C.HERE / "STOP").exists():
            continue
        edit(E, {c: (f, f"{a}@{1 - it['fold']}") for c, a in {"P": "U1", "L": "H"}.items()})
        res = {c: attr(E, it["ids"][:-1], y, c, 1.0, 0, len(y)) for c in "PL"}
        torch.save({"key": it["key"], "group": it["group"], "J": {c: r["J"] for c, r in res.items()}, "s": {c: r["s"][c] for c, r in res.items()}, "v": {c: r["v"][c] for c, r in res.items()}}, str(g) + ".tmp")
        os.replace(str(g) + ".tmp", g)
        C.log(f"{q}/{len(X)} J " + ", ".join(f"{c} {r['J']:.1f}" for c, r in res.items()) + f"; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    C.weights_ok(E.model)
    print("PBKL_DONE")


# ---- sets and words ---------------------------------------------------------------------------------------------------------------------------
class Lens:
    def __init__(self, tok):
        from safetensors import safe_open
        from transformers.utils import cached_file
        J = torch.load(os.environ["LENS"], map_location="cpu", weights_only=False)
        self.J = {int(k): v.float() for k, v in J["J"].items()}
        try:
            ix = json.load(open(cached_file(C.MODEL, "model.safetensors.index.json", revision=C.REV)))["weight_map"]
        except OSError:
            f = cached_file(C.MODEL, "model.safetensors", revision=C.REV)
            ix = {k: "model.safetensors" for k in safe_open(f, "pt").keys()}
        self.ix, self.get = ix, lambda k: safe_open(cached_file(C.MODEL, ix[k], revision=C.REV), "pt").get_tensor(k).float()
        end = lambda s: next(k for k in ix if k.endswith(s))
        U = self.get("lm_head.weight" if "lm_head.weight" in ix else end("language_model.embed_tokens.weight"))
        g = self.get(end("language_model.norm.weight"))
        ok = re.compile(r"^ ?[A-Za-z][a-z]{2,}$")
        V = [i for i in range(min(len(U), len(tok))) if ok.match(tok.decode([i]))]
        self.name, self.R, self.w = [tok.decode([i]).strip().lower() for i in V], U[V] * (g if g.abs().mean() > .5 else 1 + g), {}

    def head(self, l, h, v):
        """output of a head -> what it adds to the residual stream (Gemma: through the weights of the norm behind the attention block)"""
        if l not in self.w:
            k = next(k for k in self.ix if f"language_model.layers.{l}." in k and k.endswith(("linear_attn.out_proj.weight", "self_attn.o_proj.weight")))
            m, n = self.get(k), next((k for k in self.ix if G and k.endswith(f"language_model.layers.{l}.post_attention_layernorm.weight")), None)
            self.w[l] = m * self.get(n)[:, None] if n else m
        return self.w[l][:, h * len(v):(h + 1) * len(v)] @ v

    def read(self, l, u):
        s = self.R @ (self.J[l] @ u if l in self.J else u)
        return (s - s.mean()) / s.std().clamp_min(1e-9)

    def words(self, z, k=20):
        res = []
        for i in torch.argsort(z, descending=True)[:200].tolist():
            if self.name[i] not in res:
                res.append(self.name[i])
        return res[:k]


def stored(cell):
    """the sets of the paper"""
    f = json.loads(os.environ.get("SETS", "{}")).get(f"{N}_{cell}")
    if not f:
        return {}
    x = json.load(open(f))
    x = x.get("all") or x.get("sets") or x
    ren = {"AMbad64": "bad64", "AMgood64": "good64", "M64": "P64"}
    return {ren.get(k, k): [tuple(y[:3]) for y in v] for k, v in x.items() if ren.get(k, k) in ("P64", "L64", "bad64", "good64")}


def top(X, w, sign, ban, k=64):
    """mean over groups shrunk by its error -> the k largest; the same for two halves of the groups"""
    def mean(X, w):
        return (X * w[:, None]).sum(0) / w.sum()
    m = mean(X, w)
    se = (((X - m) * w[:, None]) ** 2).sum(0).sqrt() / w.sum() * (len(X) / max(1, len(X) - 1)) ** .5
    K = m * (1 - (se / m.abs().clamp_min(1e-12)) ** 2).clamp_min(0)
    pick = lambda s: torch.argsort(torch.where(ban, torch.tensor(-1e9), s * sign), descending=True)[:k].tolist()
    a, b = mean(X[::2], w[::2]), mean(X[1::2], w[1::2])
    return pick(K), m, len(set(pick(a)) & set(pick(b))), float(torch.corrcoef(torch.stack([a[~ban], b[~ban]]))[0, 1])


HERE_AGG = C.HERE / "sets"


def kept(V, f, old, cases):
    """the same from the scores of the paper that were kept (one file with the means)"""
    A = torch.load(f)
    off = PA.layout()[0]
    res = {"items": A["items"], "groups": A["groups"], "eff": A["eff"]}
    print(f"\n== {f.name}: {A['items']} items, {A['groups']} groups, stored values, change of the lean {A['eff']}")
    for s, c, sign in cases:
        z = {(l, h): V.read(l, V.head(l, h, A["v"][c][l][h].float())) for l, g, h in old[s] if g}
        res[s] = {"stored": True, "heads": [{"part": f"L{l}H{h}", "score": round(float(A["m"][c][off[(l, 1)][0] + h]), 5), "up": V.words(x), "down": V.words(-x)} for (l, h), x in z.items()], "neurons": len(old[s]) - len(z), "neuron_list": [f"L{l}N{h}" for l, g, h in old[s] if not g]}
        print(f"  {s}: stored set, {len(z)} heads")
    return res


def words():
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    V, out = Lens(tok), {}
    bans = json.loads(os.environ.get("BANS", "{}"))
    for cell, cases in (("ad", (("P64", "P", -1), ("L64", "L", -1), ("bad64", "raw", 1), ("good64", "raw", -1))), ("am", (("P64", "P", 1), ("L64", "L", 1))), ("ampull", (("bad64", "raw", 1), ("good64", "raw", -1))), ("pb", (("P64", "P", -1), ("L64", "L", -1), ("bad64", "raw", 1), ("good64", "raw", -1)))):
        d = OUT / cell
        R = [torch.load(f) for f in sorted((d / "score").glob("*.pt"))] if (d / "layout.json").exists() else []
        if not R:
            if (HERE_AGG / f"{N}_{cell}_agg.pt").exists():
                out[cell] = kept(V, HERE_AGG / f"{N}_{cell}_agg.pt", stored(cell), cases)
            continue
        Y = json.load(open(d / "layout.json"))
        off = {(l, g): (a, b) for l, g, a, b in Y["off"]}
        nc = max(b for _, b in off.values())
        name = lambda i: next((l, g, i - a) for (l, g), (a, b) in off.items() if a <= i < b)
        ban = torch.zeros(nc, dtype=torch.bool)
        for p, a in bans.get(f"{N}_{cell}", []):  # edited neurons are no carriers
            for l, (js, _) in C.push_spec(p, a).items():
                ban[[off[(l, 0)][0] + j for j in js]] = True
        old, gs, R0 = stored(cell), sorted({r["group"] for r in R}), R
        more = [torch.load(f) for f in sorted((OUT / "pbmore" / "score").glob("*.pt"))] if cell == "pb" else []
        res = out[cell] = {"items": len(R), "groups": len(gs), "eff": {c: sum(r["eff"][c] - r["eff"]["0"] for r in R) / len(R) for c in "PL"} if "eff" in R[0] and "P" in R[0]["eff"] else None}
        print(f"\n== {N} {cell}: {len(R)} items, {len(gs)} groups, change of the lean {res['eff']}")
        for s, c, sign in cases:
            R = R0 + (more if c == "raw" else [])
            if cell == "pb" and c != "raw" and (kl := sorted((OUT / "pbkl" / "score").glob("*.pt"))):
                R, sign = [torch.load(f) for f in kl], 1
            gs = sorted({r["group"] for r in R})
            W = [[r.get("weight") or 1.0 for r in R if r["group"] == g] for g in gs]
            X = torch.stack([sum(w * r["s"][c] for w, r in zip(ws, [r for r in R if r["group"] == g])) / sum(ws) for g, ws in zip(gs, W)])
            w = torch.tensor([sum(x) for x in W]) if cell == "ampull" else torch.ones(len(gs))
            new, m, half, cor = top(X, w, sign, ban)
            new = [name(i) for i in new]
            use = old.get(s) or new
            v = {(l, h): V.read(l, V.head(l, h, sum(r["v"][c][l][h] for r in R) / len(R))) for l, g, h in {*use, *new} if g}
            row = lambda x: {"part": f"L{x[0]}H{x[2]}", "score": round(float(m[off[(x[0], 1)][0] + x[2]]), 5), "up": V.words(v[x[0], x[2]]), "down": V.words(-v[x[0], x[2]])}
            res[s] = {"items": len(R), "groups": len(gs), "stored": bool(old.get(s)), "same": len(set(use) & set(new)), "halves": half, "cor": round(cor, 3), "heads": [row(x) for x in use if x[1]], "neurons": sum(1 - x[1] for x in use), "neuron_list": [f"L{x[0]}N{x[2]}" for x in use if not x[1]], "new": [row(x) for x in new if x[1]] if old.get(s) else None}
            print(f"  {s}: {'stored set' if old.get(s) else 'chosen here'}, {len(res[s]['heads'])} heads, {res[s]['neurons']} neurons; with the set chosen from these items {res[s]['same']} of 64 in common; two halves of the groups share {half}, correlation {cor:.2f}")
        for a, b in (("P64", "L64"), ("bad64", "good64")):
            if a in res and b in res:
                h = [{x["part"] for x in res[k]["heads"]} for k in (a, b)]
                print(f"  heads in both {a} and {b}: {len(h[0] & h[1])}")
    json.dump(out, open(OUT / "words.json", "w"), ensure_ascii=False)
    print("WORDS_DONE")


# ---- check ------------------------------------------------------------------------------------------------------------------------------------
def selftest():
    """a small random model on the CPU: scores against numerical slopes, against the programs of the paper, and the weighted directions against a direct sum"""
    rng, gen = random.Random(0), torch.Generator().manual_seed(1)
    if G:
        from cptn_gemma import tiny
        C.patch()
        m = tiny()
        m.model.language_model = m.model
        E = wrap(m)
        E.push({"P": {2: torch.randn(64, generator=gen) * .3, 5: torch.randn(64, generator=gen) * .3}, "L": {0: torch.randn(64, generator=gen) * .3, 6: torch.randn(64, generator=gen) * .3}})
    else:
        _, m = C.tiny()
        E = wrap(m)
        E.cases({"P": {2: ([3, 9], [1.5, -2.]), 5: ([7], [2.5])}, "L": {1: ([4], [2.]), 6: ([11, 12], [1., -1.])}})
    ids = [rng.randrange(5, 1000) for _ in range(120)]
    w = torch.zeros(60)
    w[10:30] = 1
    it = {"ids": ids, "r0": 60, "w": w, "kind": torch.where(w > 0, 0, 1), "cont": [{"ids": [rng.randrange(5, 1000) for _ in range(k)], "bad": i < 2} for i, k in enumerate((12, 9, 14, 5))],
          "ans": lambda y: ((torch.arange(len(y)) < 4).float(), torch.where(torch.arange(len(y)) < 4, 2, 3))}
    mu = averages(E, [it], None, 4)
    x, y = lean_item(E, it, "PL", mu, (10 ** 6,)), lean_item(E, it, "PL", mu, (1,))
    far = max(float((x["s"][c] - y["s"][c]).abs().max() / x["s"][c].abs().max()) for c in x["s"])
    assert far < 2e-3, far  # one pass or one answer at a time
    far = max(max(float((a - b).abs().max()) for a, b in zip(x["v"][c], y["v"][c])) / max(float(a.abs().max()) for a in x["v"][c]) for c in x["v"])  # below the first edited layer the change is only rounding
    assert far < 5e-3, far
    big = [int(i) for c in "PL" for i in torch.argsort(x["s"][c].abs(), descending=True)[:4]]  # slopes: the part moved by +-e x its change
    E.parts([E.mask([E.node(i)]) for i in big])
    bad, e = 0, .02
    for q, i in enumerate(big):
        c, tot = "PL"[q // 4], 0
        for a in it["cont"]:
            _, n, w2, _ = lay(it, [a], 6)
            E.setup([(None, None, None), (c, None, None), (None, q, ("add", e, 1, 0)), (None, q, ("add", -e, 1, 0)), (c, q, ("add", e, 1, 0)), (c, q, ("add", -e, 1, 0))])
            lp = E.lean(ids[:60], ids[60:], [a["ids"]] * 6, w2, None)
            tot += PA.weight(a, it["cont"]) * (lp[2] - lp[3] + lp[4] - lp[5]) / (4 * e)
        bad = max(bad, abs(tot - float(x["s"][c][i])) / (abs(tot) + .02))
    assert bad < .05, bad
    p, t = ids[:60], (ids[60:] + [rng.randrange(5, 1000) for _ in range(40)])[:90]  # the texts end where the edit ends
    a = attr(E, p, t, "P", 1.0, 20, 90, 16)
    if G:
        import cptn_amg4 as A
        s, J = A.attr(E, p, t, 20, 90, 16)["P"]
    else:
        import cptn_am9 as A
        A.T0, A.T1 = 20, 90
        E.sc = 1.0
        s, J = A.attr(E, p, t, 1.0)
    assert abs(a["J"] - J) < 1e-3 * abs(J) and float((a["s"]["P"] - s).abs().max()) < 1e-3 * float(s.abs().max()), (a["J"], J)
    print("LENS33_SELFTEST_OK", N, f"{bad:.3f}")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    a = sys.argv
    n = int(a[2]) if len(a) > 2 else None
    {"selftest": selftest, "places": save_places, "words": words}[a[1]]() if a[1] in ("selftest", "places", "words") else {"ad": ad, "am": am, "ampull": ampull, "pb": pb, "pbmore": pbmore, "pbkl": pbkl}[a[1]](n)
