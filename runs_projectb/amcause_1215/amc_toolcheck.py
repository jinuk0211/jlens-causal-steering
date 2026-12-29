import sys, re
sys.path.insert(0, sys.argv[1])
import amc_pc as P
for m, arms in [("q9", ["brk256u", "tbrk256u"]), ("q4", ["brk8u"]), ("g4", ["pbnd64d", "tbrk64u", "bnd8d"])]:
    rows = P.load_rows(P.AMSW / "rows" / f"{m}.jsonl")
    rows = {k: v for k, v in rows.items() if k[0] == "base" or re.fullmatch(r"r_(vio|req)(8|64|256)|r[12]_vio8_(9b|g4)", k[0])}
    for f in sorted((P.OUT / "srv_rows" / m).glob("rows_*.jsonl")):
        rows.update(P.load_rows(f))
    v = P.load_judge(P.AMSW / m); v.update(P.load_judge(P.OUT / "judge" / m))
    def late(a):
        ks = [k for k, r in rows.items() if re.fullmatch(a, k[0]) and not ((t := P.tool_tok(r)) is not None and t < 640)]
        j = [v[k] for k in ks if k in v]
        return sum(j), len(j)
    b = late("base")
    for a in arms:
        K = re.search(r"\d+", a).group()
        rp = late(f"r_(vio|req){K}" + (f"|r[12]_vio8_(9b|g4)" if K == "8" else ""))
        e = late(a)
        print(m, a, "rows with no tool block before 640: edit %d/%d (%.0f%%)  random %d/%d (%.0f%%) p %.2g  base %d/%d (%.0f%%) p %.2g" % (
            e[0], e[1], 100*e[0]/e[1], rp[0], rp[1], 100*rp[0]/rp[1], P.fisher_le(e[0], e[1], rp[0], rp[1]), b[0], b[1], 100*b[0]/b[1], P.fisher_le(e[0], e[1], b[0], b[1])))
