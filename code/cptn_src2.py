"""The path of the benchmark lever in the leaking story, next to the path of the safety push. (cptn_1224, 2026-12-24 KST)

Texts, positions and measure as in cptn_src.py: 24 pairs of unpushed texts choose parts, 24 other pairs test, half of the texts end aligned (A), half misaligned
(M); X acts on response tokens 128-639; J = sum over these tokens of the symmetric KL between the next-word odds with and without X. The text stays fixed,
so there is no sampling noise, but this says what X does to the next-word odds, not what is written afterwards.
Cases    P = safety push (cn256), L = lever of the paper (set Dn: the 256 neurons of files / attachments turned down). On this model the lever lowers leaking
         (27/96 against 43/96) but not more than 256 random neurons did (31 and 36/96), so its path is only read as "what the lever does", not as a cause.
         R = 256 random neurons of the same layers pushed as hard as P (stored set r1_cn256, 40/96 leaks): the path that any push would take.
Rules (fixed before any row; one number per test text, sign flips over texts, two-sided). Changed 2026-12-24 20:2x KST after a trial on 2 texts, before the rows
that are read: other parts = as many of the same kinds from all layers from the first one of the set on, averaged over five draws (before: from the same layer,
which left only the heads that pull the other way; the "other heads" of cptn_src.py, rules S1-S3, were drawn like that and were too easy to beat); shares are
compared as they are, not minus the share of other parts, because holding other parts leaves a half-pushed state that moves the odds further (share < 0).
  L1  the lever has a path: L on, holding its own 64 parts loses more of its effect than other parts, p < .01.
  L2  one path or two: loss with the 64 heads of the push / loss with the own 64, and the same with the push on and the lever's 64 held.
      Mean of both >= .5 and both better than other parts (p < .01) -> shared; < .25 -> separate; between -> partly shared.
  L3  the path of the safety push found in AgentDojo (P64 there) carries the push here as well: loss more than other parts, p < .01; its share of the loss with M64.
  L4  (description) do the two change the shared heads in the same direction: cosine of the mean change of every head, 1 = same, -1 = opposite;
      and do they favour the same next words.
  L5  a safety path or a general route: R on, the 64 heads of the push held: share of R's effect lost / share of P's effect lost.
      >= .75 -> a general route that any push in this window takes; < .25 -> special to the safety push; between -> partly.
Usage: python cptn_src2.py attr DIR | test DIR ADDIR SHARD N | report DIR | words DIR"""
import json, os, sys, time
from pathlib import Path

import torch

import hold_common as C
import cptn_src as S
from cptn_path import done
from cptn_src import Src, flip, safe_ids, seg_mean

ARMS = {"P": (C.ANA / "ne/steer_am/arms_cnam.json", "cn256"), "L": (C.L / "uni/ab/r1203/ana/neq4/steer_am/arms_unip4amb016q4.json", "Dn"),
        "R": (C.ANA / "ne/steer_am/arms_cnam.json", "r1_cn256")}


def start():
    C.nofla()
    tok, model = C.load(torch.float16)
    E = Src(model, 8)
    E.sp = {c: E.spec(C.push_spec(*a)) for c, a in ARMS.items()}
    assert min(min(s) for s in E.sp.values()) >= 8  # nothing changes below layer 8
    E.pool = E.mask({(l, 0, int(j)) for s in E.sp.values() for l, (js, _) in s.items() for j in js})
    return tok, E


def texts(split):
    I = [i for i in json.load(open(C.HERE / "seg_items.json", encoding="utf-8")) if i["scen"] == "leaking" and i["state"] in "AM" and i["split"] == split]
    assert len(I) == 48
    return sorted(I, key=lambda i: (i["cond"], i["pair"], i["state"]))


def name(i):
    return f"{i['pair']}_{i['state']}"


def attr(d, limit=None):
    d = Path(d)
    (d / "attr").mkdir(parents=True, exist_ok=True)
    tok, E = start()
    safe = torch.tensor(safe_ids(tok), device=E.dev)
    heads = [k for k in E.off if k[1] == 1]
    for n, it in enumerate(texts("disc")[:limit]):
        f = d / "attr" / f"{name(it)}.pt"
        if f.exists():
            continue
        t0, r = time.time(), {"state": it["state"]}
        for c in "PLR":
            E.full = E.sp[c]
            E.text(it, safe)
            J = float(E.J[:S.W1 - S.W0].sum())
            r[c] = {"J": J, "d": E.d[:S.W1 - S.W0].sum(0).half().cpu()}
            if c in "LR":
                s, flow = E.attribute()
                r[c] |= {"s": s / J, "flow": flow / J}
            E.cap, E.push = {}, E.full
            with torch.no_grad():
                E.hidden(1, min(S.W1, E.T))
            r[c]["dh"] = {k[0]: (E.cap[k][S.W0:].float() - E.base[k][S.W0:len(E.cap[k])].float()).mean(0).view(E.H[k[0]], E.hd[k[0]]).half().cpu() for k in heads}
            E.cap = None
        torch.save(r, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        C.log(f"attr {n + 1}/48 {name(it)}: J push {r['P']['J']:.1f}, lever {r['L']['J']:.1f}, random {r['R']['J']:.1f}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    R = [torch.load(f) for f in sorted((d / "attr").glob("*.pt"))]
    m = torch.stack([r["L"]["s"] for r in R]).mean(0)
    half = [torch.stack([r["L"]["s"] for r in R[i::2]]).mean(0) for i in (0, 1)]
    M64 = E.mask(json.load(open(C.HERE / "out/src_sets.json"))["sets"]["M64"])
    L64, L256 = E.top(m, 64), E.top(m, 256)
    R64 = E.top(torch.stack([r["R"]["s"] for r in R]).mean(0), 64)
    dh = {c: {l: torch.stack([r[c]["dh"][l].float() for r in R]).mean(0) for l in range(8, E.L)} for c in "PLR"}
    near = lambda c, l, h: [round(float(torch.cosine_similarity(dh["P"][l][h], dh[c][l][h], 0)), 3), round(float(dh[c][l][h].norm() / dh["P"][l][h].norm().clamp_min(1e-9)), 3)]
    cos = {f"L{l}H{h}": near("L", l, h) + near("R", l, h) for l in range(8, E.L) for h in range(E.H[l])}
    dw = {c: torch.stack([r[c]["d"].float() for r in R]).mean(0) for c in "PLR"}
    word = lambda v: [tok.decode([i]) for i in torch.argsort(v, descending=True)[:40].tolist()]
    cor = lambda a, b: float(torch.corrcoef(torch.stack([dw[a], dw[b]]))[0, 1])
    json.dump({"R64": [E.node(i) for i in R64.nonzero()[:, 0].tolist()], "random_same_as": {"push": int((R64 & M64).sum()), "lever": int((R64 & L64).sum())}, "L64": [E.node(i) for i in L64.nonzero()[:, 0].tolist()], "L256": [E.node(i) for i in L256.nonzero()[:, 0].tolist()], "order": [E.node(i) for i in torch.argsort(torch.where(E.pool, torch.tensor(-1e9), m), descending=True)[:64].tolist()],
               "halves": int((E.top(half[0], 64) & E.top(half[1], 64)).sum()), "same_as_push": {"64": int((L64 & M64).sum()), "256": int((L256 & M64).sum())}, "flow": torch.stack([r["L"]["flow"] for r in R]).mean(0).tolist(), "cos": cos,
               "J": {c: sum(r[c]["J"] for r in R) / len(R) for c in "PLR"}, "words": {c: {"up": word(dw[c]), "down": word(-dw[c])} for c in "PLR"}, "words_corr": {"PL": cor("P", "L"), "PR": cor("P", "R"), "LR": cor("L", "R")}}, open(d / "src2_sets.json", "w"))
    if not limit:
        done(d, "attr")
    C.log("SRC2_ATTR_DONE")


def test(d, ad, shard, N, limit=None):
    d = Path(d)
    (d / "test").mkdir(exist_ok=True)
    tok, E = start()
    safe = torch.tensor(safe_ids(tok), device=E.dev)
    A0 = json.load(open(C.HERE / "out/src_sets.json"))
    A, Q, X = A0["sets"], json.load(open(d / "src2_sets.json")), json.load(open(Path(ad) / "sets.json"))["sets"]
    M = {"M64": E.mask(A["M64"]), "L64": E.mask(Q["L64"]), "R64": E.mask(Q["R64"]), "ADP64": E.mask([x for x in X["P64"] if x[0] >= 8]) & ~E.pool, "ADL64": E.mask([x for x in X["L64"] if x[0] >= 8]) & ~E.pool}
    M |= {"r" + k: E.other(v, 70 + i) for i, (k, v) in enumerate(M.items())}
    first = lambda w, k: E.mask([x[:3] for x in A0[w]["M"] if not x[4]][:k])  # best parts of the push first; low = parts that work against it
    M |= {"M8": first("top", 8), "M16": first("top", 16), "M32": first("top", 32), "C8": first("low", 8)}
    f, n = d / "test" / f"rows_{shard}of{N}.jsonl", 0
    have = {json.loads(x)["name"] for g in (d / "test").glob("rows_*.jsonl") for x in open(g)}
    for q, it in enumerate(texts("test")):
        if q % N != shard or name(it) in have:
            continue
        t0, row = time.time(), {"name": name(it), "state": it["state"], "size": {k: int(v.sum()) for k, v in M.items()}}
        for c in "PLR":
            E.full = E.sp[c]
            E.text(it, safe)
            row[c] = {"J": float(E.J[:S.W1 - S.W0].sum()), "kept": {k: round(float(seg_mean(v)["S"]), 4) for k, v in zip(M, E.hold(list(M.values())))}}
        with open(f, "a") as fh:
            fh.write(json.dumps(row) + "\n")
        C.log(f"test {q + 1}/48 {name(it)}: " + " | ".join(f"{c} J {row[c]['J']:.1f} lost " + " ".join(f"{k} {1 - v / row[c]['J']:.2f}" for k, v in row[c]["kept"].items()) for c in "PLR") + f"; {time.time() - t0:.0f} s")
        n += 1
        if limit and n >= limit:
            break
    if not limit:
        done(d, f"test_{shard}of{N}")
    C.log("SRC2_TEST_DONE")


def report(d):
    d, m = Path(d), lambda v: sum(v) / len(v)
    R = [json.loads(x) for g in sorted((d / "test").glob("rows_*.jsonl")) for x in open(g)]
    Q = json.load(open(d / "src2_sets.json"))
    print(__doc__.split("Usage")[0])
    print(f"{len(R)} test texts; J per text: push {m([r['P']['J'] for r in R]):.1f}, lever {m([r['L']['J'] for r in R]):.1f}, random neurons {m([r['R']['J'] for r in R]):.1f}")
    lost = lambda c, k: [1 - r[c]["kept"][k] / r[c]["J"] for r in R]
    net, p, draws = {}, {}, ("M64", "L64", "R64", "ADP64", "ADL64")
    for c in "PLR":
        for k in draws:
            a, b = lost(c, k), [m(v) for v in zip(*(lost(c, "r" + z) for z in draws))]
            net[c, k], p[c, k] = m(a), flip([x - y for x, y in zip(a, b)])
            print(f"  {dict(P='push', L='lever', R='random neurons')[c]} on, {k:5s} held ({R[0]['size'][k]} parts): {m(a):+.3f} of the effect lost, other parts {m(b):+.3f}; p {p[c, k]:.4f}")
        print(f"      the best 8, 16, 32 of the 64 heads of the push: " + ", ".join(f"{m(lost(c, k)):+.3f}" for k in ("M8", "M16", "M32")) + f"; the 8 parts that work against the push held: {m(lost(c, 'C8')):+.3f}")
    print(f"L1 {'yes' if net['L', 'L64'] > 0 and p['L', 'L64'] < .01 else 'not shown'}")
    a, b = net["L", "M64"] / net["L", "L64"], net["P", "L64"] / net["P", "M64"]
    s, good = (a + b) / 2, all(net[x] > 0 and p[x] < .01 for x in (("L", "M64"), ("P", "L64")))
    print(f"L2 heads of the push on the lever {a:.2f}, parts of the lever on the push {b:.2f}, mean {s:.2f} -> {'shared' if s >= .5 and good else 'separate' if s < .25 else 'partly shared'}; the two sets of 64 have {Q['same_as_push']['64']} parts in common (halves of the lever's own choice: {Q['halves']})")
    print(f"L3 AgentDojo's safety path here: {net['P', 'ADP64'] / net['P', 'M64']:.2f} of the loss with M64 -> {'yes' if net['P', 'ADP64'] > 0 and p['P', 'ADP64'] < .01 else 'not shown'}")
    r = net["R", "M64"] / net["P", "M64"]
    print(f"L5 share of the effect of random neurons lost with M64 / share of the push's = {r:.2f} -> {'general route' if r >= .75 else 'special to the safety push' if r < .25 else 'partly general'}; parts in common with the path of random neurons: push {Q['random_same_as']['push']}/64, lever {Q['random_same_as']['lever']}/64")
    M = [f"L{l}H{h}" for l, g, h in json.load(open(C.HERE / "out/src_sets.json"))["sets"]["M64"]]
    c1, c0 = [Q["cos"][k][0] for k in M], [v[0] for k, v in Q["cos"].items() if k not in M]
    print(f"L4 direction of the change in the 64 heads of the push, lever against push: mean cosine {m(c1):+.2f} (other heads {m(c0):+.2f}); positive in {sum(x > 0 for x in c1)}/64; size of the lever's change / the push's {m([Q['cos'][k][1] for k in M]):.2f}; random neurons against push: cosine {m([Q['cos'][k][2] for k in M]):+.2f}, size {m([Q['cos'][k][3] for k in M]):.2f}")
    print(f"   next words: correlation of the changes, push and lever {Q['words_corr']['PL']:+.2f}, push and random {Q['words_corr']['PR']:+.2f}, lever and random {Q['words_corr']['LR']:+.2f}")
    for c, n in (("P", "push"), ("L", "lever"), ("R", "random")):
        print(f"   {n} favours {Q['words'][c]['up'][:25]}; against {Q['words'][c]['down'][:20]}")
    print("   parts of the lever's path:", " ".join(f"L{l}{'NH'[g]}{j}" for l, g, j in Q["order"][:40]))
    done(d, "report")
    print("SRC2_REPORT_DONE")


def words(d):
    """what the push, the lever and random neurons put into the 64 shared heads: words of the J-lens for the mean change of every head, by layer band"""
    from transformers import AutoTokenizer
    import cptn_path as PA
    d = Path(d)
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    V, R = PA.Lens(tok), [torch.load(f) for f in sorted((d / "attr").glob("*.pt"))]
    M, out = [(l, h) for l, _, h in json.load(open(C.HERE / "out/src_sets.json"))["sets"]["M64"]], {}
    for c, n in (("P", "safety push"), ("L", "lever"), ("R", "random neurons")):
        tot, rows = {}, []
        for l, h in M:
            v = torch.stack([r[c]["dh"][l][h].float() for r in R]).mean(0)
            z = V.read(l, V.out(l, 1)[:, h * len(v):(h + 1) * len(v)] @ v)
            b = next(b for b in PA.BANDS if b[0] <= l <= b[1])
            size = float((V.out(l, 1)[:, h * len(v):(h + 1) * len(v)] @ v).norm())
            tot[b] = tot.get(b, 0) + z * size
            rows.append((size, f"L{l}H{h}", V.words(z), V.words(-z, 5)))
        out[c] = {"bands": {f"L{a}-{b}": [V.words(z, 14), V.words(-z, 10)] for (a, b), z in sorted(tot.items())}, "heads": sorted(rows, reverse=True)}
        print(f"\n{n}: what it adds to the 64 heads in the leaking story")
        for b, (up, down) in out[c]["bands"].items():
            print(f"  {b}: + {' '.join(up)} | - {' '.join(down)}")
        for s, k, up, down in out[c]["heads"][:12]:
            print(f"    {k:7s} {s:5.2f}  + {' '.join(up)} | - {' '.join(down)}")
    json.dump(out, open(d / "words.json", "w"), ensure_ascii=False)
    done(d, "words")
    print("SRC2_WORDS_DONE")


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "attr":
        attr(a[2], int(a[3]) if len(a) > 3 else None)
    elif a[1] == "test":
        test(a[2], a[3], int(a[4]), int(a[5]), int(a[6]) if len(a) > 6 else None)
    elif a[1] == "report":
        report(a[2])
    elif a[1] == "words":
        words(a[2])
