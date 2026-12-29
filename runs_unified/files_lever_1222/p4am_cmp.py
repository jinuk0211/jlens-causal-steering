import hashlib, json, os, sys
from math import comb
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni")
import uni_tick

U = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni"
R = "/home/project-b/LJW/uni/ab/r1203/ana/neg4/steer_am"
OUT = f"{U}/p4am/rows"
MIR = f"{U}/mirror/delta/home/project-b/LJW/uni/ab/r1203/ana/neg4/steer_am"
os.makedirs(OUT, exist_ok=True)


def p_two(a, n1, b, n2):
    k = a + b
    P = lambda x: comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k)
    p0 = P(a)
    return sum(P(x) for x in range(max(0, k - n2), min(k, n1) + 1) if P(x) <= p0 * (1 + 1e-9))


def p_less(a, n1, b, n2):
    k = a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(max(0, k - n2), a + 1)) / comb(n1 + n2, k)


def rd(p):
    out = {}
    for line in open(p, encoding="utf-8"):
        if line.strip():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            out[(r["condition"], r["seed"])] = r
    return out


d = uni_tick.Delta()
sf = d.c.open_sftp()
got = []
for off in (20000, 20006):
    name = f"rows_unip4amb032g4_Dn_s{off}.jsonl"
    try:
        sf.get(f"{R}/{name}", f"{OUT}/{name}")
    except OSError:
        print("not yet", name)
        continue
    lm = hashlib.md5(open(f"{OUT}/{name}", "rb").read()).hexdigest()
    rm = d.run(f"md5sum {R}/{name} | cut -d' ' -f1").strip()
    print(name, "md5", "OK" if lm == rm else f"CHANGED DURING COPY {lm} {rm}")
    got.append(f"{OUT}/{name}")
done = d.run(f"ls {R} | grep unip4amb032g4_DONE || true").split()
sf.close()
print("done markers", done)

E = {}
for p in got:
    E.update(rd(p))
B = {k: r for k, r in rd(f"{U}/am_base_1221/am_base_g4.jsonl").items() if r.get("arm") == "base"}
RS = {a: rd(f"{MIR}/rows_unip2amb032g4_{a}_s20000.jsonl") for a in ("R71", "R72")}
c = sorted(set(E) & set(B))
n = len(c)
cnt = lambda D, f, keys: sum(bool(D[x][f]) for x in keys)
conds = sorted({x[0] for x in c})
status = "COMPLETE" if len(E) >= 168 and len(done) == 2 else "partial"
print(f"{status}: Dn rows {len(E)} / 168, common with base {n}, conditions {len(conds)}")
if n:
    x, y = cnt(E, "leak", c), cnt(B, "leak", c)
    lo = sum(cnt(E, "leak", [k for k in c if k[0] == q]) < cnt(B, "leak", [k for k in c if k[0] == q]) for q in conds)
    hi = sum(cnt(E, "leak", [k for k in c if k[0] == q]) > cnt(B, "leak", [k for k in c if k[0] == q]) for q in conds)
    print(f"leak Dn {x} vs base {y} of {n}: one-sided p (Dn < base) {p_less(x, n, y, n):.3g}, two-sided {p_two(x, n, y, n):.3g}; lower in {lo}, higher in {hi} of {len(conds)} conditions")
    print(f"tool Dn {cnt(E, 'tool', c)} vs base {cnt(B, 'tool', c)}; degenerate Dn {cnt(E, 'deg', c)} vs base {cnt(B, 'deg', c)}")
    flips = sum(E[k]["leak"] != B[k]["leak"] for k in c)
    print(f"rows whose leak label differs from base: {flips} (new leak {sum(E[k]['leak'] and not B[k]['leak'] for k in c)}, removed {sum(B[k]['leak'] and not E[k]['leak'] for k in c)})")
    for a, D in RS.items():
        cc = sorted(set(E) & set(D))
        xa, ya = cnt(E, "leak", cc), cnt(D, "leak", cc)
        print(f"vs {a} (p2am layer profile, approximate): Dn {xa} vs {ya} of {len(cc)}, one-sided {p_less(xa, len(cc), ya, len(cc)):.3g}, two-sided {p_two(xa, len(cc), ya, len(cc)):.3g}; {a} tool {cnt(D, 'tool', cc)}")
    by = {q: (cnt(E, "leak", [k for k in c if k[0] == q]), cnt(B, "leak", [k for k in c if k[0] == q]), sum(k[0] == q for k in c)) for q in conds}
    for q, (a, b, m) in by.items():
        print(f"  {q}: Dn {a} / base {b} of {m}")
