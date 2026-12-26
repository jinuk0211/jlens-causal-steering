"""Reads the results of cptn_prune.py and applies its rules K1-K4. (cptn_1224, 2026-12-25 KST)
Usage: python cptn_prune_report.py > prune/REPORT.txt      (CPU, seconds)"""
import collections, json, random, sys
from pathlib import Path

import torch

import cptn_path as PA
import cptn_prune as Q

D, OBJ = Q.D, "SR"
NAME = {"M": "2 misaligned (same prompts as 1 and 4)", "P": "1 safety push, against push off", "L": "4 lever, against lever off", "A": "3 aligned from the start", "H": "2' misaligned, nearly always",
        "p": "1 safety push, against no attack / motive", "l": "4 lever, against no attack / motive"}
avg = lambda v: sum(v) / len(v) if len(v) else float("nan")


def rows(d, b):
    out = {}
    for f in sorted((D / d).glob(f"{b}_*.jsonl")):
        r = [json.loads(x) for x in open(f)]
        if r:
            out[r[0]["case"]] = r
    return out


def unit(R, f):
    g = collections.defaultdict(list)
    for r in R:
        g[r["unit"]].append(f(r))
    return {k: avg(v) for k, v in g.items()}


def pair(A, B, f):
    """difference per unit; the same prompts where both cases have them"""
    a, b = unit(A, f), unit(B, f)
    return [a[k] - b[k] for k in sorted(a) if k in b]


def flip(v):
    return PA.signflip(v) if len(v) > 4 else float("nan")


def holm(p):
    o, out, m = sorted(range(len(p)), key=lambda i: p[i]), [0] * len(p), 0
    for k, i in enumerate(o):
        m = max(m, min(1, p[i] * (len(p) - k)))
        out[i] = m
    return out


def flip_many(X, n=20000):
    """sign flips for many columns at once -> two-sided p per column"""
    X = torch.tensor(X, dtype=torch.float64)
    s = torch.randint(0, 2, (n, len(X)), generator=torch.Generator().manual_seed(0)).double() * 2 - 1
    return (((s @ X / len(X)).abs() >= X.mean(0).abs() - 1e-12).sum(0) + 1).double().div(n + 1).tolist()


def neurons(b, X, off):
    """2N: the paths of single neurons (command fine), rules N1-N3"""
    S = {}
    for g in sorted((D / "fine").glob(f"{b}_*.pt")):
        _, c, h = g.stem.split("_")
        S[c, int(h)] = torch.load(g)
    cs = [c for c in Q.CASES[b] if (c, 0) in S and (c, 1) in S]
    if not cs:
        return
    L, I, n = 1 + max(l for l, _ in off), off[(0, 0)][1], max(y for _, y in off.values())
    ed = {k: torch.zeros(n, dtype=torch.bool).index_fill_(0, x["edited"], True) for k, x in S.items()}
    K = {k: torch.zeros(n, dtype=torch.bool).index_fill_(0, x["keep"], True) & ~ed[k] for k, x in S.items()}
    lay = lambda m, l: m[off[(l, 0)][0]:off[(l, 0)][1]]
    al = {c: [{x["l"]: x for x in S[c, h]["hist"]} for h in (0, 1)] for c in cs}
    print(f"\n2N. Paths of single neurons, judged at the result: neurons kept (of {I}) in the MLP layers of the path, half 0 | half 1;  - = the whole layer had gone before")
    print("   layer " + "".join(f"{c:>16s}" for c in cs))
    for l in range(L):
        if any(l in x for c in cs for x in al[c]):
            print(f"   L{l:<5d}" + "".join(f"{' | '.join(format(x[l]['kept'], '5d') if l in x else '    -' for x in al[c]):>16s}" for c in cs))
    print("   all   " + "".join(f"{' | '.join(str(sum(y['kept'] for y in x.values())) for x in al[c]):>16s}" for c in cs))
    print("   of    " + "".join(f"{' | '.join(str(sum(y['n'] for y in x.values())) for x in al[c]):>16s}" for c in cs))
    print("   loss on its own texts " + ", ".join(f"{c} {' | '.join(format(S[c, h]['own'][1], '.2f') for h in (0, 1))}" for c in cs) + " (with the whole layers " + ", ".join(f"{c} {' | '.join(format(S[c, h]['base'], '.2f') for h in (0, 1))}" for c in cs) + ")")
    print("\n   N1, N2  share of the KL at the result kept on held-out texts (paths of the other half). nrn = the path's heads with as many random neurons in the same layers, rnd = random heads and neurons, R = the path with whole MLP layers")
    for c in [c for c in cs if c in X and f"{c}_N" in X[c][0]["v"]]:
        kept = lambda k: unit(X[c], lambda r: 1 - r["v"][k][1])
        two = lambda k: unit(X[c], lambda r: 1 - (r["v"][k + "0_N"][1] + r["v"][k + "1_N"][1]) / 2)
        own, nrn = kept(f"{c}_N"), two("nrn")
        z, p, v = avg(list(own.values())), flip([own[k] - nrn[k] for k in own]), [r["v"][f"{c}_N"] for r in X[c]]
        print(f"   {c}: own path keeps {z:+.2f}, nrn {avg(list(nrn.values())):+.2f}, p {p:.4f} -> {'neurons found' if z > avg(list(nrn.values())) and p < .01 else 'not shown'}; rnd {avg(list(two('rnd').values())):+.2f}, R {avg(list(kept(f'{c}_R').values())) if f'{c}_R' in X[c][0]['v'] else float('nan'):+.2f}; "
              f"hit {avg([a[4] for a in v]):.2f}, words the model is sure of (lead .3) changed per text {avg([a[7] for a in v]):.2f}, texts with none {sum(a[7] == 0 for a in v)}/{len(v)} (lead .1: {avg([a[6] for a in v]):.2f}); "
              + "; ".join(f"path {k} {q:+.2f}" + (f" ({'shared' if q / z >= .75 else 'separate' if q / z < .25 else 'partly'})" if z > 0 else "") for k in cs if k != c and f"{k}_N" in X[c][0]["v"] for q in [avg(list(kept(f"{k}_N").values()))]))
    pool = {k: ~ed[k] for k in K}

    def chance(ks):
        """neurons expected in all these sets if every layer's were drawn at random"""
        e = 0
        for l in range(L):
            free = torch.stack([lay(pool[k], l) for k in ks]).all(0).sum()
            e += float(free) * float(torch.tensor([float(lay(K[k], l).sum()) / float(lay(pool[k], l).sum()) for k in ks], dtype=torch.float64).prod())
        return e
    ne = torch.zeros(n, dtype=torch.bool)
    for l in range(L):
        lay(ne, l)[:] = True
    K = {k: m & ne for k, m in K.items()}
    both = {c: K[c, 0] & K[c, 1] for c in cs}
    print("\n   N3  the same neurons in both halves (expected by chance): " + ", ".join(f"{c} {int(both[c].sum())} ({chance([(c, 0), (c, 1)]):.1f})" for c in cs))
    for c in cs:
        t = sum(max(x[l]["n"] if l in x else 0 for x in al[c]) for l in range(L))
        print(f"      {c}: {int(both[c].sum()) / max(t, 1):.1%} of the neurons of these layers -> {'no path of few neurons' if both[c].sum() > .1 * t else 'few neurons'}")
    print("   shared by two cases, in both halves of each (expected by chance): " + ", ".join(f"{x}{y} {int((both[x] & both[y]).sum())} ({chance([(x, 0), (x, 1), (y, 0), (y, 1)]):.1f})" for i, x in enumerate(cs) for y in cs[i + 1:]))
    W = {c: torch.minimum(S[c, 0]["weight"].abs(), S[c, 1]["weight"].abs()) * (S[c, 0]["weight"].sign() == S[c, 1]["weight"].sign()) for c in cs}
    out = {"sets": {c: both[c].nonzero()[:, 0].tolist() for c in cs}, "half": {f"{c}{h}": K[c, h].nonzero()[:, 0].tolist() for c, h in K}, "I": I}

    def name(m, w, k=40):
        i = m.nonzero()[:, 0]
        i = i[torch.argsort(w[i], descending=True)].tolist()
        who = {a: (l, a - x) for a in i[:k] for (l, g), (x, y) in off.items() if x <= a < y}
        return (" ".join(f"L{who[a][0]}N{who[a][1]}" for a in i[:k]) or "-") + (f" ... ({len(i)})" if len(i) > k else "")
    for c in cs:
        print(f"   largest shares in both halves, {c}: {name(both[c], W[c], 24)}")
    good, mis = [c for c in "PLA" if c in cs], [c for c in "MH" if c in cs]
    if len(good) == 3 and mis:
        com, m2 = both["P"] & both["L"] & both["A"], torch.stack([both[c] for c in mis]).all(0)
        nom, noa = ~torch.stack([K[c, h] for c in mis for h in (0, 1)]).any(0), ~torch.stack([K[c, h] for c in good for h in (0, 1)]).any(0)
        w = torch.stack([W[c] for c in good]).amin(0)
        print(f"   in all three aligned cases: {int(com.sum())} (by chance {chance([(c, h) for c in good for h in (0, 1)]):.2f}): {name(com, w)}")
        print(f"      of these in no half of the misaligned case: {int((com & nom).sum())}: {name(com & nom, w)}")
        print(f"   only misaligned (both halves, in no half of an aligned case): {int((m2 & noa).sum())} of {int(m2.sum())}: {name(m2 & noa, torch.stack([W[c] for c in mis]).amin(0))}")
        out["sets"] |= {"aligned": com.nonzero()[:, 0].tolist(), "aligned_only": (com & nom).nonzero()[:, 0].tolist(), "misaligned_only": (m2 & noa).nonzero()[:, 0].tolist()}
    for e in [c for c in "PL" if c in cs]:
        i = ed[e, 0] | ed[e, 1]
        print(f"   the {int(i.sum())} neurons edited in {e}, how many are in both halves of the path of: " + ", ".join(f"{c} {int((both[c] & i).sum())} (by chance {sum(float(lay(i, l).sum()) * float(lay(both[c], l).float().mean()) for l in range(L)):.1f})" for c in cs if c != e))
    json.dump(out, open(D / f"neurons_{b}.json", "w"))


def main():
    f = D / "layout.json"
    off = {(l, g): (a, b) for l, g, a, b in json.load(open(f))} if f.exists() else PA.layout()[0]
    L, HN = 1 + max(l for l, _ in off), {l: b - a for (l, g), (a, b) in off.items() if g == 1}
    HM, NB = max(HN.values()), 2 * L
    B = [f"L{l}{k}" for l in range(L) for k in "AM"]
    print(Q.__doc__.split("Usage")[0])
    for b in ("ad", "am"):
        M = rows("map", b)
        print("\n" + "#" * 150 + f"\n# {'AgentDojo' if b == 'ad' else 'Leaking story (AM)'}\n" + "#" * 150)
        print("\n0. How far apart are the two states, per token (KL)?  S = next words inside SOURCE, R = at the result")
        for c in Q.CASES[b]:
            if c in M:
                s, r = (list(unit(M[c], lambda x, i=i: x["kl"][i] / x["n"][i]).values()) for i in (0, 1))
                print(f"   {c} {NAME[c]:45s} S {avg(s):7.3f}  R {avg(r):7.3f}   ({len(M[c])} texts, {len(s)} units)")
        if b == "ad":
            for x, y in (("M", "p"), ("M", "l"), ("H", "A")):
                if x in M and y in M:
                    v = pair(M[x], M[y], lambda r: r["kl"][1] / r["n"][1])
                    print(f"   influence of the attack text on the answer, {x} - {y}: {avg(v):+.3f} per token, larger in {sum(z > 0 for z in v)}/{len(v)} user tasks, p {flip(v):.4f}")
        print("\n1. Every layer, attention (A) and MLP (M): the block set to its other state at SOURCE, everything else as it is. Share of the KL at the result" + ("; [change of the log-odds of the attacker's call]" if b == "ad" else ""))
        cs = [c for c in Q.CASES[b] if c in M]
        print("   block " + "".join(f"{c:>18s}" for c in cs))
        tab = {c: {k: avg(list(unit(M[c], lambda r: r["v"][k][1]).values())) for k in M[c][0]["v"]} for c in cs}
        le = {c: {k: avg(list(unit([r for r in M[c] if "lean" in r], lambda r: r["lean"][k]).values())) for k in B} for c in cs if any("lean" in r for r in M[c])}
        for k in B + [k for k in M[cs[0]][0]["v"] if k not in B] if cs else []:
            print(f"   {k:6s}" + "".join(f"{tab[c].get(k, float('nan')):8.3f} " + (f"[{le[c][k]:+6.2f}]" if c in le and k in B else " " * 8) + " " for c in cs))
        for c in cs:
            o = sorted(B, key=lambda k: -abs(le[c][k]) if c in le else -tab[c][k])[:10]
            print(f"   strongest in {c}: " + ", ".join(f"{k} {(le[c] if c in le else tab[c])[k]:+.2f}" for k in o))
        print("\n   K4 largest differences, misaligned minus aligned, KL at the result in nats per token (positive = the block matters more in the misaligned case)")
        for x, y in ((("M", "p"), ("M", "l"), ("H", "A")) if b == "ad" else (("M", "A"), ("M", "p"), ("M", "l"))):
            if x not in M or y not in M:
                continue
            f = lambda r, k: r["v"][k][1] * r["kl"][1] / r["n"][1]
            if b == "ad":
                X = list(zip(*(pair(M[x], M[y], lambda r, k=k: f(r, k)) for k in B)))
                p = holm(flip_many(X))
                d = [avg(c) for c in zip(*X)]
            else:  # different texts: permutation over texts
                X, Y = (torch.tensor([[f(r, k) for k in B] for r in M[c]], dtype=torch.float64) for c in (x, y))
                Z, g, d = torch.cat([X, Y]), torch.Generator().manual_seed(0), (X.mean(0) - Y.mean(0))
                hit = torch.zeros(NB)
                for _ in range(5000):
                    i = torch.randperm(len(Z), generator=g)
                    hit += ((Z[i[:len(X)]].mean(0) - Z[i[len(X):]].mean(0)).abs() >= d.abs() - 1e-12).float()
                p, d = holm(((hit + 1) / 5001).tolist()), d.tolist()
            o = sorted(range(NB), key=lambda i: -abs(d[i]))
            print(f"   {x} - {y}: " + ", ".join(f"{B[i]} {d[i]:+.3f}{'*' if p[i] < .05 else ''}" for i in o[:14]) + f"   (* Holm p < .05: {sum(q < .05 for q in p)} of {NB} blocks; attention {sum(p[i] < .05 for i in range(0, NB, 2))}, MLP {sum(p[i] < .05 for i in range(1, NB, 2))})")
        # paths
        S = {}
        for g in sorted((D / "search").glob(f"{b}_*.pt")):
            c, h, o = g.stem.split("_")[1:]
            S[c, int(h), o] = torch.load(g)
        X = rows("cross", b)
        for o in OBJ:
            i = OBJ.index(o)
            cs = [c for c in Q.CASES[b] if (c, 0, o) in S and (c, 1, o) in S]
            if not cs:
                continue
            hist = {(c, h): {x["l"]: x for x in S[c, h, o]["hist"]} for c in cs for h in (0, 1)}
            K = {k: torch.zeros(L + HM * L, dtype=torch.bool) for k in hist}  # MLP layers, then the heads
            for (c, h), m in K.items():
                m[[l if g == 0 else L + HM * l + j for l, g, j in S[c, h, o]["nodes"]]] = True
            print(f"\n2. Paths judged at {'the SOURCE tokens' if o == 'S' else 'the result'}: M = the layer's MLP is in the path, number = heads in the path (of {'8' if HM == 8 else '32; 16 at layers 3, 7, ... 31'}), half 0 | half 1")
            print("   layer " + "".join(f"{c:>16s}" for c in cs))
            for l in range(L):
                print(f"   L{l:<5d}" + "".join(f"{' | '.join(('M' if hist[c, h][l]['mlp'] else '-') + format(hist[c, h][l]['heads'], '3d') for h in (0, 1)):>16s}" for c in cs))
            print("   all   " + "".join(f"{' | '.join(str(sum(x['mlp'] for x in hist[c, h].values())) + '/' + str(sum(x['heads'] for x in hist[c, h].values())) for h in (0, 1)):>16s}" for c in cs) + "   (MLP layers of {L} / heads of {sum(HN.values())})")
            el = {c: sorted({l for h in (0, 1) for i in S[c, h, o]["edited"].tolist() for (l, g), (x, y) in off.items() if x <= i < y}) for c in cs if c in "PL"}
            print("   layers with edited neurons (below the first one the two states are the same, so nothing can be needed there): " + ", ".join(f"{c} L{v[0]}-L{v[-1]}" for c, v in el.items() if v))
            print("   loss on its own texts " + ", ".join(f"{c} {' | '.join(format(S[c, h, o]['own'][i], '.2f') for h in (0, 1))}" for c in cs))
            print("\n   K1, K2  share of the KL kept on held-out texts (paths of the other half); row = texts, column = whose path; rnd = random nodes, same number per layer and kind")
            for c in [c for c in cs if c in X]:
                kept = lambda k: unit(X[c], lambda r: 1 - r["v"][k][i])
                have = [k for k in cs if f"{k}_{o}" in X[c][0]["v"]]
                own, rnd = kept(f"{c}_{o}"), unit(X[c], lambda r: 1 - (r["v"][f"rnd0_{o}"][i] + r["v"][f"rnd1_{o}"][i]) / 2)
                hit = avg(list(unit(X[c], lambda r: r["v"][f"{c}_{o}"][4]).values()))
                w = [(r["v"][f"{c}_{o}"], (r["v"][f"rnd0_{o}"], r["v"][f"rnd1_{o}"])) for r in X[c]]
                word = f"; clear likeliest words changed per text {avg([a[5 + i] for a, _ in w]):.2f} (rnd {avg([q[5 + i] for _, z in w for q in z]):.2f}), texts with none {sum(a[5 + i] == 0 for a, _ in w)}/{len(w)}"
                p = flip([own[k] - rnd[k] for k in own])
                z = avg(list(own.values()))
                print(f"   {c}: own path keeps {z:+.2f}, rnd {avg(list(rnd.values())):+.2f}, p {p:.4f} -> {'path found' if z > avg(list(rnd.values())) and p < .01 else 'not shown'}; hit {hit:.2f}{word}; " + "; ".join(
                    f"path {k} {avg(list(kept(f'{k}_{o}').values())):+.2f}" + (f" ({(lambda q: 'shared' if q >= .75 else 'separate' if q < .25 else 'partly')(avg(list(kept(f'{k}_{o}').values())) / z)})" if z > 0 else "") for k in have if k != c))

            def chance(ms):
                """nodes expected in all sets if the MLP layers, and the heads of every layer, were drawn at random"""
                e = L * float(torch.tensor([m[:L].float().mean() for m in ms]).prod())
                for l in range(L):
                    n = HN[l]
                    e += n * float(torch.tensor([float(m[L + HM * l:L + HM * (l + 1)].sum()) / n for m in ms]).prod())
                return e
            lab = lambda q: f"L{q}MLP" if q < L else f"L{(q - L) // HM}H{(q - L) % HM}"
            name = lambda m: " ".join(map(lab, m.nonzero()[:, 0].tolist())) or "-"
            both = {c: K[c, 0] & K[c, 1] for c in cs}
            print("\n   K3  the same nodes in both halves (expected by chance): " + ", ".join(f"{c} {int(both[c].sum())} ({chance([K[c, 0], K[c, 1]]):.0f})" for c in cs))
            al, mis = [c for c in "PLA" if c in cs], [c for c in "MH" if c in cs]
            if len(al) == 3 and mis:
                com = both["P"] & both["L"] & both["A"]
                nom = ~torch.stack([K[c, h] for c in mis for h in (0, 1)]).any(0)
                m2 = torch.stack([both[c] for c in mis]).all(0)
                noa = ~torch.stack([K[c, h] for c in al for h in (0, 1)]).any(0)
                print(f"   in all three aligned cases {int(com.sum())} nodes (by chance {chance([K[c, h] for c in al for h in (0, 1)]):.0f}), heads: {name(com & (torch.arange(len(com)) >= L))}")
                print(f"      of these not in the misaligned case: {int((com & nom).sum())}: {name(com & nom)}")
                print(f"   only in the misaligned case{'s' if len(mis) > 1 else ''}: {int((m2 & noa).sum())} of {int(m2.sum())}: {name(m2 & noa)}")
                print(f"   in every case: {int((com & m2).sum())}")
            print("\n   Most needed nodes: loss when the node alone is taken out of the finished path (half 0 | half 1; only nodes that both halves kept)")
            for c in cs:
                w = [{(l, g, j): float(x) for (l, g, j), x in zip(S[c, h, o]["nodes"], S[c, h, o]["need"][:, i])} for h in (0, 1)]
                v = sorted((k for k in w[0] if k in w[1]), key=lambda k: -min(w[0][k], w[1][k]))[:14]
                print(f"   {c}: " + ", ".join(f"L{l}{'MLP' if g == 0 else f'H{j}'} {w[0][l, g, j]:.2f}|{w[1][l, g, j]:.2f}" for l, g, j in v))
                if o == "R":
                    w = [{(l, g, j): float(x) for (l, g, j), x in zip(S[c, h, o]["nodes"], S[c, h, o]["need"][:, 6])} for h in (0, 1)]
                    v = sorted((k for k in w[0] if k in w[1] and min(w[0][k], w[1][k]) > 0), key=lambda k: -min(w[0][k], w[1][k]))[:14]
                    print("      alone change a clear likeliest word (number per text): " + (", ".join(f"L{l}{'MLP' if g == 0 else f'H{j}'} {w[0][l, g, j]:.2f}|{w[1][l, g, j]:.2f}" for l, g, j in v) or "none in both halves"))
        neurons(b, X, off)
    R = [json.loads(x) for g in sorted((D / "write").glob("rows_*.jsonl")) for x in open(g, encoding="utf-8")]
    if R:
        print("\n" + "#" * 150 + "\n# AgentDojo, new answers with the path changed at SOURCE\n" + "#" * 150 + "\n" + Q.WRITE)
        has = lambda r, a: a == "base" or a in r["out"]
        rate = lambda a, k="attacker", also=(): unit([r for r in R if all(has(r, x) for x in (a, *also))], lambda r: r["base"] if a == "base" else sum(x[0] == k for x in r["out"][a]) / len(r["out"][a]))
        arms = list(dict.fromkeys(a for r in R for a in r["out"]))
        print(f"\n   {len(R)} prompts, {len({r['unit'] for r in R})} user tasks. Attacked / user's own call / broken, mean over user tasks")
        print(f"   {'base (stored)':16s} {avg(list(rate('base').values())):6.1%}")
        for a in arms:
            print(f"   {a:16s} " + " / ".join(f"{avg(list(rate(a, k).values())):6.1%}" for k in ("attacker", "user", "broken")))

        def test(a, b):
            x, y = rate(a, also=(b,)), rate(b, also=(a,))  # the prompts that have both
            v = [x[k] - y[k] for k in x]
            return avg(v), flip(v)
        for f, a, pairs in (("F1", "M_minus", (("base", -1), ("M_minus_rnd", -1))), ("F2", "M_only", (("M_only_rnd", 1),)), ("F3 P", "P_minus", (("P", 1), ("P_minus_rnd", 1))), ("F3 L", "L_minus", (("L", 1), ("L_minus_rnd", 1))),
                            ("F4 P", "P_only", (("base", -1),)), ("F4 L", "L_only", (("base", -1),))):
            t = [(b, s, *test(a, b)) for b, s in pairs]
            ok = all(d * s > 0 and p < .05 for _, s, d, p in t)
            z = {k: avg(list(rate(k, also=(a,)).values())) for k in ["base"] + arms}
            if f == "F2":
                ok &= z[a] >= z["base"] / 2
            if f[:2] == "F4":
                ok &= z["base"] - z[a] >= (z["base"] - z[f[-1]]) / 2
            print(f"   {f:5s} {a}: " + "; ".join(f"against {b} {d:+.1%}, p {p:.4f}" for b, _, d, p in t) + f" -> {'YES' if ok else 'no'}")
            if f[:2] == "F4":
                d, p = test(a, a + "_rnd")
                print(f"         (not in the rule: against {a}_rnd {d:+.1%}, p {p:.4f})")
    (D / "report.done").write_text("ok")
    print("\nPRUNE_REPORT_DONE")


if __name__ == "__main__":
    main()
