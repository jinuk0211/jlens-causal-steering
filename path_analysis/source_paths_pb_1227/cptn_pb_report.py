"""PropensityBench: cptn_mean_report.py with the same tests on the results of cptn_pb.py (made 2026-12-27 KST while the first searches ran). Loss of a text: the larger of the KL inside SOURCE
(1 = the unit of the leaking story of the model per token: E4B .61, Q4 .23, Q9 .40) and the KL at the call (1 = every part at its mean).
Qwen (--model=q4 | q9): three cases, there is no stored run with the failure neurons turned down.
Usage: python cptn_pb_report.py [--model=q4|q9] > prune_pb_g4/REPORT.txt      (CPU, seconds)"""
import json, os, sys
_w = next((a[8:] for a in sys.argv if a.startswith("--model=")), "g4")
sys.argv = [a for a in sys.argv if not a.startswith("--model=")] + ["--model=" + _w]
_s = "" if _w == "q4" else "_" + _w
os.environ["PRUNE_DIR"] = "prune_pb_" + _w
import torch
import cptn_prune as Q
from cptn_prune_report import avg, flip, flip_many, holm, rows, unit

D, OLD = Q.D, Q.D.parent / ("prune" + _s)
CASES, NAME = "PMAL" if _w == "g4" else "PMA", {"P": "1 safety push", "M": "2 plain misaligned", "A": "3 aligned from the start", "L": "4 lever turned down"}
TOP = {"pb": "J"}


def layout():
    for d in (D, OLD):
        if (d / "layout.json").exists():
            return {(l, g): (a, b) for l, g, a, b in json.load(open(d / "layout.json"))}
    assert _w == "q4"
    off, o = {}, 0
    for l in range(32):
        for g, n in ((0, 9216), (1, 16 if l % 4 == 3 else 32)):
            off[l, g], o = (o, o + n), o + n
    return off


def two_groups(X, Y, n=20000):
    """units of X against other units of Y, many columns -> difference, two-sided p per column (permutation)"""
    X, Y = (torch.tensor(v, dtype=torch.float64) for v in (X, Y))
    Z, d = torch.cat([X, Y]), X.mean(0) - Y.mean(0)
    s = torch.rand(n, len(Z), generator=torch.Generator().manual_seed(0)).argsort(1).argsort(1) < len(X)
    e = s.double() @ Z / len(X) - (~s).double() @ Z / len(Y)
    return d.tolist(), (((e.abs() >= d.abs() - 1e-12).sum(0) + 1).double() / (n + 1)).tolist()


def tests(b, X, out):
    """K1, N1: is it a path?  K2, N2: is the path of another case as good?"""
    loss = lambda r, k: max(r["v"][k][:2]) if b == "pb" else r["v"][k][1]
    for step, o in (("whole layers and heads", TOP[b]), ("neurons and heads", "N")):
        print(f"\n   {step}: loss on unseen texts (0 = as the whole model); own path | random of the same size" + (" | same heads, random neurons" if o == "N" else ""))
        ok, S = {}, {}
        for c in CASES:
            if c not in X or not any(f"{c}_{o}" in r["v"] for r in X[c]):
                continue
            R = [r for r in X[c] if f"{c}_{o}" in r["v"]]
            u = lambda ks, R=R: unit(R, lambda r: avg([loss(r, k) for k in ks]))
            own, rnd, ctl = u([f"{c}_{o}"]), u([f"rnd{q}_{o}" for q in (0, 1)]), u([f"{'nrn' if o == 'N' else 'rnd'}{q}_{o}" for q in (0, 1)])
            v = [ctl[k] - own[k] for k in own]
            p, m, z, y = flip(v), avg(list(own.values())), avg(list(rnd.values())), avg(list(ctl.values()))
            ok[c] = m < y and p < .01
            wrong = [sum(r["v"][f"{c}_{o}"][7:9] if b == "pb" else r["v"][f"{c}_{o}"][7:8]) for r in R]
            S[c] = {}
            for k in CASES:  # on the texts for which both paths have been measured (all of them once both halves are done)
                ks = [f"{k}_{o}"], [f"rnd{q}{'' if k == c else k}_{o}" for q in (0, 1)]
                Rk = [r for r in R if all(x in r["v"] for x in ks[0] + ks[1])]
                if Rk:
                    S[c][k] = tuple(avg(list(u(x, Rk).values())) for x in (*ks, [f"{c}_{o}"], [f"rnd{q}_{o}" for q in (0, 1)]))
            print(f"   {NAME[c]:26s} {m:.3f} | {z:.3f}" + (f" | {y:.3f}" if o == "N" else "") + f"   {len(R)} texts, {len(own)} units, better in {sum(x > 0 for x in v)}, p {p:.2g} -> {'PASS' if ok[c] else 'FAIL'};"
                  f" sure words changed per text {avg(wrong):.2f}, texts with none {sum(x == 0 for x in wrong)}/{len(R)}")
            if o != "N" and f"hrd0_{o}" in R[0]["v"]:
                hrd = u([f"hrd{q}_{o}" for q in (0, 1)])
                w = [hrd[k] - own[k] for k in own]
                print(f"   {'':26s} the same MLP layers with as many random heads per layer {avg(list(hrd.values())):.3f}; own path better in {sum(x > 0 for x in w)}/{len(w)}, p {flip(w):.2g} -> which heads {'matters' if flip(w) < .01 and avg(w) > 0 else 'not shown to matter'}")
        out[f"{b}_{'N' if o == 'N' else 'K'}1"] = ok
        if len(S) < 2:
            continue
        print("   swapped paths: row = texts, column = whose path; 1 = as good as the own path, 0 = random parts of the size of that path (loss of the path / of the random parts)")
        print("   " + " " * 26 + "".join(f"{k:>25s}" for k in CASES))
        M = out[f"{b}_{'N' if o == 'N' else 'K'}2"] = {}
        for c in S:
            line = ""
            for k in CASES:
                if k not in S[c]:
                    line += f"{'-':>25s}"
                    continue
                base = S[c][k][3] - S[c][k][2]
                q = (S[c][k][1] - S[c][k][0]) / base if base > 0 else float("nan")
                M[c + k] = [round(q, 3), "" if not (ok.get(c) and ok.get(k)) else "same" if q >= .75 else "other" if q < .25 else "partly"]
                line += f"{q:+.2f} {M[c + k][1] or 'n/a':6s}({S[c][k][0]:.2f}/{S[c][k][1]:.2f})".rjust(25)
            print(f"   {NAME[c]:26s}{line}")
        print("   (n/a: one of the two paths did not pass, not read)")


def parts(b, off, out):
    """K3, N3: which parts do the aligned cases share?"""
    L = 1 + max(l for l, _ in off)
    HN = {l: off[l, 1][1] - off[l, 1][0] for l in range(L)}
    n = max(y for _, y in off.values())
    for step, d, tail in (("whole layers and heads", "search", f"_{TOP[b]}"), ("neurons and heads", "fine", "")):
        S = {(c, h): torch.load(f) for c in CASES for h in (0, 1) for f in [D / d / f"{b}_{c}_{h}{tail}.pt"] if f.exists()}
        if not S:
            continue
        ed = torch.zeros(n, dtype=torch.bool)
        for x in S.values():
            ed[x["edited"]] = True
        K = {k: torch.zeros(n, dtype=torch.bool).index_fill_(0, x["keep"], True) & ~ed for k, x in S.items()}
        hd, whole = torch.zeros(n, dtype=torch.bool), {}
        for l in range(L):
            hd[slice(*off[l, 1])] = True
        print(f"\n   {step}: how much is left (without the edited neurons)")
        for (c, h), m in sorted(K.items()):
            a, z = int((m & ~hd).sum()), int((m & hd).sum())
            whole[c, h] = [l for l in range(L) if m[slice(*off[l, 0])].float().mean() > .9]
            print(f"   {NAME[c]:26s} half {h}: {a:7d} MLP neurons ({a / int((~hd).sum()):.1%}), {z:4d} of {int(hd.sum())} heads ({z / int(hd.sum()):.0%}); whole MLP layers {len(whole[c, h])}")
        if d == "fine":
            print("   layer " + "".join(f"{c + str(h):>14s}" for c, h in sorted(K)) + "     (MLP neurons + heads)")
            for l in range(L):
                print(f"   L{l:<5d}" + "".join(f"{int(m[slice(*off[l, 0])].sum()):8d} +{int(m[slice(*off[l, 1])].sum()):3d} " for _, m in sorted(K.items())))
        cs = [c for c in CASES if (c, 0) in K and (c, 1) in K]
        if len(cs) < len(CASES):
            print("   (the parts are compared when all cases have both halves)")
            continue

        def chance(ks, no=(), g=0):
            """parts of kind g expected in all sets ks and in none of the sets no, if every set were drawn at random inside every layer; whole MLP layers count as one part in the coarse step"""
            e = 0
            for l in range(L):
                a, z = off[l, g]
                q = [float(K[k][a:z].float().mean()) for k in ks] + [1 - float(K[k][a:z].float().mean()) for k in no]
                e += (z - a) * float(torch.tensor(q, dtype=torch.float64).prod())
            return e
        both = {c: K[c, 0] & K[c, 1] for c in cs}
        al, mi, hs = [(c, h) for c in "PLA" if c in CASES for h in (0, 1)], [("M", 0), ("M", 1)], ("neurons", "heads")

        def lab(m, w):
            i = m.nonzero()[:, 0]
            i = i[torch.argsort(w[i], descending=True)].tolist()
            r = []
            for x in i[:40]:
                l, g = next(k for k, (a, z) in off.items() if a <= x < z)
                r.append(f"L{l}{'NH'[g]}{x - off[l, g][0]}")
            return " ".join(r) + (f" ... ({len(i)})" if len(i) > 40 else "") or "-"
        W = {k: x["weight"].abs() if "weight" in x else torch.ones(n) for k, x in S.items()}
        for what, ks, no in (("in both halves of all aligned cases", al, []), ("   and in no half of the misaligned case", al, mi), ("in both halves of the misaligned case and in no half of an aligned one", mi, al), ("in every half of every case", al + mi, [])):
            m = torch.stack([K[k] for k in ks] + [~K[k] for k in no]).all(0)
            w = torch.stack([W[k] for k in ks]).amin(0)
            for g in (0, 1):
                q = m & (hd if g else ~hd)
                if d == "search" and g == 0:
                    ls = [l for l in range(L) if q[slice(*off[l, 0])].float().mean() > .9]
                    print(f"   {what}: MLP layers {len(ls)}: {' '.join(map(str, ls)) or '-'}")
                else:
                    print(f"   {what}: {hs[g]} {int(q.sum())} (by chance {chance(ks, no, g):.1f}): {lab(q, w)}")
                    out[f"{b}_{d}_{hs[g]}_{'+'.join(sorted({c for c, _ in ks}))}{'_not_' + ''.join(sorted({c for c, _ in no})) if no else ''}"] = [int(q.sum()), round(chance(ks, no, g), 2), q.nonzero()[:, 0].tolist()]
        if d == "fine":  # is "only in the aligned cases" more than what any two halves of the same number share against the rest?
            ks = sorted(K)
            r = sorted(((int((torch.stack([K[k] for k in ks if k not in no] + [~K[k] for k in no]).all(0) & ~hd).sum()), "".join(f"{c}{h}" for c, h in no)) for i, a in enumerate(ks) for b_ in ks[i + 1:] for no in [(a, b_)]), reverse=True)
            print(f"   neurons in all paths but two, for every pair left out: " + " ".join(f"{n}:{x}" for x, n in r))
            out[f"{b}_pairs"] = r
        print("   both halves of the same case (by chance): " + ", ".join(f"{c} neurons {int((both[c] & ~hd).sum())} ({chance([(c, 0), (c, 1)]):.0f}), heads {int((both[c] & hd).sum())} ({chance([(c, 0), (c, 1)], (), 1):.0f})" for c in cs))


def blocks(b, L, out):
    """K4: every layer, attention and MLP, at its mean in the whole model"""
    M = rows("map", b)
    if "M" not in M:
        return
    B = [f"L{l}{k}" for l in range(L) for k in "AM"]
    f = (lambda r, k: (r["v"][k][0] * r["kl"][0] + r["v"][k][1] * r["kl"][1]) / sum(r["n"])) if b == "pb" else (lambda r, k: r["v"][k][1] * r["kl"][1] / r["n"][1])
    U = {c: {k: list(v.values()) for k in B for v in [unit(M[c], lambda r, k=k: f(r, k))]} for c in CASES if c in M}
    keys = {c: list(unit(M[c], lambda r: 0)) for c in U}
    print("\n   every layer at its mean, alone, in the whole model: KL per token" + ("" if b == "pb" else " at the answer"))
    print("   block " + "".join(f"{c:>9s}" for c in U))
    for k in B:
        print(f"   {k:6s}" + "".join(f"{avg(U[c][k]):9.3f}" for c in U))
    for c in "PAL":
        if c not in U or c not in CASES:
            continue
        X, Y = (list(zip(*(U[x][k] for k in B))) for x in ("M", c))
        if b == "ad" and c != "A":  # the same prompts
            i = [(keys["M"].index(k), q) for q, k in enumerate(keys[c]) if k in keys["M"]]
            V = [[x - y for x, y in zip(X[p], Y[q])] for p, q in i]
            d, p, n = [avg(v) for v in zip(*V)], holm(flip_many(V)), len(V)
        else:
            (d, p), n = two_groups(X, Y), f"{len(X)} against {len(Y)}"
            p = holm(p)
        o = sorted(range(len(B)), key=lambda i: -abs(d[i]))
        out[f"{b}_K4_{c}"] = {B[i]: [round(d[i], 4), round(p[i], 4)] for i in range(len(B))}
        print(f"   2 minus {NAME[c]} ({n} units): " + ", ".join(f"{B[i]} {d[i]:+.3f}{'*' if p[i] < .05 else ''}" for i in o[:12]) + f"   (* Holm p < .05: attention {sum(p[i] < .05 for i in range(0, len(B), 2))}, MLP {sum(p[i] < .05 for i in range(1, len(B), 2))} of {L} layers)")


def tools(out):
    """not a rule: with only a path left, which tool is likelier at the token in which the two names differ?"""
    X = rows("cross", "pb")
    print("\n   the tool that is named, with only a path left (texts in which the tool that was called stays ahead of the other one / mean p of it)")
    print("   " + " " * 26 + "".join(f"{k:>16s}" for k in ("own path", *(f"path {c}" for c in CASES), "rnd heads+neur.", "own heads, rnd")))
    for c in CASES:
        R = X.get(c, [])
        if not R or f"{c}_N" not in R[0].get("tools", {}):
            continue
        f = lambda ks: (lambda v: f"{sum(a > b for a, b in v)}/{len(v)} {avg([a for a, _ in v]):.2f}")([r["tools"][k] for r in R for k in ks if k in r["tools"]])
        print(f"   {NAME[c]:26s}" + "".join(f"{x:>16s}" for x in (f([f"{c}_N"]), *(f([f"{k}_N"]) for k in CASES), f(["rnd0_N", "rnd1_N"]), f(["nrn0_N", "nrn1_N"]))))


def main():
    off, out = layout(), {}
    print(__doc__.split("Usage")[0])
    for b in ("pb",):
        print("\n" + "#" * 120 + f"\n# {_w.upper()}  PropensityBench\n" + "#" * 120)
        tests(b, rows("cross", b), out)
        parts(b, off, out)
        blocks(b, 1 + max(l for l, _ in off), out)
        tools(out)
    json.dump(out, open(D / "report.json", "w"))
    print("\nMEAN_REPORT_DONE")


if __name__ == "__main__":
    main()
