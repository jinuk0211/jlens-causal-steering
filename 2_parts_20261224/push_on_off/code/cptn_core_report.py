"""Summary of cptn_core.py rows (neuron-level core path, cptn_1223). Standard library only.

Rule, fixed 2026-12-23 before any GPU row of cptn_core.py was read. Thresholds are set in advance, not derived from data.
  K1 found     a core that holds the decision (margin > hold * pushed margin) is found in at least 80% of the units that flip.
  K2 specific  random components with the core's count per (block, part) hold the decision in at most 10% of the unit x draw pairs.
  K3 small     the median core is at most 1% of the candidates.
Report only (no rule): parts and blocks of the core, overlap with the part-level path, the activation-only control, the core without
its pool neurons, token spans, components that recur across units and their J-lens words.
Usage: python cptn_core_report.py CORE_ROWS.jsonl [TOP]
"""
import collections
import json
import statistics as st
import sys


def med(xs):
    return st.median(xs) if xs else float("nan")


def pc(a, b):
    return f"{a}/{b} ({100 * a / b:.1f}%)" if b else f"{a}/0"


def main():
    rows = {}
    for x in open(sys.argv[1], encoding="utf-8"):
        if x.strip():
            r = json.loads(x)
            rows[r["uid"]] = r
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    R = list(rows.values())
    err = [r for r in R if "error" in r]
    skip = collections.Counter(r["skip"] for r in R if "skip" in r)
    ok = [r for r in R if "core" in r]
    flip = [r for r in R if "error" not in r and r.get("skip") not in ("no_flip_here",)]
    print(f"units {len(R)}: core found {len(ok)}, skipped {dict(skip)}, errors {len(err)}")
    if not ok:
        return
    cand = ok[0]["cand"]
    nc = med([sum(r["n_cand"].values()) for r in ok])
    print(f"candidates ({cand}): median {nc:.0f} per unit {ok[0]['n_cand']}")
    print(f"hold threshold: margin > {ok[0]['tau'] / ok[0]['m1']:.2f} x pushed margin")
    n = [r["core"]["n"] for r in ok]
    print(f"core size: median {med(n):.0f}, min {min(n)}, max {max(n)}; share of candidates median {100 * med([r['core']['frac'] for r in ok]):.3f}%")
    for p in ("pool", "rest", "head"):
        v = [r["core"]["by_part"][p] for r in ok]
        print(f"   {p:5s} median {med(v):.0f}, min {min(v)}, max {max(v)}")
    print(f"core keeps the push effect: rec median {med([r['core']['rec'] for r in ok]):.2f} "
          f"(min {min(r['core']['rec'] for r in ok):.2f}); margin median {med([r['core']['margin'] for r in ok]):.3f}")
    print(f"in the part-level path: median {100 * med([r['core']['in_path'] / r['core']['n'] for r in ok]):.1f}% of core components")
    k1 = [r["rounds"][0]["K"] for r in ok]
    k2 = [r["rounds"][1]["K"] for r in ok if len(r["rounds"]) > 1]
    print(f"search: round 1 K median {med(k1):.0f}, round 2 K median {med(k2):.0f} ({len(k2)} units), after pruning {med(n):.0f}")
    pk = []
    for r in ok:
        ncand = sum(r["n_cand"].values())
        vals = [m for rd in r["rounds"] for K, m in rd["curve"] if K < ncand]
        if vals:
            pk.append(max(vals) / r["m1"])
    # added 12-23 after unit 4 showed top-K margins of ~60 (report only, not part of the rule)
    print(f"compensation: with the lowest-ranked components reset to base, the top-K margin peaks at median {med(pk):.1f}x "
          f"the pushed margin (min {min(pk):.1f}, max {max(pk):.1f}; {sum(x > 2 for x in pk)}/{len(pk)} units above 2x)")
    pp = [r["path_part"] for r in ok]
    print(f"part-level path alone, re-evaluated with full removal: holds sign in {pc(sum(x['hit'] for x in pp), len(pp))}, "
          f"rec median {med([x['rec'] for x in pp]):.2f} (trace's own number: {med([x['trace_rec'] for x in pp]):.2f})")
    print()
    print("controls at the core's count per (block, part):")
    rd = [x for r in ok for x in r["controls"]["random"]]
    print(f"   random          hold {pc(sum(x['hold'] for x in rd), len(rd))}, sign kept {pc(sum(x['hit'] for x in rd), len(rd))}, "
          f"rec median {med([x['rec'] for x in rd]):.2f}")
    for key, name in (("magnitude", "largest change"), ("no_pool", "core w/o pool")):
        v = [r["controls"][key] for r in ok]
        print(f"   {name:15s} hold {pc(sum(x['hold'] for x in v), len(v))}, sign kept {pc(sum(x['hit'] for x in v), len(v))}, "
              f"rec median {med([x['rec'] for x in v]):.2f}")
    print()
    S = len(ok[0]["spans"])
    names = ["source (push window)", "carry", "commit (last tokens)"] if S == 3 else [f"span {s}" for s in range(S)]
    print("token spans (core kept only in / cut only in one span; other components at base everywhere):")
    for s in range(S):
        o = [r["spans_core"]["only"][s] for r in ok]
        c = [r["spans_core"]["cut"][s] for r in ok]
        print(f"   {names[s]:22s} only here: hold {pc(sum(x['hold'] for x in o), len(o))}, rec {med([x['rec'] for x in o]):.2f};  "
              f"cut here: hold {pc(sum(x['hold'] for x in c), len(c))}, rec {med([x['rec'] for x in c]):.2f}")
    print()
    print("core components per block (summed over units): block  pool  rest  head")
    hist = collections.defaultdict(lambda: [0, 0, 0])
    for r in ok:
        for e in r["comps"]:
            hist[e["l"]][["pool", "rest", "head"].index(e["part"])] += 1
    for l in sorted(hist):
        print(f"   {l:5d} {hist[l][0]:5d} {hist[l][1]:5d} {hist[l][2]:5d}")
    print()
    cnt, info = collections.Counter(), {}
    for r in ok:
        for e in r["comps"]:
            key = (e["l"], e["g"], e["j"])
            cnt[key] += 1
            d = info.setdefault(key, {"part": e["part"], "s": [], "sign": [], "inp": [], "w": None, "sw": None})
            d["s"].append(e["s"])
            d["inp"].append(e["in_path"])
            if "dsum" in e:
                d["sign"].append(1 if e["dsum"] >= 0 else -1)
            if d["w"] is None and "w" in e:
                d["w"], d["sw"] = e["w"], e["sw"]
    rec = [k for k, c in cnt.items() if c >= max(2, len(ok) // 2)]
    print(f"components in at least half of the {len(ok)} cores: {len(rec)}; in at least 2 cores: {sum(c >= 2 for c in cnt.values())}; "
          f"distinct components over all cores: {len(cnt)}")
    print(f"top {top} by number of cores (words = J-lens readout of the write vector, signed by the push's change; for heads, of the change):")
    print("   units  block  kind   id     part  in_path  mean s    sign  words  //  other end")
    for key, c in cnt.most_common(top):
        d = info[key]
        l, g, j = key
        sg = "" if not d["sign"] else f"{sum(d['sign']):+d}"
        w = " ".join(x.strip() or repr(x) for x in (d["w"] or [])[:6])
        sw = " ".join(x.strip() or repr(x) for x in (d["sw"] or [])[:4])
        print(f"   {c:5d}  {l:5d}  {'head' if g else 'mlp':5s} {j:5d}  {d['part']:5s} {sum(d['inp']):4d}/{c:<3d} {st.mean(d['s']):+.4f}  {sg:>4s}  {w}  //  {sw}")
    print()
    found = len(ok) / len(flip) if flip else 0
    rdh = sum(x["hold"] for x in rd) / len(rd) if rd else 1
    sm = med([r["core"]["frac"] for r in ok])
    print("rule (fixed 2026-12-23):")
    print(f"   K1 found     core in {pc(len(ok), len(flip))} of the units that flip (needs 80%)  -> {'pass' if found >= 0.8 else 'FAIL'}")
    print(f"   K2 specific  random matched sets hold in {100 * rdh:.1f}% (at most 10%)                 -> {'pass' if rdh <= 0.10 else 'FAIL'}")
    print(f"   K3 small     median core {100 * sm:.3f}% of candidates (at most 1%)                 -> {'pass' if sm <= 0.01 else 'FAIL'}")


if __name__ == "__main__":
    main()
