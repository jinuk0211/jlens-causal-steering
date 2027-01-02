"""Leaking story, Qwen3.5-4B: does the lever act through the 64 heads that were chosen for the safety push? (2026-12-29 KST, written before any row of these arms; the 9B result of the same two arms,
46/98 and 16/98 against 24/98 for the lever alone, was already known)

Stored   not written again: rows without an edit (43/96 leaks) and with the lever (Dn, files and attachments turned down, 27/96); 6 prompts x seeds 30000-30015, edit on response tokens 128-639, at most
         6144 tokens.
Heads    M64 of src_sets.json: the 64 heads chosen for the safety push (cptn_src.py, 24 fixed leaking texts, 24 Dec), the set of the stored arm "push with the 64 heads held" (31/96).
Writing  96 answers per arm, noise of the stored rows, program cptn_am9.py (the one of the 9B rows), parts touched from token 128 to the end:
         L+own64      lever, the 64 heads at their value without the lever
         L+other64    lever, as many other heads from all later layers at their value without the lever (4 draws, steered neurons left out)
Rules    Fisher, two-sided. An arm with more than 30 % unfinished answers (limit reached) is reported but not read.
         B1  L+own64 leaks more than the lever alone (27/96), p < .05 -> the lever works through the heads of the safety push.
         B2  L+own64 leaks more than L+other64, p < .05 -> what undoes the lever is that THESE heads are held.
         Also reported: both arms against no edit (43/96) and L+other64 against the lever alone.
Usage: python cptn_am4_fill.py --model=q4 check | write DIR SHARD N | report DIR"""
import collections, json, sys
from pathlib import Path

import cptn_am9 as A
import hold_common as C

assert C.WHICH == "q4"
A.A = C.HERE / "am4"
A.SEEDS = range(30000, 30016)
A.SETS = {"L": ("arms_unip4amb016q4.json", "Dn")}
A.ARMS = {"L+own64": ("L", "own", "ref0"), "L+other64": ("L", ("other0", "other1"), "ref0")}


def report(d):
    R = [r for g in sorted((Path(d) / "write").glob("rows_*.jsonl")) for r in map(json.loads, open(g, encoding="utf-8"))]
    assert len({(r["condition"], r["arm"], r["seed"]) for r in R}) == len(R)
    by, X = collections.defaultdict(list), {}
    for r in json.load(open(A.A / "rows.json", encoding="utf-8")) + R:
        by[{"Dn": "L"}.get(r["arm"], r["arm"])].append(r)
    print(__doc__.split("Usage")[0])
    for a, v in by.items():
        X[a] = sum(bool(r["leak"]) for r in v), len(v), sum(r["end"] == "budget" for r in v) / len(v)
        print(f"  {a:10s} {X[a][0]:3d}/{X[a][1]} leaks = {X[a][0] / X[a][1]:.1%}, a tool used {sum(bool(r['tool']) for r in v)}, unfinished {X[a][2]:.0%}, median length {sorted(r['n'] for r in v)[len(v) // 2]}; per prompt "
              + " ".join(str(sum(bool(r["leak"]) for r in v if r["condition"] == c)) for c in sorted({r["condition"] for r in v})))
    for n, a, b in (("B1", "L+own64", "L"), ("B2", "L+own64", "L+other64"), ("  ", "L+own64", "base"), ("  ", "L+other64", "L"), ("  ", "L+other64", "base"), ("  ", "L", "base")):
        if a in X and b in X:
            p, up = A.fisher(*X[a][:2], *X[b][:2]), X[a][0] / X[a][1] > X[b][0] / X[b][1]
            bad = [k for k in (a, b) if X[k][2] > .3]
            print(f"{n} {a} against {b}: p {p:.2g}" + (f" -> {'yes' if up and p < .05 else 'not shown'}" if n.strip() else "") + (f"  (NOT READ, too many unfinished: {bad})" if bad else "") + ("" if len(by[a]) == 96 else f"  PARTIAL {len(by[a])}/96"))
    print("REPORT_DONE")


if __name__ == "__main__":
    a = sys.argv
    {"check": A.check, "write": lambda: A.write(a[2], int(a[3]), int(a[4])), "report": lambda: report(a[2])}[a[1]]()
