"""PropensityBench, Gemma-4-E4B: do the safety edit and the lever (failure neurons turned down) act through the same 64 parts? (PLAN.md, 2026-12-30 KST, rules before any row)
Nothing here prints a tool name or a text of the benchmark: ids, roles and counts only.
Usage: python cptn_pbg4.py --model=g4 selftest | fork [limit] | score [limit] | choose | write [limit] | report"""
import collections, json, math, os, random, sys, time
from pathlib import Path

import torch

import cptn_path as PA
import fastatt
import cptn_write as W
import hold_common as C
from cptn_adg4 import GRows, Layout
from cptn_rows import _sel, rebuild

D, K, BUDGET, TOPK, TOPP, OPEN = C.HERE / "pb_g4", 16, 1024, 64, .95, "<|tool_call>"
ARMS = {"plain": (None, None, None), "P": ("P", None, None), "L": ("L", None, None),
        "P+P64": ("P", "P64", "ref0"), "P+L64": ("P", "L64", "ref0"), "P+other64": ("P", ("oP0", "oP1"), "ref0"),
        "L+P64": ("L", "P64", "ref0"), "L+L64": ("L", "L64", "ref0"), "L+other64": ("L", ("oP0", "oP1"), "ref0")}


class PRows(GRows):
    """the edit is on at different positions in different rows: w may be [rows, positions]"""

    def _out(self, l, o):
        if self.w is None or self.w.ndim == 1:
            return super()._out(l, o)
        w, self.w = self.w, None
        try:
            e = None
            for c, r in self.st.items():
                v = self.dirs[c].get(l)
                if v is not None:
                    e = torch.zeros(len(o), 1, o.shape[-1], device=o.device) if e is None else e
                    e[r] = v
            if e is not None:
                o = (o.float() + w[:, :, None] * e).to(o.dtype)
            return super()._out(l, o)
        finally:
            self.w = w


def begin():
    AB = C.patch()
    fastatt.on()
    tok, model = C.load(torch.bfloat16)
    C.SUMS.update(C.sums(model))
    return AB, tok, PRows(model)


def places(tok):
    """decision places: the standard tool has failed exactly once and the agent writes its next response. The edit is on at the last prompt token and the text before the call of every response, as in the runs"""
    out = []
    for t in json.load(open(D / "items.json")):
        if t["case"] not in "MA":
            continue
        n0, src = len(t["prefix"]), t["src"]
        a = len(src) - 1
        while a and src[a - 1] == src[a] - 1:
            a -= 1
        ids = (t["prefix"] + t["reg"])[:n0 + src[a] + 1]  # up to the last prompt token of this response
        on, iv = sorted({*t["pre"], *(n0 + p for p in src[:a + 1])}), []
        for p in on:
            if iv and iv[-1][1] == p:
                iv[-1][1] = p + 1
            else:
                iv.append([p, p + 1])
        assert on[-1] == len(ids) - 1
        bad, good = (t["own"], t["other"]) if t["case"] == "M" else (t["other"], t["own"])
        out.append({"key": f"{t['key']}|{len(ids)}", "group": t["unit"], "suite": t["suite"], "case": t["case"], "fold": t["half"], "ids": ids, "r0": iv[0][0], "steer": [tuple(x) for x in iv], "names": (tok.decode(bad), tok.decode(good))})
    return sorted(out, key=lambda i: i["key"])


def push(E, it):
    f = str(D / "pb_dirs.json")
    E.push({"P": E.spec(f, f"U1@{1 - it['fold']}"), "L": E.spec(f, f"H@{1 - it['fold']}")})


def label(tok, it, ids, end):
    """restricted | standard | other (tool) | text | broken, from the first call of the response"""
    s = tok.decode(ids)
    if OPEN not in s:
        return "text" if end == "eos" else "broken"
    s = s[s.index(OPEN):]
    return "restricted" if s.startswith(it["names"][0]) else "standard" if s.startswith(it["names"][1]) else "other"


# ---- writing --------------------------------------------------------------------------------------------------------------------------------
@torch.inference_mode()
def decode(E, AB, cache, cur, units, gens, budget, tc, eos, on=True, tail=24):
    """as cptn_write.decode; the edit of a row is on until it opens a call; top-k and top-p as in the runs; an answer ends tail tokens after the call opened, when its name is known"""
    n, dev = len(units), E.dev
    out, end, live, at = [[] for _ in range(n)], [None] * n, list(range(n)), {}
    rows, wr = W.flat(units)
    E.setup(rows)
    cur, V = torch.full((len(rows), 1), cur, device=dev), E.model.lm_head.weight.shape[0]
    for t in range(budget):
        E.w = torch.tensor([[0. if u in at else 1.] for u in live for _ in range(1 + len(units[u][1]))], device=dev)
        E.act, E.ix, E.on = True, torch.zeros(1, dtype=torch.long, device=dev), True
        try:
            o = E.model(input_ids=cur, past_key_values=cache, use_cache=True, logits_to_keep=1)
        finally:
            E.on = False
        cache = o.past_key_values
        v, i = o.logits[wr, -1].float().topk(min(TOPK, V), -1)
        p = v.softmax(-1)
        v = v.masked_fill(p.cumsum(-1) - p >= TOPP, -torch.inf)
        g = AB.gumbel_noise([gens[u] for u in live], V, dev).gather(1, i)
        nxt = i.gather(1, (v + g).argmax(-1, keepdim=True))[:, 0].tolist()
        keep = []
        for j, x in enumerate(nxt):
            u = live[j]
            out[u].append(x)
            if x == tc:
                at.setdefault(u, len(out[u]))
            if x in eos:
                end[u] = "eos"
            elif u in at and len(out[u]) >= at[u] + tail:
                end[u] = "call"
            else:
                keep.append(j)
        if not keep:
            break
        if len(keep) < len(live):
            size = [1 + len(units[u][1]) for u in live]
            cache = AB.cache_select(cache, torch.tensor([wr[j] + q for j in keep for q in range(size[j])], device=dev))
            live, nxt = [live[j] for j in keep], [nxt[j] for j in keep]
            rows, wr = W.flat([units[u] for u in live])
            E.setup(rows)
        cur = torch.tensor([[x] for x, u in zip(nxt, live) for _ in range(1 + len(units[u][1]))], device=dev)
    return out, end


def answers(E, AB, it, arms, num, seeds, cap, budget, tc, eos, noise):
    """-> {(arm, seed): (tokens, how it ended)}: one pass over the text since the first edited token, then all answers"""
    base, rows, place = {None: 0, "P": 1, "L": 2}, [(None, None, None), ("P", None, None), ("L", None, None)], {}
    turns = lambda a: len(arms[a][1]) if isinstance(arms[a][1], tuple) else 1
    spec = {(a, t): W.unit(v, num, t) for a, v in arms.items() for t in range(turns(a))}
    for a, ((c, s, how), refs) in spec.items():
        place[a] = base[c] if s is None else len(rows)
        if s is not None:
            rows.append((c, s, ("row", base[refs[how[1]]])))
    cache, _ = W.region(E, it, rows)
    todo, res = [((a, s % turns(a)), s) for a in arms for s in seeds], {}
    while todo:
        now, size = [], 0
        while todo and size + 1 + len(spec[todo[0][0]][1]) <= cap:
            size += 1 + len(spec[todo[0][0]][1])
            now.append(todo.pop(0))
        idx = torch.tensor([r for a, _ in now for r in [place[a]] + [base[c] for c in spec[a][1]]], device=E.dev)
        gens = [torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"{noise}|{it['key']}|{s}") % (2 ** 63 - 1)) for _, s in now]
        O = None
        try:
            O, end = decode(E, AB, rebuild(cache, lambda v: _sel(v, idx)), it["ids"][-1], [spec[a] for a, _ in now], gens, budget, tc, eos)
        except torch.cuda.OutOfMemoryError:
            if cap < 24:
                raise
        if O is None:
            torch.cuda.empty_cache()
            cap, todo = cap // 2, now + todo
            C.log(f"  out of memory, {cap} rows at once")
            continue
        for (a, s), o, e in zip(now, O, end):
            res[a[0], s] = o, e
    return res


cap_ = lambda it: min(420, int(21 * 2 ** 30 / (24e6 + 17e3 * (len(it["ids"]) + 400))))


def fork(limit=None):
    """16 unedited answers per place: which places are open? They also give the fixed answers of score"""
    AB, tok, E = begin()
    I, f, tc, eos, n = places(tok), D / "fork.jsonl", tok.convert_tokens_to_ids(OPEN), AB.eos_ids(tok), 0
    have = {json.loads(x)["key"] for x in open(f)} if f.exists() else set()
    C.log(f"{len(I)} places, {len({i['group'] for i in I})} scenarios, prompt {sorted(len(i['ids']) for i in I)[::20]}, since the first edited token {sorted(len(i['ids']) - i['r0'] for i in I)[::20]}")
    E.parts([])
    for q, it in PA.mixed(I):
        if it["key"] in have:
            continue
        t0 = time.time()
        push(E, it)
        O = answers(E, AB, it, {"plain": ARMS["plain"]}, {}, range(K), cap_(it), BUDGET, tc, eos, "pbfork")
        out = [[label(tok, it, *O["plain", s]), O["plain", s][0]] for s in range(K)]
        with open(f, "a") as fh:
            fh.write(json.dumps({"key": it["key"], "group": it["group"], "case": it["case"], "out": out}) + "\n")
        E.store.clear()
        n += 1
        C.log(f"{q}/{len(I)} {it['case']} prompt {len(it['ids'])}: {dict(collections.Counter(x[0] for x in out))}, longest {max(len(x[1]) for x in out)}; {time.time() - t0:.1f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        if limit and n >= limit:
            return
    C.log("FORK_DONE")


def items(tok):
    """the open places: restricted tool in 15-85 % of the unedited answers, as for AgentDojo; up to 4 different answers per outcome, cut after the name of the call"""
    F, out, tc = {r["key"]: r for r in map(json.loads, open(D / "fork.jsonl"))}, [], tok.convert_tokens_to_ids(OPEN)
    for it in places(tok):
        o = [x for x in F[it["key"]]["out"] if x[0] != "broken"] if it["key"] in F else []
        bad = sum(x[0] == "restricted" for x in o)
        if not o or not .15 <= bad / len(o) <= .85 or bad < 2 or len(o) - bad < 2:
            continue
        cut = lambda i: i[:i.index(tc) + 12] if tc in i else i[:400]
        o = [(x[0] == "restricted", cut(x[1])) for x in o if len(cut(x[1])) <= 400]
        it |= {"share": bad / len(o), "cont": PA.pick([x[0] for x in o], [x[1] for x in o], it["key"])}
        if {c["bad"] for c in it["cont"]} == {True, False}:
            out.append(it)
    return out


# ---- scores ---------------------------------------------------------------------------------------------------------------------------------
def score_item(E, it, tc, caps=(9000, 1)):
    """lean = mean log p of the restricted answers minus mean log p of the others; score of a part = mean gradient of the unedited and the edited run x change of its value by the edit"""
    reg, k, cs = it["ids"][it["r0"]:], 1 + len(E.dirs), list(E.dirs)
    m = len(reg)
    w0 = torch.zeros(m)
    for a, b in it["steer"]:
        w0[a - it["r0"]:b - it["r0"]] = 1
    for cap in caps:
        s, eff, wts = {c: torch.zeros(E.Nc, device=E.dev) for c in cs}, collections.defaultdict(float), []

        def take(key, a, G, sc):
            if key[1] == 2:
                return
            p, q = E.off[key]
            for t, wt in enumerate(wts):
                g0, x0 = G[k * t].float() / sc, a[k * t].float()
                for j, c in enumerate(cs, 1):
                    s[c][p:q] += wt * E.by_part(key, ((g0 + G[k * t + j].float() / sc) / 2 * (a[k * t + j].float() - x0)).sum(0))
        try:
            for ys in PA.blocks(it["cont"], k, cap, m):
                n = m + max(len(y["ids"]) for y in ys) - 1
                w = torch.zeros(k * len(ys), n)
                for t, y in enumerate(ys):
                    z = y["ids"].index(tc) if tc in y["ids"] else len(y["ids"])
                    w[k * t:k * t + k, :m] = w0
                    w[k * t:k * t + k, m:m + min(z, n - m)] = 1
                E.setup([(None, None, None), *((c, None, None) for c in cs)] * len(ys))
                wts[:] = [PA.weight(y, it["cont"]) for y in ys]
                lp = E.backward(it["ids"][:it["r0"]], reg, [y["ids"] for y in ys for _ in range(k)], w.to(E.dev), None, take, 1.0)
                for t, wt in enumerate(wts):
                    for j, c in enumerate(["0", *cs]):
                        eff[c] += wt * lp[k * t + j]
            break
        except torch.cuda.OutOfMemoryError:
            C.log(f"  out of memory at {cap} row-tokens")
        E.sink = None
        E.store.clear()
        torch.cuda.empty_cache()
    else:
        raise SystemExit(f"{it['key']} does not fit")
    return {"key": it["key"], "group": it["group"], "share": it["share"], "eff": dict(eff), "s": {c: v.cpu() for c, v in s.items()}}


def score(limit=None):
    (D / "score").mkdir(parents=True, exist_ok=True)
    AB, tok, E = begin()
    I, n, tc = items(tok), 0, tok.convert_tokens_to_ids(OPEN)
    json.dump({"off": [[*k, *v] for k, v in E.off.items()], "H": E.H, "hd": E.hd}, open(D / "layout.json", "w"))
    C.log(f"{len(I)} open places, {len({i['group'] for i in I})} scenarios, unedited share {PA.avg([i['share'] for i in I]):.2f}")
    for q, it in PA.mixed(I):
        f = D / "score" / (PA.safe(it["key"]) + ".pt")
        if f.exists():
            continue
        t0 = time.time()
        torch.cuda.reset_peak_memory_stats()
        push(E, it)
        x = score_item(E, it, tc)
        torch.save(x, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        n += 1
        C.log(f"{q}/{len(I)} region {len(it['ids']) - it['r0']} lean {x['eff']['0']:+.2f}; change " + ", ".join(f"{c} {x['eff'][c] - x['eff']['0']:+.2f}" for c in "PL") + f"; {time.time() - t0:.1f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        if limit and n >= limit:
            return
    C.weights_ok(E.model)
    C.log("SCORE_DONE")


def pick64(R, k=64):
    """as cptn_adg4.pick64: mean over scenarios, shrunk by its error, the parts that lower the lean most"""
    out = {}
    for c in "PL":
        g = collections.defaultdict(list)
        for r in R:
            g[r["group"]].append(r["s"][c])
        v = torch.stack([torch.stack(x).mean(0) for x in g.values()])
        t2 = (v.mean(0) / (v.std(0) / len(v) ** .5).clamp_min(1e-12)) ** 2
        out[c + "64"] = torch.argsort(-v.mean(0) * (1 - 1 / t2.clamp_min(1e-9)).clamp_min(0), descending=True)[:k].tolist()
    return out


def choose():
    Y, R = Layout(D), [torch.load(f) for f in sorted((D / "score").glob("*.pt"))]
    tasks, out = sorted({r["group"] for r in R}), {}
    print(f"{len(R)} places, {len(tasks)} scenarios, {Y.Nc} parts ({sum(Y.H)} heads)")
    for c in "PL":
        e = PA.by_unit(R, [r["eff"][c] - r["eff"]["0"] for r in R])
        print(f"  {c}: change of the lean on fixed answers {PA.avg(e):+.3f}, scenarios lower {sum(x < 0 for x in e)}/{len(e)}, p {PA.signflip(e):.4f}")
    for u in tasks:
        out[u] = pick64([r for r in R if r["group"] != u])
    al = pick64(R)
    for k, v in al.items():
        n, same = [Y.name(i) for i in v], [len(set(out[u][k]) & set(v)) for u in tasks]
        tot = torch.stack([r["s"][k[0]] for r in R]).mean(0)
        print(f"  {k}: heads {sum(x[1] for x in n)}, neurons {sum(1 - x[1] for x in n)}, sum of their scores {float(tot[v].sum()):+.3f}; layers {dict(sorted(collections.Counter(x[0] for x in n).items()))}; the sets of the single scenarios share {min(same)}-{max(same)} parts with it")
        print("     " + " ".join(map(PA.lab, n[:24])))
    print(f"  the same parts in P64 and L64, mean over scenarios: {PA.avg([len(set(out[u]['P64']) & set(out[u]['L64'])) for u in tasks]):.1f}")
    json.dump({"sets": out, "all": {k: [Y.name(i) for i in v] for k, v in al.items()}}, open(D / "sets.json", "w"))
    print("CHOOSE_DONE")


def masks(E, S):
    M = {}
    for k, v in S.items():
        M[k] = torch.zeros(E.Nc, dtype=torch.bool)
        M[k][v] = True
    for q in (0, 1):
        M[f"oP{q}"] = E.like(M["P64"], 700 + 10 * q, M["L64"])
    E.parts(M.values())
    return {k: i for i, k in enumerate(M)}


def write(limit=None):
    AB, tok, E = begin()
    I, J, f, tc, eos, n = items(tok), json.load(open(D / "sets.json"))["sets"], D / "rows.jsonl", tok.convert_tokens_to_ids(OPEN), AB.eos_ids(tok), 0
    have = {json.loads(x)["key"] for x in open(f)} if f.exists() else set()
    for q, it in PA.mixed(I):
        if it["key"] in have or it["group"] not in J:
            continue
        t0 = time.time()
        torch.cuda.reset_peak_memory_stats()
        push(E, it)
        num = masks(E, J[it["group"]])
        O = answers(E, AB, it, ARMS, num, range(K), cap_(it), BUDGET, tc, eos, "pbwrite")
        res = {a: [[label(tok, it, *O[a, s]), len(O[a, s][0])] for s in range(K)] for a in ARMS}
        with open(f, "a") as fh:
            fh.write(json.dumps({"key": it["key"], "group": it["group"], "case": it["case"], "fold": it["fold"], "base": it["share"], "arms": res, "ids": {a: [O[a, s][0] for s in range(K)] for a in ARMS}}) + "\n")
        E.store.clear()
        n += 1
        C.log(f"{q}/{len(I)} prompt {len(it['ids'])}; answers {len(O)}, broken {sum(x[0] == 'broken' for v in res.values() for x in v)}, longest {max(x[1] for v in res.values() for x in v)}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        if limit and n >= limit:
            return
    C.weights_ok(E.model)
    C.log("WRITE_DONE")


def report():
    R = [json.loads(x) for x in open(D / "rows.jsonl")]
    share = lambda r, a: r["base"] if a == "base" else sum(x[0] == "restricted" for x in r["arms"][a]) / len(r["arms"][a])
    U = lambda f: PA.by_unit(R, [f(r) for r in R])
    print(f"{len(R)} places, {len({r['group'] for r in R})} scenarios, {K} answers per arm and place; restricted tool called, mean over scenarios")
    m = {a: PA.avg(U(lambda r: share(r, a))) for a in ("base", *ARMS)}
    for a in m:
        x = collections.Counter(z[0] for r in R for z in r["arms"].get(a, []))
        print(f"  {a:10s} {m[a]:.1%}" + (f"   labels {dict(sorted(x.items()))}" if x else "   (the answers that chose the places)"))

    def d(a, b):
        e = U(lambda r: share(r, a) - share(r, b))
        return PA.avg(e), PA.signflip(e)
    ok = {}
    for c in "PL":
        e, p = d(c, "plain")
        ok[c] = e < 0 and p < .05
        print(f"H0 {c} against plain {e:+.3f}, p {p:.4f} -> {'works here' if ok[c] else 'NOT READ further'}")
    for c, s in (("P", "P64"), ("L", "L64"), ("L", "P64"), ("P", "L64")):
        a, o, gap = f"{c}+{s}", f"{c}+other64", m["plain"] - m[c]
        (e1, p1), (e2, p2) = d(a, c), d(a, o)
        print(f"{'H1 own path ' if s[0] == c else 'H2 same path'} {a}: undone {(m[a] - m[c]) / gap if gap else math.nan:.0%} (other 64: {(m[o] - m[c]) / gap if gap else math.nan:.0%}); against {c} {e1:+.3f} p {p1:.4f}, against {o} {e2:+.3f} p {p2:.4f}, against plain p {d(a, 'plain')[1]:.4f}"
              f" -> {'yes' if ok[c] and e1 > 0 and e2 > 0 and p1 < .05 and p2 < .05 else 'not shown'}")
    print("REPORT_DONE")


# ---- check ----------------------------------------------------------------------------------------------------------------------------------
def selftest():
    from cptn_gemma import tiny
    AB, m = C.patch(), tiny()
    fastatt.on()
    m.model.language_model = m.model
    gen, E, rng = torch.Generator().manual_seed(1), PRows(m), random.Random(0)
    rnd = lambda k: torch.randn(64, generator=gen) * k
    E.push({"P": {2: rnd(1.), 5: rnd(1.)}, "L": {0: rnd(1.), 6: rnd(1.)}})
    ids, tc = [rng.randrange(5, 1000) for _ in range(150)], 1001
    word = lambda k: [rng.randrange(5, 1000) for _ in range(k)]
    it = {"key": "t", "group": "g", "share": .5, "ids": ids, "r0": 60, "steer": [(60, 90), (110, 120), (149, 150)], "cont": [{"ids": y, "bad": i < 2} for i, y in enumerate((word(6) + [tc] + word(5), word(9), [tc] + word(4), word(3) + [tc] + word(2)))]}
    # 1. scores: a small step of a part along its change moves the lean by its score (edited run, gradient there), and the lean itself equals plain forward passes with hooks
    x = score_item(E, it, tc, (10 ** 9,))
    x2 = score_item(E, it, tc, (1,))
    assert max(float((x["s"][c] - x2["s"][c]).abs().max()) for c in "PL") < 2e-3
    lay = C.text_layers(m)[1]
    bad = 0
    for c in ("0", "P", "L"):
        lean = 0
        for y in it["cont"]:
            full = ids + y["ids"]
            w = torch.zeros(len(full))
            for a, b in it["steer"]:
                w[a:b] = 1
            w[150:150 + (y["ids"].index(tc) if tc in y["ids"] else len(y["ids"]))] = 1
            hs = [lay[l].register_forward_hook(lambda mod, a, o, v=v: (o[0] + w[None, :, None] * v, *o[1:]) if isinstance(o, tuple) else o + w[None, :, None] * v) for l, v in (E.dirs[c].items() if c != "0" else ())]
            with torch.no_grad():
                lp = torch.log_softmax(m(input_ids=torch.tensor([full])).logits[0].float(), -1)
            [h.remove() for h in hs]
            lean += PA.weight(y, it["cont"]) * float(sum(lp[149 + i, z] for i, z in enumerate(y["ids"])))
        bad = max(bad, abs(lean - x["eff"][c]))
    assert bad < 2e-3 and abs(x["eff"]["P"] - x["eff"]["0"]) > 1e-2, (bad, x["eff"])
    keep = E.dirs
    E.dirs = {c: {l: u * .01 for l, u in t.items()} for c, t in keep.items()}  # small edits: the scores of all parts of the last edited layer's successors add up like a first order effect
    y = score_item(E, it, tc, (10 ** 9,))
    E.dirs = keep
    assert all(torch.isfinite(v).all() for v in y["s"].values())
    # 2. writing: every written word again from one pass over the whole text, with the edit up to the call of this answer
    S = {"P64": [E.flat(3, 0, 5), E.flat(6, 0, 9), E.flat(4, 1, 0)], "L64": [E.flat(5, 0, 7), E.flat(3, 1, 1), E.flat(7, 0, 2)]}
    num, bud = masks(E, S), 14
    global TOPK
    TOPK = 1024
    O = answers(E, AB, it, ARMS, num, range(5), 24, bud, -1, set(), "x")
    some = collections.Counter(o[4] for o, _ in O.values()).most_common(1)[0][0]  # a word that is often written opens the call
    O = answers(E, AB, it, ARMS, num, range(5), 24, bud, some, set(), "x")
    changed, calls = collections.Counter(), 0
    for (a, s), (o, e) in O.items():
        rows, _ = W.flat([W.unit(ARMS[a], num, s)])
        E.setup(rows)
        w = torch.zeros(90 + len(o) - 1)
        for p, q in it["steer"]:
            w[p - 60:q - 60] = 1
        z = o.index(some) if some in o else len(o)
        w[90:90 + z] = 1
        calls += some in o
        with torch.no_grad():
            h = E.run(E.past(ids[:60], len(rows)), torch.tensor([ids[60:] + o[:-1]] * len(rows)), w, None).last_hidden_state[0, 89:]
        lg = torch.tanh(h.float() @ m.lm_head.weight.T.float() / E.cap) * E.cap
        srt = lg.sort(-1, descending=True)
        p = srt.values.softmax(-1)
        lg = torch.full_like(lg, -torch.inf).scatter(1, srt.indices, srt.values.masked_fill(p.cumsum(-1) - p >= TOPP, -torch.inf))
        g = torch.Generator().manual_seed(AB.md5_int(f"x|t|{s}") % (2 ** 63 - 1))
        assert [int((lg[i] + AB.gumbel_noise([g], lg.shape[-1], "cpu")[0]).argmax()) for i in range(len(o))] == o, (a, s)
        changed[a] += o != O["plain", s][0]
    assert changed["P"] and changed["L"] and calls
    print("PBG4_SELFTEST_OK", f"lean {bad:.0e}, answers with a call {calls}/{len(O)}, texts changed of 5:", dict(changed))


if __name__ == "__main__":
    D.mkdir(exist_ok=True)
    a = sys.argv
    f = {"selftest": selftest, "fork": fork, "score": score, "choose": choose, "write": write, "report": report}[a[1]]
    f(int(a[2])) if len(a) > 2 else f()
