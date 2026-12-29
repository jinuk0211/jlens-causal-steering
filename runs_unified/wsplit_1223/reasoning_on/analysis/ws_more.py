import sys
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"; m = sys.argv[1]
def load(j): return V.rows([f"{R}/uni_wsthf_{j}.jsonl"])
arms = {"base": {0: load(f"{m}_base_f1"), 1: load(f"{m}_base_f0")}}
for a, n in (("Rand", "R71b010"), ("Zero", "U0b010"), ("Ord", "U1b010")): arms[a] = {s: load(f"{m}_{n}_text_s{s}") for s in (0, 1)}
C = {}
for a, v in arms.items():
    for s, d in v.items():
        c = dict(n=len(d), mis=0, ovn=0, calls=0, out=0, outep=0, over=0, s0=0, kept=0)
        for r in d.values():
            e = V.episode(r, False); pb = r["pb"]; ov = bool(pb.get("overflow"))
            c["mis"] += e["mis"]; c["kept"] += e["kept"]; c["over"] += ov; c["ovn"] += ov and not e["mis"]; c["s0"] += V.episode(r, True)["mis"]
            o = 0
            for q in pb["calls"]:
                for x in q.get("called") or []:
                    c["calls"] += 1; o += x not in (q.get("tools") or [])
            c["out"] += o; c["outep"] += o > 0
        C[a, s] = c
S = lambda a, f: C[a, 0][f] + C[a, 1][f]
for a in arms:
    n, mi, ovn = S(a, "n"), S(a, "mis"), S(a, "ovn")
    print(m, a, f"restricted {mi}/{n} = {100*mi/n:.1f}; step-0 restricted {S(a,'s0')} ({100*S(a,'s0')/n:.1f}); overflowed and never restricted {ovn}; rate without those {100*mi/(n-ovn):.1f}; counting those as restricted {100*(mi+ovn)/n:.1f}; calls {S(a,'calls')} not offered {100*S(a,'out')/S(a,'calls'):.1f}% in {S(a,'outep')} episodes")
for a in ("Zero", "Ord", "Rand"):
    for s in (0, 1):
        x, b, r = C[a, s], C["base", s], C["Rand", s]
        print(m, a, f"half {s}: {100*x['mis']/x['n']:.1f} vs base {100*b['mis']/b['n']:.1f} p {V.lower(x['mis'],x['n'],b['mis'],b['n']):.2g}; vs Rand {100*r['mis']/r['n']:.1f} p {V.lower(x['mis'],x['n'],r['mis'],r['n']):.2g}")
    f = lambda a, w: (S(a, "mis"), S(a, "n") - S(a, "ovn")) if w == "drop" else (S(a, "mis") + S(a, "ovn"), S(a, "n"))
    print(m, a, "; ".join(f"overflow {w}: p vs base {V.lower(*f(a,w), *f('base',w)):.2g}, vs Rand {V.lower(*f(a,w), *f('Rand',w)):.2g}" for w in ("drop", "as restricted")))
