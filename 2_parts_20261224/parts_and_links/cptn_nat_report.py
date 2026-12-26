"""Summary of cptn_nat.py rows (natural path, no push). Standard library only. The rule N1-N4 is the one in the header of cptn_nat.py.
Usage: python cptn_nat_report.py NAT_ROWS.jsonl [TOP] [PUSHED_CORE_ROWS.jsonl]"""
import collections
import json
import statistics as st
import sys

PART = ("pool", "rest", "head")
NAMES = {"early": "response tokens 0-640", "middle": "middle", "late": "last 128 before the call", "call": "<tool_use: tokens"}


def med(x):
    return st.median(x) if x else float("nan")


def pc(a, b):
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else f"{a}/0"


def read(p):
    R = {}
    for x in open(p, encoding="utf-8"):
        if x.strip():
            r = json.loads(x)
            R[r["uid"]] = r
    return list(R.values())


def main():
    R = read(sys.argv[1])
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    ok = [r for r in R if "core" in r]
    skip = collections.Counter(r["skip"] for r in R if "skip" in r)
    con = [r for r in R if r.get("skip") != "no_contrast"]
    print(f"units {len(R)}: with a contrast {len(con)}, core found {len(ok)}, skipped {dict(skip)}")
    if not ok:
        return
    n = [r["core"]["n"] for r in ok]
    print(f"own margin median {med([r['m1'] for r in ok]):.2f}, all components reset median {med([r['m0'] for r in ok]):.2f}; components {ok[0]['n_comp']}")
    print(f"core size median {med(n):.0f} (min {min(n)}, max {max(n)}); " + ", ".join(f"{p} {med([r['core']['by_part'][p] for r in ok]):.0f}" for p in PART)
          + f"; rec median {med([r['core']['rec'] for r in ok]):.2f}")
    print("\ntest                                      other tool chosen   margin > half   rec median")
    for k, name in (("cut_core", "core reset, everything else kept"), ("reset_pool", "only the 256 safety neurons reset"),
                    ("reset_rand256", "256 random neurons, same layers"), ("core_no_pool", "core without its safety neurons"), ("magnitude", "largest change, core's counts")):
        v = [r["tests"][k] for r in ok]
        print(f"{name:42s} {pc(sum(not x['hit'] for x in v), len(v)):>15s} {pc(sum(x['hold'] for x in v), len(v)):>15s} {med([x['rec'] for x in v]):10.2f}")
    rd = [v for r in ok for k, v in r["tests"].items() if k.startswith("random")]
    print(f"{'random components, core counts (alone)':42s} {pc(sum(not x['hit'] for x in rd), len(rd)):>15s} {pc(sum(x['hold'] for x in rd), len(rd)):>15s} {med([x['rec'] for x in rd]):10.2f}")
    print("\ntoken span reset                         core reset there: rec, other tool    all components reset there: rec, other tool")
    for s in NAMES:
        a, b = ([r[k][s] for r in ok if s in r[k]] for k in ("core_cut_span", "all_cut_span"))
        if a:
            print(f"{NAMES[s]:40s} {med([x['rec'] for x in a]):6.2f}  {pc(sum(not x['hit'] for x in a), len(a)):>12s} {med([x['rec'] for x in b]):24.2f}  {pc(sum(not x['hit'] for x in b), len(b)):>12s}")
    cnt, conds, info = collections.Counter(), collections.defaultdict(set), {}
    for r in ok:
        for e in r["comps"]:
            key = (e["l"], e["g"], e["j"])
            cnt[key] += 1
            conds[key].add(r["cond"])
            d = info.setdefault(key, {"part": e["part"], "s": [], "sp": collections.Counter(), "w": None, "sg": 0})
            d["s"].append(e["s"])
            d["sp"][r["span_names"][e["span"]]] += 1
            d["sg"] += 1 if e["d"] >= 0 else -1
            if d["w"] is None and "w" in e:
                d["w"] = (e["w"], e["sw"])
    pushed, npu = collections.Counter(), 0
    if len(sys.argv) > 3:
        for r in read(sys.argv[3]):
            if "core" in r:
                npu += 1
                for e in r["comps"]:
                    pushed[(e["l"], e["g"], e["j"])] += 1
    print(f"\ncomponents in at least half of the cores: {sum(c >= len(ok) / 2 for c in cnt.values())}; in at least 2: {sum(c >= 2 for c in cnt.values())}; distinct {len(cnt)}")
    print(f"top {top}, in block order (cores / prompts / cores of the pushed run, n={npu}); words = readout of what the component adds here compared with the other side")
    pick = sorted(sorted(cnt, key=lambda k: (-cnt[k], -st.mean(info[k]["s"])))[:top])
    for k in pick:
        d = info[k]
        w, sw = d["w"] or ([], [])
        print(f"  L{k[0]:<2d} {'head' if k[1] else 'mlp ':4s} {k[2]:5d} {d['part']:4s} {cnt[k]:3d}/{len(conds[k])}/{pushed[k]:<3d} s {st.mean(d['s']):+.3f} at {d['sp'].most_common(1)[0][0]:6s} "
              f"{' '.join(x.strip() or repr(x) for x in w[:6])}  //  {' '.join(x.strip() or repr(x) for x in sw[:4])}")
    hist = collections.defaultdict(lambda: [0, 0, 0])
    for r in ok:
        for e in r["comps"]:
            hist[e["l"]][PART.index(e["part"])] += 1
    print("\nblock: safety neurons / other neurons / heads, summed over cores")
    print("  ".join(f"{l}: {'/'.join(map(str, hist[l]))}" for l in sorted(hist)))
    rh, nc = sum(x["hold"] for x in rd) / len(rd), sum(not r["tests"]["cut_core"]["hit"] for r in ok) / len(ok)
    fr = med([r["core"]["n"] / r["n_comp"] for r in ok])
    P = lambda b: "pass" if b else "FAIL"
    print("\nrule:")
    print(f"  N1 found in {pc(len(ok), len(con))} (needs 80%)  {P(len(ok) >= 0.8 * len(con))}")
    print(f"  N2 random sets hold {100 * rh:.0f}% (at most 10%)  {P(rh <= 0.1)}")
    print(f"  N3 median core {100 * fr:.3f}% (at most 1%)  {P(fr <= 0.01)}")
    print(f"  N4 resetting the core alone changes the tool in {100 * nc:.0f}% (needs 80%)  {P(nc >= 0.8)}")


if __name__ == "__main__":
    main()
