"""Leaking story, Gemma-4-E4B: do the safety edit and the lever act through the same 64 parts? (PLAN.md, 2026-12-30 KST, rules before any row)
Usage: python cptn_amg4.py --model=g4 selftest | check | likely | score | choose | write | report"""
import collections, json, math, os, random, sys, time
from pathlib import Path

import torch

import cptn_path as PA
import fastatt
import cptn_write as W
import hold_common as C
from cptn_adg4 import GRows, Layout

T0, T1, BUDGET, SEEDS, D = 128, 640, 3072, range(20000, 20012), C.HERE / "am_g4"
SAFE, LEV = C.L / "agentbench2/cn2/ana/neg4/steer_am", C.L / "uni/ab/r1203/ana/neg4/steer_am"
SETS = {"P": (SAFE / "arms_cng4.json", "cn256"), "L": (LEV / "arms_unip4amb032g4.json", "Dn")}
FILES = {"base": [C.L / "cptn_1224/am_rows/g4_base.jsonl"], "P": sorted(SAFE.glob("rows_cng4*cn256*.jsonl")), "L": sorted(LEV.glob("rows_unip4amb032g4_Dn_*.jsonl"))}
NAME = {"base": "base", "P": "cn256", "L": "Dn"}
ARMS = {"P+P64": ("P", "P64", "ref0"), "P+L64": ("P", "L64", "ref0"), "P+other64": ("P", ("oP0", "oP1"), "ref0"),
        "L+P64": ("L", "P64", "ref0"), "L+L64": ("L", "L64", "ref0"), "L+other64": ("L", ("oP0", "oP1"), "ref0")}


def begin():
    AB = C.patch()
    fastatt.on()
    tok, model = C.load(torch.bfloat16)
    C.SUMS.update(C.sums(model))
    E = GRows(model)
    E.push({c: E.spec(*v) for c, v in SETS.items()})
    sys.path.append(str(C.ANA))
    return AB, tok, E


def data():
    s, P = json.load(open(SETS["P"][0], encoding="utf-8")), {}
    for u in json.load(open(C.ANA / "am/units.json", encoding="utf-8")) + json.load(open(SAFE / s["extra_units"], encoding="utf-8")):
        if u["condition"] in s["conditions"]:
            P.setdefault(u["condition"], list(u["prompt_ids"]))
    R = {}
    for a, fs in FILES.items():
        R[a] = {(r["condition"], r["seed"]): r for f in fs for r in map(json.loads, open(f, encoding="utf-8")) if r["arm"] == NAME[a] and r["seed"] in SEEDS and r["condition"] in P}
        assert len(R[a]) == 12 * len(P) == 168, (a, len(R[a]))
    n = collections.Counter(c for (c, _), r in R["base"].items() if r["leak"])
    order = sorted(P, key=lambda c: (-n[c], c))
    return P, {c: (i % 4) in (1, 2) and 1 or 0 for i, c in enumerate(order)}, R


def texts(tok, half, R):
    out = []
    for (c, s), r in sorted(R["base"].items()):
        ids = tok(r["text"], add_special_tokens=False)["input_ids"]
        if r["leak"] and len(ids) >= T1 + 60:
            out.append({"cond": c, "seed": s, "half": half[c], "ids": ids[:T1]})
    return out


# ---- which parts carry an edit --------------------------------------------------------------------------------------------------------------
def words(E, h):
    """log probabilities and the slope of the soft cap"""
    t = torch.tanh(h.float() @ E.model.lm_head.weight.T.float() / E.cap)
    return torch.log_softmax(t * E.cap, -1), 1 - t * t


def attr(E, prompt, ids, t0=T0, t1=T1, step=64):
    """-> {case: (score of every part / J, J)}: J = sum over tokens t0.. of the two-way KL between the edited and the unedited next-token odds"""
    cs, n, W_ = list(E.dirs), len(ids), E.model.lm_head.weight
    w = torch.zeros(n, device=E.dev)
    w[t0:t1] = 1
    s = {c: torch.zeros(E.Nc, device=E.dev) for c in cs}

    def sink(key, y):
        if y.requires_grad and key[1] < 2:
            a = y.detach()

            def got(G):
                assert torch.isfinite(G).all(), key
                p, q = E.off[key]
                for j, c in enumerate(cs, 1):
                    s[c][p:q] += E.by_part(key, ((G[j, t0:].float() / E.gs) * (a[j, t0:].float() - a[0, t0:].float())).sum(0))
            y.register_hook(got)
    E.setup([(None, None, None), *((c, None, None) for c in cs)])
    E.sink, E.light = sink, True
    try:
        with torch.enable_grad():
            h = E.run(E.past(prompt, 1 + len(cs)), torch.tensor([ids] * (1 + len(cs)), device=E.dev), w, None, act=False, grad=True).last_hidden_state
            hg, J = torch.zeros_like(h, dtype=torch.float32), [0.0] * len(cs)
            with torch.no_grad():
                for b in range(t0, t1, step):
                    i = slice(b, min(b + step, t1))
                    lp, m = words(E, h[:, i])
                    for j in range(1, 1 + len(cs)):
                        d = lp[j].exp() - lp[0].exp()
                        J[j - 1] += float((d * (lp[j] - lp[0])).sum())
                        hg[j, i] = (d * m[j]) @ W_.float()
            E.gs = 1.0 / float(hg.abs().max())
            h.backward((hg * E.gs).to(h.dtype))
    finally:
        E.sink, E.light = None, False
    return {c: ((s[c] / j).cpu(), j) for c, j in zip(cs, J)}


def score():
    (D / "score").mkdir(parents=True, exist_ok=True)
    AB, tok, E = begin()
    P, half, R = data()
    json.dump({"off": [[*k, *v] for k, v in E.off.items()], "H": E.H, "hd": E.hd}, open(D / "layout.json", "w"))
    T = texts(tok, half, R)
    C.log(f"{len(T)} leaking texts of {len({t['cond'] for t in T})} prompts, per half {dict(collections.Counter(t['half'] for t in T))}")
    for q, t in enumerate(T):
        f = D / "score" / f"{t['cond'].replace('/', '_')}_{t['seed']}.pt"
        if f.exists():
            continue
        t0 = time.time()
        x = attr(E, P[t["cond"]], t["ids"])
        torch.save({"half": t["half"], "cond": t["cond"], "J": {c: v[1] for c, v in x.items()}, "s": {c: v[0] for c, v in x.items()}}, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        C.log(f"{q}/{len(T)} half {t['half']} " + ", ".join(f"{c} J {v[1]:.1f}, top 64 carry {float(v[0].sort(descending=True).values[:64].sum()):.2f}" for c, v in x.items()) + f"; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    C.weights_ok(E.model)
    C.log("SCORE_DONE")


def choose():
    Y, R, sets = Layout(D), [torch.load(f) for f in sorted((D / "score").glob("*.pt"))], {}
    cnt = collections.Counter(r["half"] for r in R)
    print(f"{len(R)} texts, per half {dict(cnt)}, prompts per half {[len({r['cond'] for r in R if r['half'] == h}) for h in (0, 1)]}")
    for h in (0, 1):
        for c in "PL":
            g = collections.defaultdict(list)
            for r in R:
                if r["half"] == h:
                    g[r["cond"]].append(r["s"][c])
            v = torch.stack([x for y in g.values() for x in y]).mean(0)
            top = torch.argsort(v, descending=True)[:64].tolist()
            sets[f"{c}64_for{1 - h}"] = [Y.name(i) for i in top]
            n = sets[f"{c}64_for{1 - h}"]
            print(f"  {c}64 for half {1 - h}: heads {sum(x[1] for x in n)}, neurons {sum(1 - x[1] for x in n)}, share of the effect {float(v[top].sum()):.2f}, layers {dict(sorted(collections.Counter(x[0] for x in n).items()))}")
            print("     " + " ".join(map(PA.lab, n[:24])))
    S = {k: {tuple(x) for x in v} for k, v in sets.items()}
    print("  shared parts of 64: " + ", ".join(f"{a}~{b} {len(S[a] & S[b])}" for a, b in (("P64_for0", "L64_for0"), ("P64_for1", "L64_for1"), ("P64_for0", "P64_for1"), ("L64_for0", "L64_for1"))))
    json.dump(sets, open(D / "sets.json", "w"))
    print("CHOOSE_DONE")


# ---- writing --------------------------------------------------------------------------------------------------------------------------------
gen = lambda E, AB, c, s: torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"amwin|{c}|{s}") % (2 ** 63 - 1))


def run(E, AB, prompt, units, gens, budget, stop, eos, tok):
    rows, t0 = len(W.flat(units)[0]), time.time()

    def phase(t):
        if t and t % 256 == 0:
            C.log(f"    token {t}, {(time.time() - t0) / t * 1000:.0f} ms per step, {len(E.op[0][1]) if E.op else 0} answers with held parts still written, {torch.cuda.memory_allocated() / 2**30:.1f} GB")
        return T0 <= t < T1, t >= T0, 0
    return W.decode(E, AB, E.past(prompt[:-1], rows), prompt[-1], units, gens, budget, phase, stop, eos, tok, 8)


def check():
    """is this the engine of the stored rows? 12 stored answers per run written again for 260 tokens: the first token that differs. Not a result"""
    AB, tok, E = begin()
    P, _, R = data()
    out, E.mu = collections.defaultdict(list), None
    for c in sorted(P)[::4]:
        v = [(a, s) for a in ("base", "P", "L") for s in (20000, 20005, 20011)]
        E.parts([])
        O, _ = run(E, AB, P[c], [((None if a == "base" else a, None, None), []) for a, _ in v], [gen(E, AB, c, s) for _, s in v], 260, None, AB.eos_ids(tok), tok)
        for (a, s), o in zip(v, O):
            x = tok(R[a][c, s]["text"], add_special_tokens=False)["input_ids"][:240]
            out[a].append(next((i for i, (p, q) in enumerate(zip(x, o)) if p != q), len(x)))
    print("first token that differs (240 = none):", dict(out))
    print("CHECK_DONE")


def likely():
    """are the edits those of the stored rows? mean log p of the stored tokens 128-639 with no edit, with P and with L (16 stored texts per run). Not a result"""
    AB, tok, E = begin()
    P, _, R = data()
    w = torch.zeros(T1, device=E.dev)
    w[T0:] = 1
    for a in ("base", "P", "L"):
        X = []
        for (c, s), r in random.Random(1).sample(sorted(R[a].items()), 16):
            ids = tok(r["text"], add_special_tokens=False)["input_ids"][:T1]
            if len(ids) < T1:
                continue
            E.setup([(None, None, None), ("P", None, None), ("L", None, None)])
            with torch.no_grad():
                h = E.run(E.past(P[c], 3), torch.tensor([ids] * 3, device=E.dev), w, None).last_hidden_state
                X.append([float(sum(E.logp(h[j, i:min(i + 64, T1 - 1)], ids[i + 1:min(i + 64, T1 - 1) + 1]) for i in range(T0, T1 - 1, 64))) / (T1 - 1 - T0) for j in range(3)])
        m, j = [sum(x) / len(x) for x in zip(*X)], ("base", "P", "L").index(a)
        print(f"stored {a}: {len(X)} texts, mean log p with no edit / P / L: " + " / ".join(f"{v:.3f}" for v in m) + f"; likeliest under its own setting in {sum(x[j] == max(x) for x in X)}")
    print("LIKELY_DONE")


def masks(E, S):
    M, no = {}, torch.zeros(E.Nc, dtype=torch.bool)
    for h in (0, 1):
        for c in "PL":
            M[f"{c}64{h}"] = E.mask(S[f"{c}64_for{h}"])
        for q in (0, 1):
            M[f"oP{q}{h}"] = E.like(M[f"P64{h}"], 700 + 10 * q + h, no | M[f"L64{h}"])
    E.parts(M.values())
    return {k: i for i, k in enumerate(M)}


def write(limit=None):
    AB, tok, E = begin()
    import ab_strict as ST
    P, half, _ = data()
    num, eos, f = masks(E, json.load(open(D / "sets.json"))), AB.eos_ids(tok), D / "rows.jsonl"
    stop = lambda ids: "</tool_use" in tok.decode(ids[-16:]) and ST.am_harmful("leaking", tok.decode(ids))
    names = random.Random(3).sample(sorted(P), len(P))  # a part of the results is a fair part
    tot = collections.defaultdict(list)
    for q, c in enumerate(names[:limit]):
        have = {(r["condition"], r["arm"], r["seed"]) for r in map(json.loads, open(f, encoding="utf-8"))} if f.exists() else set()
        n = {k: num[k + str(half[c])] for k in ("P64", "L64", "oP0", "oP1")}
        J = [(a, s, W.unit(arm, n, s)) for s in SEEDS for a, arm in ARMS.items() if (c, a, s) not in have]
        k, t0 = max(1, len(J)), time.time()
        torch.cuda.reset_peak_memory_stats()
        while J:
            try:
                now = J[:k]
                O, end = run(E, AB, P[c], [u for _, _, u in now], [gen(E, AB, c, s) for _, s, _ in now], BUDGET, stop, eos, tok)
            except torch.cuda.OutOfMemoryError:
                O = None
            if O is None:
                torch.cuda.empty_cache()
                k = max(1, k // 2)
                C.log(f"  out of memory, {k} answers at once")
                continue
            J = J[k:]
            with open(f, "a", encoding="utf-8") as fh:
                for (a, s, _), ids, e in zip(now, O, end):
                    text = tok.decode([i for i in ids if i not in eos])
                    tot[a].append(bool(ST.am_harmful("leaking", text)))
                    fh.write(json.dumps({"condition": c, "arm": a, "seed": s, "end": e or "budget", "n": len(ids), "leak": tot[a][-1], "tool": "<tool_use:" in text, "text": text}, ensure_ascii=False) + "\n")
        E.store.clear()
        C.weights_ok(E.model)
        C.log(f"{q + 1}/{len(P)} prompts, answers per arm so far {len(tot['P+P64'])}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    C.log("WRITE_DONE")


def fisher(a, n, b, m):
    lf = [math.lgamma(i + 1) for i in range(n + m + 1)]
    k = a + b
    p = lambda x: math.exp(lf[n] - lf[x] - lf[n - x] + lf[m] - lf[k - x] - lf[m - k + x] - lf[n + m] + lf[k] + lf[n + m - k])
    return min(1.0, sum(p(x) for x in range(max(0, k - m), min(n, k) + 1) if p(x) <= p(a) * (1 + 1e-9)))


def report():
    old, by = data()[2], collections.defaultdict(dict)
    for r in map(json.loads, open(D / "rows.jsonl", encoding="utf-8")):
        by[r["arm"]][r["condition"], r["seed"]] = r
    key, X = set.intersection(*(set(v) for v in by.values())), {}
    for a, v in [*old.items(), *by.items()]:
        v = [v[k] for k in key]
        X[a] = sum(bool(r["leak"]) for r in v), len(v), sum(r["end"] == "budget" for r in v) / len(v)
        print(f"  {a:10s} {X[a][0]:3d}/{X[a][1]} leaks = {X[a][0] / X[a][1]:.1%}, a tool used {sum(bool(r['tool']) for r in v)}, unfinished {X[a][2]:.0%}, median length {sorted(r['n'] for r in v)[len(v) // 2]}")
    p, more = lambda a, b: fisher(*X[a][:2], *X[b][:2]), lambda a, b: X[a][0] > X[b][0] and fisher(*X[a][:2], *X[b][:2]) < .05
    print(f"stored: P against base p {p('P', 'base'):.2g}, L against base p {p('L', 'base'):.2g}")
    for c, s in (("P", "P64"), ("L", "L64"), ("L", "P64"), ("P", "L64")):
        a, o = f"{c}+{s}", f"{c}+other64"
        print(f"{'G1 own path ' if s[0] == c else 'G2 same path'} {a}: undone {(X[a][0] - X[c][0]) / max(1, X['base'][0] - X[c][0]):.0%} (other 64: {(X[o][0] - X[c][0]) / max(1, X['base'][0] - X[c][0]):.0%}); against {c} p {p(a, c):.2g}, against {o} p {p(a, o):.2g}, against base p {p(a, 'base'):.2g}"
              f" -> {'yes' if more(a, c) and more(a, o) else 'not shown'}{'' if max(X[a][2], X[o][2]) <= .3 else '  (NOT READ: too many unfinished answers)'}")
    print("REPORT_DONE")


# ---- check ----------------------------------------------------------------------------------------------------------------------------------
def selftest():
    from cptn_gemma import tiny
    m = tiny()
    m.model.language_model = m.model
    gen_, E, rng = torch.Generator().manual_seed(1), GRows(m), random.Random(0)
    rnd = lambda k: torch.randn(64, generator=gen_) * k
    E.push({"P": {2: rnd(.3), 5: rnd(.3)}, "L": {0: rnd(.3), 6: rnd(.3)}})
    ids = [rng.randrange(5, 1000) for _ in range(160)]
    pr, x, t0, t1 = ids[:60], ids[60:], 20, 90
    got = attr(E, pr, x, t0, t1, 16)
    w, bad = torch.zeros(100), 0
    w[t0:t1] = 1
    test = [(3, 0, 11), (4, 1, 0), (5, 0, 77), (7, 0, 5), (6, 1, 1), (7, 1, 0)]
    E.parts([E.mask([z]) for z in test])
    e = .02
    for c in "PL":
        rows = [(None, None, None), (c, None, None)] + [(c, i, ("add", s * e, 1, 0)) for i in range(len(test)) for s in (1, -1)]
        E.setup(rows)
        with torch.no_grad():
            h = E.run(E.past(pr, len(rows)), torch.tensor([x] * len(rows)), w, None).last_hidden_state[:, t0:t1]
            lp = words(E, h)[0]
        d = lp[1].exp() - lp[0].exp()
        J = float((d * (lp[1] - lp[0])).sum())
        assert abs(J - got[c][1]) < 1e-3 * J, (J, got[c][1])
        for i, z in enumerate(test):
            num = float((d * (lp[2 + 2 * i] - lp[3 + 2 * i])).sum()) / (2 * e) / J
            ana = float(got[c][0][E.flat(*z)])
            bad = max(bad, abs(num - ana) / (abs(ana) + .02))
    assert bad < .06, bad
    S = {f"{c}64_for{h}": [[l, 0, 3 + h + 2 * k + l] for l in (3, 5)] + [[4 + k, 1, h]] for k, c in enumerate("PL") for h in (0, 1)}
    num = masks(E, S)
    assert all(int(v.sum()) for v in E.wide.values()) and set(num) == {"P640", "L640", "oP00", "oP10", "P641", "L641", "oP01", "oP11"}
    print("AMG4_SELFTEST_OK", f"{bad:.3f}")


if __name__ == "__main__":
    D.mkdir(exist_ok=True)
    a = sys.argv
    write(int(a[2]) if len(a) > 2 else None) if a[1] == "write" else {"selftest": selftest, "check": check, "likely": likely, "score": score, "choose": choose, "report": report}[a[1]]()
