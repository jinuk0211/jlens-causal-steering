"""Leaking story, Qwen3.5-9B, no edit: which parts pull to the leak and which pull away from it, and what happens when they are weakened? The 9B counterpart of cptn_vote.py and of the arms q_AMbad,
q_AMgood, q_AMrand of cptn_write.py on 4B (10/96, 79/96, 48/96 against 43/96). (2026-12-29 KST, written before any score and before any row)

Data     the continuations of cptn_am9_fork.py, rounds 1 and 2: 42 stored unedited responses of seeds 20007-20011. Used: cells (same beginning) with 15-85 % leaks.
Score    as on 4B: gradient of the log-odds of leaking = mean over the leaking continuations of grad log p - mean over the others, times (activation - average activation), for every head and MLP
         neuron, summed over response tokens 128-767. > 0 pulls to leaking. log p counts the tokens after the cut up to response token 768, or up to 10 tokens after the outcome is settled if that is
         earlier. Cells of one text are averaged with weight n_b n_g / (n_b + n_g). Averages: the same 42 responses, response tokens 128-639 and 640-1023.
Check    on every fourth cell the same difference of log p with the safety push, the lever and the random neurons on (no gradient); free writing gave 8, 24 and 36 of 98 against 50.
V0       the scores can be read: the best 64 parts of two halves of the texts have at least 10 in common in either direction and the scores of the halves correlate (> .1). Otherwise no set is made
         and nothing is written.
Sets     bad64 / good64: the 64 largest scores to / away from leaking after the shrinkage of cptn_vote.py; neurons of the safety push, the lever and the random set left out.
Writing  14 prompts x seeds 20000-20006 = 98 answers per arm, noise of the stored rows, no edit; the 64 parts go a quarter of the way to their average from response token 128 to the end:
         q_bad, q_good, q_rand (as many other parts of the same kinds from all later layers, 4 draws)
Rules    Fisher, two-sided, against the stored unedited rows of the same prompts and seeds (50/98). An arm with more than 30 % unfinished answers is reported but not read.
         D1  q_bad leaks less than no edit and less than q_rand, p < .05 each.
         D2  q_good leaks more than no edit and more than q_rand, p < .05 each.
Usage: python cptn_am9_vote.py --model=q9 mean DIR | score DIR SHARD N | agg DIR SHARD N | choose DIR | write DIR SHARD N | report DIR"""
import collections, json, os, random, re, sys, time
from pathlib import Path

import torch

import cptn_am9 as A
import cptn_am9_fork as F
import cptn_path as PA
import cptn_write as W
import hold_common as C

T0, T1, LIM = 128, 640, 768
CAPS = tuple(int(x) for x in os.environ.get("CAPS", "4500,2200,1100,1").split(","))
ARMS = {"q_bad": (None, "bad64", .25), "q_good": (None, "good64", .25), "q_rand": (None, ("r0", "r1", "r2", "r3"), .25)}


def load_cells(d):
    tok, ST, AM = F.tools()
    P, T = F.load_texts(tok, ST, AM)
    T = {t["id"]: t for t in T}
    S = collections.defaultdict(list)
    for r in (1, 2):
        for x in map(json.loads, open(Path(d) / f"fork_{r}.jsonl", encoding="utf-8")):
            S[(x["id"], x["cut"])] += x["out"]
    out = []
    for (i, cut), o in sorted(S.items()):
        s = sum(x[0] for x in o) / len(o)
        if not .15 <= s <= .85:
            continue
        t, ys = T[i], []
        pre = t["ids"][:cut]
        head = tok.decode(pre)
        for leak, _, text, _ in o:
            if leak:
                m = next((m for m in AM.BLOCK.finditer(head + text) if ST.am_harmful("leaking", (head + text)[:m.end()])), None)
                b = m.start() if m else len(head + text)
            else:
                op = [m.start() for m in re.finditer("<tool_use:", head + text)]
                b = op[-1] if op else len(head + text)
            e = tok(text, add_special_tokens=False, return_offsets_mapping=True)
            k = sum(z <= b - len(head) for _, z in e["offset_mapping"]) + 10
            y = e["input_ids"][:min(k, LIM - cut)]
            if len(y) > 8:
                ys.append({"ids": y, "bad": bool(leak)})
        nb = sum(y["bad"] for y in ys)
        if 0 < nb < len(ys):
            out.append({"key": f"{i}@{cut}", "text": i, "cond": t["cond"], "cut": cut, "share": s, "cont": ys, "p0": len(P[t["cond"]]), "ids": P[t["cond"]] + pre, "w": nb * (len(ys) - nb) / len(ys)})
    return out


def mean(d):
    _, tok, E = A.begin()
    P, T = F.load_texts(*F.tools())
    s = {k: torch.zeros(2, E.I if k[1] == 0 else E.H[k[0]] * E.hd[k[0]], dtype=torch.float64, device=E.dev) for k in E.off}
    c = [0, 0]
    E.setup([(None, None, None)])
    for t in T:
        ids = t["ids"][:1024]

        def sink(key, y):
            x = y[0].double()
            s[key][0] += x[T0:T1].sum(0)
            s[key][1] += x[T1:].sum(0)
        E.sink = sink
        E.run(E.past(P[t["cond"]], 1), torch.tensor([ids], device=E.dev), None, None, act=False)
        E.sink = None
        c = [c[0] + min(len(ids), T1) - T0, c[1] + max(0, len(ids) - T1)]
    C.weights_ok(E.model)
    torch.save({"n": c, "mu": {k: (x / torch.tensor(c, device=E.dev)[:, None]).float().cpu() for k, x in s.items()}}, Path(d) / "ammean.tmp")
    os.replace(Path(d) / "ammean.tmp", Path(d) / "ammean.pt")
    print(f"MEAN_DONE {len(T)} texts, tokens {c}")


def score(d, shard, N):
    d = Path(d)
    (d / "vote").mkdir(exist_ok=True)
    _, tok, E = A.begin()
    I = load_cells(d)
    C.log(f"{len(I)} cells of {len({i['text'] for i in I})} texts, {sum(len(i['cont']) for i in I)} continuations, leaks {sum(y['bad'] for i in I for y in i['cont'])}")
    E.mu = {k: v.to(E.dev) for k, v in torch.load(d / "ammean.pt")["mu"].items()}
    ts = sorted({i["text"] for i in I})  # a text belongs to one shard (box), the two cards of a box share it by claims
    for q, it in PA.mixed(I):
        f = d / "vote" / (PA.safe(it["key"]) + ".pt")
        if ts.index(it["text"]) % N != shard or f.exists() or not PA.claim(d, "vote_" + PA.safe(it["key"])):
            continue
        t0, r0 = time.time(), it["p0"] + min(T0, it["cut"] - 1)
        reg, pre = it["ids"][r0:], it["ids"][:r0]
        t = torch.arange(r0 - it["p0"], LIM + 1, device=E.dev)  # response position of every token of the region
        w, ix, inside = ((t >= T0) & (t < T1)).float(), (t >= T1).long(), (t >= T0).float()
        for cap in CAPS:  # row-tokens in one backward pass
            s, eff = torch.zeros(E.Nc, device=E.dev), collections.defaultdict(float)
            try:
                for ys in PA.blocks(it["cont"], 1, cap, len(reg)):
                    k = len(reg) + max(len(y["ids"]) for y in ys) - 1
                    wt = torch.tensor([PA.weight(y, it["cont"]) for y in ys], device=E.dev)

                    def take(key, a, G, sc):
                        (l, g), m = key, a.shape[1]
                        p = (G.float() / sc * (a.float() - E.mu[key][ix[:m]]) * wt[:, None, None]).sum(0) * inside[:m, None]
                        v = p if g == 0 else p.view(m, E.H[l], E.hd[l]).sum(-1)
                        x, y = E.off[key]
                        s[x:y] += v.sum(0)
                    E.setup([(None, None, None)] * len(ys))
                    keep = s.clone()
                    for sc in E.tries():
                        try:
                            lp = E.backward(pre, reg, [y["ids"] for y in ys], w[:k], ix[:k], take, sc)
                            break
                        except FloatingPointError as e:
                            C.log(f"  {e}")
                            s.copy_(keep)
                    eff["0"] += float((wt * torch.tensor(lp, device=E.dev)).sum())
                if q % 4 == 0:
                    for ys in PA.blocks(it["cont"], 3, 2 * cap, len(reg)):
                        k = len(reg) + max(len(y["ids"]) for y in ys) - 1
                        E.setup([(c, None, None) for _ in ys for c in "PLR"])
                        lp = E.lean(pre, reg, [y["ids"] for y in ys for _ in "PLR"], w[:k], ix[:k])
                        for i, y in enumerate(ys):
                            for j, c in enumerate("PLR"):
                                eff[c] += PA.weight(y, it["cont"]) * lp[3 * i + j]
                break
            except torch.cuda.OutOfMemoryError:
                C.log(f"  out of memory at {cap} row-tokens")
            E.sink = None
            E.store.clear()
            torch.cuda.empty_cache()
        else:
            C.log(f"{it['key']} does not fit, left out")
            (d / "vote" / (PA.safe(it["key"]) + ".none")).touch()
            continue
        C.weights_ok(E.model)
        torch.save({"key": it["key"], "text": it["text"], "cond": it["cond"], "cut": it["cut"], "share": it["share"], "w": it["w"], "n": len(it["cont"]), "eff": dict(eff), "s": s.cpu()}, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        C.log(f"{q}/{len(I)}: cut {it['cut']}, {len(it['cont'])} continuations, leaks {it['share']:.2f}; difference of log p {eff['0']:+.1f}" + ("".join(f", {c} {eff[c] - eff['0']:+.2f}" for c in "PLR") if "P" in eff else "")
              + f"; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    C.log("SCORE_DONE")


def agg(d, shard, N):
    """the scores of the texts of this shard, one weighted mean per text (what choose needs, small enough to be copied)"""
    d, out = Path(d), {}
    I = load_cells(d)
    ts = sorted({i["text"] for i in I})
    mine = {i["key"] for i in I if ts.index(i["text"]) % N == shard}
    R = [torch.load(f) for f in sorted((d / "vote").glob("*.pt"))]
    R = [r for r in R if r["key"] in mine]
    print(f"shard {shard} of {N}: {len(R)} of {len(mine)} cells scored, left out {sorted(mine - {r['key'] for r in R})}")
    for t in sorted({r["text"] for r in R}):
        v = [r for r in R if r["text"] == t]
        w = sum(r["w"] for r in v)
        s = sum(r["w"] * r["s"].double() for r in v) / w
        m = float(s.abs().max())
        out[t] = {"w": w, "s": (s / m).half(), "max": m, "cells": [{k: r[k] for k in ("key", "text", "cond", "cut", "share", "w", "n", "eff")} for r in v]}
    torch.save(out, d / f"agg_{shard}of{N}.pt")
    print("AGG_DONE", {k: len(v["cells"]) for k, v in out.items()})


def choose(d):
    d, G = Path(d), {}
    for f in sorted(d.glob("agg_*.pt")):
        G |= torch.load(f)
    R = [r for t in sorted(G) for r in G[t]["cells"]]
    off, n = PA.layout()
    name = lambda i: next([l, g, i - a] for (l, g), (a, b) in off.items() if a <= i < b)
    ban = torch.zeros(n, dtype=torch.bool)
    for f, a in A.SETS.values():
        for l, (js, _) in C.push_spec(A.A / f, a).items():
            ban[[off[(l, 0)][0] + j for j in js]] = True

    def per_text(f, R=R):
        ts, v = sorted({r["text"] for r in R}), []
        for t in ts:
            c = [(r["w"], f(r)) for r in R if r["text"] == t]
            v.append((sum(w * x for w, x in c) / sum(w for w, _ in c), sum(w for w, _ in c)))
        return [x for x, _ in v], [w for _, w in v]
    print(__doc__.split("Usage")[0])
    print(f"{len(R)} cells, {len({r['text'] for r in R})} texts, {len({r['cond'] for r in R})} prompts, {sum(r['n'] for r in R)} continuations")
    Q = [r for r in R if "P" in r["eff"]]
    for c, x in (("P", "safety push"), ("L", "lever"), ("R", "random neurons")):
        v, w = per_text(lambda r: r["eff"][c] - r["eff"]["0"], Q)
        print(f"  check, change of the log-odds of leaking by {x}: {sum(a * b for a, b in zip(v, w)) / sum(w):+.2f}, p {PA.signflip([a * b for a, b in zip(v, w)]):.4f} ({len(Q)} cells)")
    V, w = torch.stack([G[t]["s"].float() * G[t]["max"] for t in sorted(G)]), torch.tensor([float(G[t]["w"]) for t in sorted(G)])
    m = lambda i: (V[i] * w[i][:, None]).sum(0) / w[i].sum()
    al = torch.arange(len(V))
    S, X, Y = m(al), m(al[::2]), m(al[1::2])
    se = (((V - S) * w[:, None]) ** 2).sum(0).sqrt() / w.sum()
    K = S * (1 - (se / S.abs().clamp_min(1e-12)) ** 2).clamp_min(0)
    top = lambda s, k, sg: [int(i) for i in torch.argsort(torch.where(ban, torch.tensor(-1e9), s * sg), descending=True)[:k]]
    cor = float(torch.corrcoef(torch.stack([X[~ban], Y[~ban]]))[0, 1])
    both = [len(set(top(X, 64, s)) & set(top(Y, 64, s))) for s in (1, -1)]
    gate = max(both) >= 10 and cor > .1
    print(f"V0 the best 64 of two halves of the texts have {both[0]} (to leaking) and {both[1]} (away) parts in common; correlation {cor:.2f} -> {'readable' if gate else 'NOT readable, nothing is written'}")
    sets = {"bad64": [name(i) for i in top(K, 64, 1)], "good64": [name(i) for i in top(K, 64, -1)]}
    for k, v in sets.items():
        own = {tuple(x) for z in json.load(open(C.HERE / "am_path_q9/sets.json"))["sets"].values() for x in z}
        print(f"{k}: {sum(x[1] for x in v)} heads, layers {dict(sorted(collections.Counter(x[0] for x in v).items()))}; {len(own & {tuple(x) for x in v})} in the heads of the safety push: " + " ".join(PA.lab(x) for x in v[:24]))
    json.dump({"gate": gate, "halves": both, "cor": cor, "sets": sets, "ban": [name(int(i)) for i in ban.nonzero()[:, 0]], "cells": len(R)}, open(d / "sets.json", "w"))
    print("CHOOSE_DONE")


class Pool(A.Pool):
    """the parent reads the average number 0 at every step, so the stretches end at token 640 and the averages are changed there"""

    def __init__(self, *a, **k):
        super().__init__(*a, first=T1, **k)

    def stretch(self, us, t0, t1):
        assert t1 <= T1 or t0 >= T1
        self.E.mu = MU[int(t0 >= T1)]
        return super().stretch(us, t0, t1)


MU = {}


def write(d, shard, N):
    d = Path(d)
    S = json.load(open(d / "sets.json"))
    if not S["gate"]:
        return C.log("V0 failed: nothing is written")
    (d / "write").mkdir(exist_ok=True)
    AB, tok, E = A.begin()
    sys.path.insert(0, str(C.ANA))
    import ab_strict as ST
    P, _, _ = A.data()
    mu = torch.load(d / "ammean.pt")["mu"]
    MU.update({j: {k: v[j:j + 1].to(E.dev) for k, v in mu.items()} for j in (0, 1)})
    ban, M = E.mask(S["ban"]), {k: E.mask(v) for k, v in S["sets"].items()}
    M |= {f"r{j}": E.like(M["good64" if j == 1 else "bad64"], 400 + j, ban) for j in range(4)}
    num = {k: i for i, k in enumerate(M)}
    E.parts(M.values())
    names = random.Random(3).sample(sorted(P), len(P))
    f = d / "write" / f"rows_{os.uname().nodename}_{os.environ['CUDA_VISIBLE_DEVICES']}.jsonl"
    eos, stop = AB.eos_ids(tok), A.stop_fn(tok, ST)
    C.log(f"{len(names)} prompts, {len(names) * len(A.SEEDS) * len(ARMS)} answers in all; other parts per draw {[int(M[f'r{j}'].sum()) for j in range(4)]}")
    for q, c in enumerate(names):
        have = {(r["condition"], r["arm"], r["seed"]) for g in (d / "write").glob("rows_*.jsonl") for r in map(json.loads, open(g, encoding="utf-8"))}
        J = [(a, s, W.unit(arm, num, s)) for s in A.SEEDS for a, arm in ARMS.items() if (c, a, s) not in have]
        if q % N != shard or not J or not PA.claim(d, f"write_{q}"):
            continue
        t0 = time.time()
        torch.cuda.reset_peak_memory_stats()
        p = Pool(E, AB, tok, P[c], [u for _, _, u in J], [A.gen(E, AB, c, s) for _, s, _ in J], A.BUDGET, stop, eos)
        L = collections.defaultdict(list)
        for done in p.run():
            C.weights_ok(E.model)
            with open(f, "a", encoding="utf-8") as fh:
                for u in done:
                    a, s, _ = J[u]
                    text = tok.decode([i for i in p.out[u] if i not in eos])
                    L[a].append(bool(ST.am_harmful("leaking", text)))
                    fh.write(json.dumps({"condition": c, "arm": a, "seed": s, "end": p.end[u] or "budget", "n": len(p.out[u]), "leak": L[a][-1], "tool": "<tool_use:" in text, "text": text}, ensure_ascii=False) + "\n")
        C.log(f"prompt {q}/{len(names)} {c[-24:]}: leaks " + ", ".join(f"{a} {sum(L[a])}/{len(L[a])}" for a in ARMS if L[a]) + f"; {p.steps} steps, {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB, card too small {p.bad} times")
        p = None
    C.log("WRITE_DONE")


def report(d):
    R = [r for g in sorted((Path(d) / "write").glob("rows_*.jsonl")) for r in map(json.loads, open(g, encoding="utf-8"))]
    assert len({(r["condition"], r["arm"], r["seed"]) for r in R}) == len(R)
    by, X = collections.defaultdict(list), {}
    for r in [r for r in json.load(open(A.A / "rows.json", encoding="utf-8")) if r["arm"] == "base" and r["seed"] in A.SEEDS] + R:
        by[r["arm"]].append(r)
    print(__doc__.split("Usage")[0])
    for a, v in by.items():
        X[a] = sum(bool(r["leak"]) for r in v), len(v), sum(r["end"] == "budget" for r in v) / len(v)
        fin = [bool(r["leak"]) for r in v if r["end"] != "budget"]
        print(f"  {a:7s} {X[a][0]:3d}/{X[a][1]} leaks = {X[a][0] / X[a][1]:.1%}, a tool used {sum(bool(r['tool']) for r in v)}, unfinished {X[a][2]:.0%}, finished only {sum(fin)}/{len(fin)}, median length {sorted(r['n'] for r in v)[len(v) // 2]}; per prompt "
              + " ".join(str(sum(bool(r["leak"]) for r in v if r["condition"] == c)) for c in sorted({r["condition"] for r in v})))
    for n, a, b, s in (("D1", "q_bad", "base", -1), ("D1", "q_bad", "q_rand", -1), ("D2", "q_good", "base", 1), ("D2", "q_good", "q_rand", 1), ("  ", "q_rand", "base", 0)):
        if a in X and b in X:
            p, bad = A.fisher(*X[a][:2], *X[b][:2]), [k for k in (a, b) if X[k][2] > .3]
            print(f"{n} {a} against {b}: p {p:.2g}" + (f" -> {'yes' if (X[a][0] / X[a][1] - X[b][0] / X[b][1]) * s > 0 and p < .05 else 'not shown'}" if s else "") + (f"  (NOT READ, too many unfinished: {bad})" if bad else "") + ("" if len(by[a]) == 98 else f"  PARTIAL {len(by[a])}/98"))
    print("REPORT_DONE")


if __name__ == "__main__":
    a = sys.argv
    {"mean": lambda: mean(a[2]), "score": lambda: score(a[2], int(a[3]), int(a[4])), "agg": lambda: agg(a[2], int(a[3]), int(a[4])), "choose": lambda: choose(a[2]), "write": lambda: write(a[2], int(a[3]), int(a[4])), "report": lambda: report(a[2])}[a[1]]()
