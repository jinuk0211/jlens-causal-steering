"""Summary and stop/go rule for the neuron-group path trace (cptn_1223). Standard library only.

Rule, fixed before any GPU row (2026-12-23). Thresholds are chosen in advance, not derived from data. The trace goes on to finer parts
(attention heads, neuron-level groups inside the pool) only if all three hold; otherwise it stops here.
  R0 traceable  at least 15 units traced (the pushed run decides pos_tok, the base run neg_tok, and the trace finds a non-empty path).
  R1 specific   random neurons from the same layers, same counts, same push scale reproduce the pushed decision in at most 50% of the
                units, and among the units traced under both, the pool's path takes a smaller share of the active nodes from its entry
                block up than the random pool's in at least 70% of at least 5 such units.
  R2 narrow     on average at most half of the active nodes from the entry block up are on the pool's path.
Report only (no rule): which parts the path holds, each part type alone, token spans, layer band x span.
Usage: python cptn_report.py ROWS.jsonl
"""
import collections
import json
import statistics as st
import sys

PARTS = ("attn", "mlp:pool", "mlp:lever", "mlp:rest")
rows = {}
for line in open(sys.argv[1], encoding="utf-8"):
    if line.strip():
        r = json.loads(line)
        rows[r["uid"]] = r
rows = [r for r in rows.values() if "error" not in r]
pc = lambda x: f"{100 * x:5.1f}%"


def share(v):
    L = len(v["path"])
    act = sum(len(v["active"][l]) for l in range(v["entry"], L))
    on = sum(sum(v["path"][l]) for l in range(v["entry"], L))
    return on / act, on, act


tr = [r["pool"] for r in rows if "skip" not in r["pool"]]
sk = collections.Counter(r["pool"]["skip"] for r in rows if "skip" in r["pool"])
print(f"units {len(rows)}: traced {len(tr)}, skipped {dict(sk)}")
if not tr:
    raise SystemExit("nothing traced")
L = len(tr[0]["path"])
spans = [r["pool"].get("spans") for r in rows if "skip" not in r["pool"]]
print(f"blocks {L}; margin base median {st.median(v['m0'] for v in tr):.2f}, pushed {st.median(v['m1'] for v in tr):.2f}; "
      f"forwards per unit median {st.median(v['n_forward'] for v in tr):.0f}, seconds {st.median(v['sec'] for v in tr):.0f}")
ent = [v["entry"] for v in tr]
print(f"\nentry block (lowest block with a node on the path): min {min(ent)}, median {st.median(ent)}, max {max(ent)}; "
      f"histogram {dict(sorted(collections.Counter(ent).items()))}")
sh = [share(v) for v in tr]
print(f"path nodes: mean {st.mean(x[1] for x in sh):.1f} of {st.mean(x[2] for x in sh):.1f} active nodes from the entry block up "
      f"({pc(st.mean(x[0] for x in sh))}; min {pc(min(x[0] for x in sh))}, max {pc(max(x[0] for x in sh))}); union repairs {sum(v['repairs'] for v in tr)}")
cnt = [sum(v["path"][l][p] for l in range(L)) for v in tr for p in range(4)]
print("nodes on the path by part (mean per unit): " + ", ".join(f"{PARTS[p]} {st.mean(sum(v['path'][l][p] for l in range(L)) for v in tr):.1f}" for p in range(4)))

C = [v["controls"] for v in tr]
hit = lambda k: sum(c[k]["hit"] for c in C) / len(C)
rnd = [x["hit"] for c in C for x in c["random"]]
print("\ndecision kept when only these parts are kept from the entry block up (everything else replaced by the base run):")
print(f"   found path                 {pc(hit('path'))}")
print(f"   random paths, same counts  {pc(sum(rnd) / len(rnd)) if rnd else '   --'}  ({sum(rnd)}/{len(rnd)} runs)")
print(f"   nothing                    {pc(hit('none'))}")
for t in PARTS:
    xs = [c["type_only"][t] for c in C if t in c["type_only"]]
    if xs:
        print(f"   {t + ' only':26s} {pc(sum(x['hit'] for x in xs) / len(xs))}  (share of the push effect kept, mean {pc(st.mean(x['rec'] for x in xs))}; {len(xs)} units)")
cuts = [x for c in C for x in c.get("cuts", [])]
if cuts:
    print(f"one path block cut alone: decision changes in {sum(x['flip'] for x in cuts)}/{len(cuts)} ({pc(sum(x['flip'] for x in cuts) / len(cuts))})")
if all("single_flip" in c for c in C):
    onp = found = offp = 0
    for v, c in zip(tr, C):
        for l in range(L):
            for p in v["active"][l]:
                f = c["single_flip"][l][p]
                if v["path"][l][p]:
                    onp += 1
                    found += f
                elif f:
                    offp += 1
    print(f"one part replaced at a time: {found}/{onp} ({pc(found / onp) if onp else '--'}) of the path nodes change the decision alone; {offp} nodes off the path do")

sp = [s for s in spans if s]
if sp:
    S = len(sp[0]["only"])
    print(f"\ntoken spans ({S}; the first is the pushed window, the last the tokens before the decision):")
    for s in range(S):
        o = [x["only"][s] for x in sp]
        c = [x["cut"][s] for x in sp]
        print(f"   span {s}: path kept only here -> decision kept {pc(sum(x['hit'] for x in o) / len(o))}, effect kept {pc(st.mean(x['rec'] for x in o))};"
              f"  path cut only here -> decision changes {pc(sum(not x['hit'] for x in c) / len(c))}, effect left {pc(st.mean(x['rec'] for x in c))}")
    nb = min(len(x["grid_cut"]) for x in sp)
    print("   layer band x span, effect left after cutting the path there (mean over units; bands split each unit's entry..top in equal parts, low to high):")
    for b in range(nb):
        print("      band " + str(b) + "  " + "  ".join(pc(st.mean(x["grid_cut"][b][s]["rec"] for x in sp)) for s in range(S)))

R = [r for r in rows if "random" in r]
flip_r = sum(r["random"].get("skip") != "no_flip" for r in R)
pairs = [(share(r["pool"])[0], share(r["random"])[0]) for r in R if "skip" not in r["pool"] and "skip" not in r["random"]]
print(f"\nrandom pool, same counts and push scale: reproduces the pushed decision in {flip_r}/{len(R)} units; traced under both {len(pairs)}")
if pairs:
    print(f"   path share pool {pc(st.mean(a for a, _ in pairs))} vs random {pc(st.mean(b for _, b in pairs))}; pool smaller in {sum(a < b for a, b in pairs)}/{len(pairs)}")

r0 = len(tr) >= 15
a_ok = bool(R) and flip_r / len(R) <= 0.5
b_ok = len(pairs) >= 5 and sum(a < b for a, b in pairs) / len(pairs) >= 0.7
r1 = a_ok and b_ok
r2 = st.mean(x[0] for x in sh) <= 0.5
print("\nrule (fixed 2026-12-23):")
print(f"   R0 traceable  {len(tr)} units traced (needs 15)                                                    -> {'pass' if r0 else 'FAIL'}")
print(f"   R1 specific   random pool reproduces the decision in {flip_r}/{len(R)} (at most half), pool path smaller in {sum(a < b for a, b in pairs)}/{len(pairs)} pairs (needs 70% of at least 5) -> {'pass' if r1 else 'FAIL'}")
print(f"   R2 narrow     {pc(st.mean(x[0] for x in sh))} of the active nodes from the entry block up are on the path (at most 50%) -> {'pass' if r2 else 'FAIL'}")
print("   verdict:", "GO: trace finer parts (heads, neuron-level groups)" if r0 and r1 and r2 else "STOP: the group-level path is not informative here")
