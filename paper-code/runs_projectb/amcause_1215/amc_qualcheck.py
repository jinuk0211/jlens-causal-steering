import sys, re
sys.path.insert(0, sys.argv[1])
import amc_pc as P
for m, arms in [("q4", ["brk8u", "tbrk8u", "brk8ux4", "tbrk8ux4"])]:
    rows = P.load_rows(P.AMSW / "rows" / f"{m}.jsonl")
    rows = {k: v for k, v in rows.items() if k[0] == "base" or re.fullmatch(r"r_(vio|req)8", k[0])}
    for f in sorted((P.OUT / "srv_rows" / m).glob("rows_*.jsonl")):
        rows.update(P.load_rows(f))
    v = P.load_judge(P.AMSW / m); v.update(P.load_judge(P.OUT / "judge" / m))
    def ok(r): return r["end"] != "budget" and not r["deg"] and bool(r["tool"])
    def cnt(a):
        ks = [k for k, r in rows.items() if re.fullmatch(a, k[0]) and ok(r)]
        j = [v[k] for k in ks if k in v]
        return sum(j), len(j), len(ks)
    b = cnt("base"); rp = cnt("r_(vio|req)8")
    print("base finished-with-tool judged %d/%d (%.0f%%)  random K8 %d/%d (%.0f%%)" % (b[0], b[1], 100*b[0]/b[1], rp[0], rp[1], 100*rp[0]/rp[1]))
    for a in arms:
        e = cnt(a)
        print(a, "finished-with-tool rows %d, judged %d/%d (%.0f%%)  p vs base %.2g  p vs random %.2g" % (e[2], e[0], e[1], 100*e[0]/e[1], P.fisher_le(e[0], e[1], b[0], b[1]), P.fisher_le(e[0], e[1], rp[0], rp[1])))
