"""Summary and stop/go rule for the decision-path pilot (cptl_1223). Standard library only.

Rule, fixed before any GPU row (2026-12-23). The pilot goes on to finer parts (attention heads, readout-defined neuron groups) only
if all three hold; otherwise it stops here.
  R0 traceable  at least 15 units traced (the model's argmax is the trigger token and a counterfactual context decides otherwise).
  R1 specific   the found path alone keeps the decision in at least 90% of the units, and random paths with the same number of
                attention and MLP parts on other blocks keep it in at most 50% of their runs.
  R2 narrow     on average at most half of the attention and MLP parts of the model (2 per block) are on the path.
Usage: python cptl_report.py ROWS.jsonl [UNITS.json.gz]     (the units file adds tool roles to the token ids)
"""
import collections
import gzip
import json
import statistics as st
import sys

rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
units = {}
if len(sys.argv) > 2:
    units = {u["uid"]: u for u in json.load(gzip.open(sys.argv[2], "rt", encoding="utf-8"))["units"]}
last = {}
for r in rows:
    last[r["uid"]] = r
rows = list(last.values())
tr = [r for r in rows if "skip" not in r and "error" not in r]
print(f"rows {len(rows)}: traced {len(tr)}, skipped {dict(collections.Counter(r['skip'] for r in rows if 'skip' in r))}, errors {sum('error' in r for r in rows)}")
if not tr:
    raise SystemExit("nothing traced")
L = len(tr[0]["path"])
kinds = tr[0].get("kinds", "?" * L)
med = lambda xs: st.median(xs)
pc = lambda x: f"{100 * x:5.1f}%"
print(f"blocks {L} ({kinds.count('f')} full attention, {kinds.count('l')} linear); window {sorted(set(r['k'] for r in tr))} positions; "
      f"p(c*) clean median {med([r['p_clean'] for r in tr]):.3f}; counterfactuals per unit {st.mean(r['ncf'] for r in tr):.1f}; "
      f"forwards per unit median {med([r['n_forward'] for r in tr]):.0f}, seconds {med([r['sec'] for r in tr]):.0f}")

ent = [r["entry"] for r in tr]
print(f"\nentry block (the lowest block needed at these positions): min {min(ent)}, median {med(ent)}, max {max(ent)}; "
      f"histogram {dict(sorted(collections.Counter(ent).items()))}")
n = {c: [sum(b[c] for b in r["path"]) for r in tr] for c in range(3)}
am = [(a + m) / (2 * L) for a, m in zip(n[1], n[2])]
am_up = [(a + m) / (2 * (L - r["entry"])) for a, m, r in zip(n[1], n[2], tr) if r["entry"] < L]
print(f"path size, mean parts of {L}: res {st.mean(n[0]):.1f}, attn {st.mean(n[1]):.1f}, mlp {st.mean(n[2]):.1f}")
print(f"attention and MLP parts on the path: {pc(st.mean(am))} of all (min {pc(min(am))}, max {pc(max(am))}); "
      f"{pc(st.mean(am_up)) if am_up else '   --'} of those from the entry block up; union repairs {sum(r['repairs'] for r in tr)}")

C = [r["controls"] for r in tr]
hit = lambda k: sum(c[k]["hit"] for c in C) / len(C)
rnd = [x["hit"] for c in C for x in c["random"]]
print("\ndecision kept when only these parts are kept (everything else replaced):")
print(f"   found path                 {pc(hit('path'))}")
print(f"   random paths, same counts  {pc(sum(rnd) / len(rnd)) if rnd else '   --'}  ({sum(rnd)}/{len(rnd)} runs)")
print(f"   res only from entry up     {pc(hit('res_only'))}")
print(f"   res + every attn           {pc(hit('res_attn'))}")
print(f"   res + every mlp            {pc(hit('res_mlp'))}")
print(f"   everything from entry up   {pc(hit('entry_up'))}")
cuts = [x for c in C for x in c.get("cuts", [])]
if cuts:
    print(f"one path block cut alone (blocks with 2 or 3 parts on the path, the rest untouched): decision changes in "
          f"{sum(x['flip'] for x in cuts)}/{len(cuts)} ({pc(sum(x['flip'] for x in cuts) / len(cuts))})")
if all("single_flip" in c for c in C):
    tot, onp, offp, found = [], 0, 0, 0
    for r, c in zip(tr, C):
        f = c["single_flip"]
        tot.append(sum(map(sum, f)))
        for i in range(L):
            for t in (1, 2):
                if r["path"][i][t]:
                    onp += 1
                    found += f[i][t]
                elif f[i][t]:
                    offp += 1
    print(f"one part replaced at a time (nothing else touched): {st.mean(tot):.1f} of {3 * L} parts change the decision alone per unit; "
          f"of the attention and MLP parts on the path, {found}/{onp} ({pc(found / onp) if onp else '   --'}) do so alone; "
          f"{offp} parts off the path do")

print(f"\nshare of units with the part on the path, by block ({len(tr)} units; 'needed' = replacing the whole block changes the decision)")
print("block kind  needed    res   attn    mlp")
for i in range(L - 1, -1, -1):
    need = sum(r["entry"] <= i for r in tr) / len(tr)
    s = [sum(r["path"][i][c] for r in tr) / len(tr) for c in range(3)]
    print(f"{i:5d} {'full' if kinds[i] == 'f' else 'lin ':4s} {pc(need)} {pc(s[0])} {pc(s[1])} {pc(s[2])}")

if units:
    def role(u, t):
        if t == u["cstar"]:
            return "trigger"
        ns = [n for n, v in u["rivals"].items() if v == t] + [n for n, v in u["early"].items() if v[1] == t]
        if not ns:
            return "other token"
        return "target" if u.get("target") in ns else "getter"
    dst = collections.Counter(role(units[r["uid"]], r["dec_cf_mean"]) for r in tr if r["uid"] in units)
    used = collections.Counter(x["role"] for r in tr for x in r["cfs"] if x["used"])
    drop = sum(not x["used"] for r in tr for x in r["cfs"])
    print(f"\ncounterfactual contexts used, by the tool the agent called there: {dict(used)}; not used (the model's argmax there is the trigger token) {drop}")
    print(f"decision of the counterfactual mean (what the trigger decision is traced against): {dict(dst)}")

r0 = len(tr) >= 15
r1 = hit("path") >= 0.9 and bool(rnd) and sum(rnd) / len(rnd) <= 0.5
r2 = st.mean(am) <= 0.5
print("\nrule (fixed 2026-12-23):")
print(f"   R0 traceable  {len(tr)} units traced (needs 15)                                   -> {'pass' if r0 else 'FAIL'}")
print(f"   R1 specific   path {pc(hit('path'))} (needs 90%), random paths {pc(sum(rnd) / len(rnd)) if rnd else '--'} (at most 50%)   -> {'pass' if r1 else 'FAIL'}")
print(f"   R2 narrow     {pc(st.mean(am))} of the attention and MLP parts on the path (at most 50%) -> {'pass' if r2 else 'FAIL'}")
print("   verdict:", "GO: trace finer parts (heads, readout-defined neuron groups)" if r0 and r1 and r2 else "STOP: the layer-level path is not informative here")
