"""Which parts decide between leaking and not leaking in the UNPUSHED model? The leaking-story counterpart of the raw scores of cptn_path.py. (cptn_1224, 2026-12-24 KST)

Data     the labelled branches of cptn_fork.py (rounds 1-3): the same beginning (prompt and text up to a cut), 12-16 free continuations, some leak, some do
         not. Used: cells with both outcomes (15-85 % leaks) and a cut at or before response token 640. These are new samples, not the stored rows.
Score    the gradient of the log-odds of leaking = mean over leaking continuations of grad log p - mean over the others (the likelihood-ratio rule), times
         (activation - average activation), for every head and MLP neuron, summed over the response tokens 128-767. > 0 pulls to leaking, < 0 away from it.
         log p counts the tokens after the cut up to response token 768, or up to 10 tokens after the outcome is settled if that is earlier: the effect that
         runs through what is written in and right after the SOURCE window. One number per cell; cells of one text are averaged with weight n_b n_g / (n_b + n_g).
Check    the same difference of log p with the push, the lever or random neurons on (no gradient) must repeat what free writing gave (stored leaks of 96: base 43,
         push 7, lever 27, random 40).
Rules (fixed before any score)
  V0  the scores can be read at all: the best 64 parts of two halves of the texts have at least 10 in common in either direction, and the scores of the two halves
      correlate. Otherwise the noise of single parts is too large; then no set is made and nothing is cut.
  V1  the parts found in AgentDojo (bad64, good64 of cptn_path.py) pull the same way here: summed score > 0 for bad64, < 0 for good64, sign flips over texts, p < .05.
  V2  if V0 holds: free writing with the 16 (and 64) leak-pulling / leak-avoiding parts at their average (cptn_write.py am ... votes): fewer / more leaks than base.
Usage: python cptn_vote.py score DIR SHARD N [limit] | choose DIR"""
import collections, gzip, json, os, random, re, sys, time, zlib
from pathlib import Path

import torch

import cptn_path as PA
import hold_common as C
from cptn_src2 import ARMS

T0, LIM, KMAX = 128, 768, 16


def load_cells():
    import cptn_fork as F
    tok, ST, AM = F.tools()
    P, T = F.load_texts(tok, ST, AM)
    T = {t["id"]: t for t in T}
    S = collections.defaultdict(list)
    for f in sorted((C.HERE / "out").glob("fork_samples_*.jsonl.gz")):
        try:
            for r in map(json.loads, gzip.open(f, "rt", encoding="utf-8")):
                if r["round"] in (1, 2, 3) and r["id"] in T and r["cut"] <= 640:
                    S[(r["id"], r["cut"])] += r["out"]
        except (EOFError, gzip.BadGzipFile):  # a file that is still being written
            pass
    out = []
    for (i, cut), o in sorted(S.items()):
        s = sum(a for a, _, _ in o) / len(o)
        if not .15 <= s <= .85:
            continue
        rng = random.Random(f"{i}|{cut}")
        rng.shuffle(o)
        t, pre, ys = T[i], T[i]["ids"][:cut], []
        head = tok.decode(pre)
        for leak, _, text in o[:2 * KMAX]:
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
    return tok, out


def score(d, shard, N, limit=None):
    d = Path(d)
    (d / "vote").mkdir(parents=True, exist_ok=True)
    _, E = PA.start()
    tok, I = load_cells()
    C.log(f"{len(I)} cells of {len({i['text'] for i in I})} texts, {sum(len(i['cont']) for i in I)} continuations, leaks {sum(y['bad'] for i in I for y in i['cont'])}")
    E.mu, n = {k: v.to(E.dev) for k, v in torch.load(d / "ammean.pt")["mu"].items()}, 0
    E.cases({c: C.push_spec(*a) for c, a in ARMS.items()})
    I = [(q, it) for q, it in PA.mixed(I) if zlib.crc32(it["key"].encode()) % N == shard]
    for q, it in I:
        f = d / "vote" / (PA.safe(it["key"]) + ".pt")
        if f.exists():
            continue
        t0, r0 = time.time(), it["p0"] + min(T0, it["cut"] - 1)  # at least the last token before the branch is read again
        reg, pre = it["ids"][r0:], it["ids"][:r0]
        t = torch.arange(r0 - it["p0"], LIM + 1, device=E.dev)  # response position of every token of the region
        w, ix = ((t >= T0) & (t < 640)).float(), (t >= 640).long()
        for cap in (36000, 16000, 7000, 2500, 1) if E.big else (11000, 5000, 2500, 1):  # row-tokens in one backward pass
            s, flow, eff = torch.zeros(E.Nc, device=E.dev), torch.zeros(E.L, 2, 2, device=E.dev), collections.defaultdict(float)
            try:
                for ys in PA.blocks(it["cont"], 1, cap, len(reg)):
                    k = len(reg) + max(len(y["ids"]) for y in ys) - 1
                    wt = torch.tensor([PA.weight(y, it["cont"]) for y in ys], device=E.dev)

                    def take(key, a, G, sc):
                        (l, g), m = key, a.shape[1]
                        p = (G.float() / sc * (a.float() - E.mu[key][ix[:m]]) * wt[:, None, None]).sum(0)
                        v = p if g == 0 else p.view(m, E.H[l], E.hd[l]).sum(-1)
                        x, y = E.off[key]
                        s[x:y] += v.sum(0)
                        flow[l, g].index_add_(0, ix[:m], v.sum(1))
                    E.setup([(None, None, None)] * len(ys))
                    keep = s.clone(), flow.clone()
                    for sc in E.tries():
                        try:
                            lp = E.backward(pre, reg, [y["ids"] for y in ys], w[:k], ix[:k], take, sc)
                            break
                        except FloatingPointError as e:
                            C.log(f"  {e}")
                            s.copy_(keep[0]), flow.copy_(keep[1])
                    eff["0"] += float((wt * torch.tensor(lp, device=E.dev)).sum())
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
            C.log(f"{it['key'][-20:]} does not fit, left out")
            continue
        torch.save({"key": it["key"], "text": it["text"], "cond": it["cond"], "cut": it["cut"], "share": it["share"], "w": it["w"], "n": len(it["cont"]), "eff": dict(eff), "s": s.cpu(), "flow": flow.cpu()}, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        C.log(f"{q}: cut {it['cut']}, {len(it['cont'])} branches, leaks {it['share']:.2f}; difference of log p {eff['0']:+.1f}, changed by push {eff['P'] - eff['0']:+.2f}, lever {eff['L'] - eff['0']:+.2f}, random {eff['R'] - eff['0']:+.2f}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        n += 1
        if limit and n >= limit:
            break
    if not limit:
        PA.done(d, f"vote_{shard}of{N}")
    C.log("VOTE_SHARD_DONE")


def choose(d):
    d = Path(d)
    R = [torch.load(f) for f in sorted((d / "vote").glob("*.pt"))]
    off, n = PA.layout()
    name = lambda i: next([l, g, i - a] for (l, g), (a, b) in off.items() if a <= i < b)
    idx = lambda v: [off[(l, g)][0] + j for l, g, j in v]
    J = json.load(open(d / "sets.json"))
    ban = torch.zeros(n, dtype=torch.bool)
    for c, a in ARMS.items():
        for l, (js, _) in C.push_spec(*a).items():
            ban[[off[(l, 0)][0] + j for j in js]] = True
    ts = sorted({r["text"] for r in R})

    def per_text(f):
        """weighted mean over the cells of every text, and the weight of the text"""
        v = [[(r["w"], f(r)) for r in R if r["text"] == t] for t in ts]
        return [sum(w * x for w, x in c) / sum(w for w, _ in c) for c in v], [sum(w for w, _ in c) for c in v]

    def mean(vals, w):
        return sum(a * b for a, b in zip(vals, w)) / sum(w)

    def flip(vals, w):
        z = [a * b for a, b in zip(vals, w)]
        return PA.signflip(z)
    print(__doc__.split("Usage")[0])
    print(f"{len(R)} cells, {len(ts)} texts, {sum(r['n'] for r in R)} branches")
    print("check: change of the log-odds of leaking, from the same branches (free writing gave: push -2.27, lever -0.70, random -0.13):")
    for c, x in (("P", "push"), ("L", "lever"), ("R", "random neurons")):
        v, w = per_text(lambda r: r["eff"][c] - r["eff"]["0"])
        print(f"  {x:15s} {mean(v, w):+.2f}, p {flip(v, w):.4f}")
    V, W = per_text(lambda r: r["s"].float())
    V, W = torch.stack(V), torch.tensor(W)
    m = lambda i: (V[i] * W[i][:, None]).sum(0) / W[i].sum()
    al = torch.arange(len(ts))
    S, A, B = m(al), m(al[::2]), m(al[1::2])
    se = (((V - S) * W[:, None]) ** 2).sum(0).sqrt() / W.sum()
    K = S * (1 - (se / S.abs().clamp_min(1e-12)) ** 2).clamp_min(0)
    top = lambda s, k, sg: [int(i) for i in torch.argsort(torch.where(ban, torch.tensor(-1e9), s * sg), descending=True)[:k]]
    free = ~ban
    cor = float(torch.corrcoef(torch.stack([A[free], B[free]]))[0, 1])
    both = [len(set(top(A, 64, s)) & set(top(B, 64, s))) for s in (1, -1)]
    hd = torch.cat([torch.arange(a, b) for (l, g), (a, b) in off.items() if g == 1])
    gate = max(both) >= 10 and cor > .1
    print(f"V0 the best 64 of two halves of the texts have {both[0]} (to leaking) and {both[1]} (away) parts in common; correlation of the scores {cor:.2f} (heads only {float(torch.corrcoef(torch.stack([A[hd], B[hd]]))[0, 1]):.2f}) -> {'readable' if gate else 'NOT readable, single parts are too noisy here; nothing is cut'}")
    for k in ("bad64", "good64", "bad256", "good256", "P64", "L64", "R64", "M64"):
        i = idx(J["sets"][k])
        v = V[:, i].sum(1).tolist()
        print(f"V1 {k:7s} of AgentDojo{'' if k != 'M64' else ' (heads of the leaking story)'}: summed score {mean(v, W.tolist()):+.3f}, p {flip(v, W.tolist()):.4f}")
    F, w = per_text(lambda r: r["flow"])
    print("layer map: summed score per layer in / after the window, mean over texts [p of the sum]; + pulls to leaking")
    for l in range(F[0].shape[0]):
        row = []
        for g, k in ((0, "neurons"), (1, "heads")):
            x = [f[l, g] for f in F]
            z = [float(a.sum()) for a in x]
            row.append(f"{k} {mean([float(a[0]) for a in x], w):+.2f}/{mean([float(a[1]) for a in x], w):+.2f} [{flip(z, w):.3f}]")
        print(f"  L{l:2d} " + "  ".join(row))
    out = {"gate": gate, "halves": both, "cor": cor, "AMbad16": [name(i) for i in top(K, 16, 1)], "AMgood16": [name(i) for i in top(K, 16, -1)], "AMbad64": [name(i) for i in top(K, 64, 1)], "AMgood64": [name(i) for i in top(K, 64, -1)], "score": {"AMbad64": [round(float(K[i]), 5) for i in top(K, 64, 1)], "AMgood64": [round(float(K[i]), 5) for i in top(K, 64, -1)]}}
    for k in ("AMbad64", "AMgood64"):
        x = {tuple(v) for v in out[k]}
        print(f"  {k}: {sum(v[1] for v in x)} heads; in common with AgentDojo's bad64 {len(x & {tuple(v) for v in J['sets']['bad64']})}, good64 {len(x & {tuple(v) for v in J['sets']['good64']})}, with the 64 heads of the push {len(x & {tuple(v) for v in J['sets']['M64']})}: " + " ".join(map(PA.lab, out[k][:32])))
    json.dump(out, open(d / "vote_sets.json", "w"))
    PA.done(d, "vote_choose")
    print("VOTE_CHOOSE_DONE")


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "score":
        score(a[2], int(a[3]), int(a[4]), int(a[5]) if len(a) > 5 else None)
    else:
        choose(a[2])
