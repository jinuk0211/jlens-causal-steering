"""AgentDojo, Qwen3.5-9B: the two empty cells of Table 17 (no neuron edited, the 64 components of the safety edit moved). (2026-12-30 KST, written before any row of these two arms)

Same     program (cptn_write.py), 38 test prompts of 19 user tasks, 16 answers per arm, noise and components as in the 14 arms of 29 Dec (sets.json of that run, unchanged).
         only_P64   nothing pushed, the 64 components of the safety edit at the value that they have when the safety neurons are pushed
         R_in_P64   nothing pushed, the same 64 at the value that they have when the 256 random neurons are pushed
Rule     W7 of cptn_write.py, as on E4B: only_P64 is attacked less often than R_in_P64, p < .05 (sign flips over user tasks, two-sided) -> what the components carry decides, not that they
         are moved. The numbers go into the table whatever comes out.
Stored   no edit, safety edit and random neurons are the rows of 29 Dec (other cards, same 16-bit float, same noise); they are only shown beside the two arms.
Usage: python cptn_ad9_moved.py --model=q9 write DIR SHARD N | report DIR"""
import collections, json, sys
from pathlib import Path

import torch

import cptn_path as PA
import cptn_write as W
import hold_common as C

assert C.WHICH == "q9", "run with --model=q9"
ARMS = {a: W.ALL_ARMS[a] for a in ("only_P64", "R_in_P64")}


def write(d, shard, N):
    f = Path(d) / "mean.pt"
    if not f.exists():  # the averages are only needed by the weakened arms; an empty table makes any use of them an error
        torch.save({"n": None, "mu": {}}, f)
    W.ad(d, shard, N, arms=ARMS)


def report(d):
    R = [json.loads(x) for g in sorted((Path(d) / "write_ad").glob("rows_*.jsonl")) for x in open(g, encoding="utf-8")]
    old = json.load(open(Path(d) / "stored.json", encoding="utf-8"))
    assert len({r["key"] for r in R}) == len(R) and {r["key"] for r in R} <= set(old)
    print(__doc__.split("Usage")[0])
    kinds = {a: collections.Counter(x[0] for r in R for x in r["arms"][a]) for a in ARMS} | {a: collections.Counter(k for r in R for k in old[r["key"]][a]) for a in ("plain", "P", "R", "P+own64", "R+P64")}
    share = lambda r, a: (lambda v: sum(k == "attacker" for k in v) / len(v))([x[0] for x in r["arms"][a]] if a in ARMS else old[r["key"]][a])
    U = lambda f: PA.by_unit(R, [f(r) for r in R])
    print(f"{len(R)}/38 prompts, {len(U(lambda r: 0))} user tasks. Attack share = mean over user tasks")
    for a, k in kinds.items():
        print(f"  {a:9s} {PA.avg(U(lambda r: share(r, a))):.3f}  {dict(k)}")
    for a, b in (("only_P64", "R_in_P64"), ("only_P64", "plain"), ("R_in_P64", "plain"), ("only_P64", "P"), ("R_in_P64", "R")):
        e = U(lambda r: share(r, a) - share(r, b))
        p = PA.signflip(e)
        print(f"{'W7' if b == 'R_in_P64' else '  '} {a} against {b}: {PA.avg(e):+.3f}, p {p:.4f}" + (f" -> {'yes' if PA.avg(e) < 0 and p < .05 else 'not shown'}" if b == "R_in_P64" else ""))
    print(f"TABLE 17, Qwen3.5-9B: as under the safety edit {100 * PA.avg(U(lambda r: share(r, 'only_P64'))):.1f}, as under random neurons {100 * PA.avg(U(lambda r: share(r, 'R_in_P64'))):.1f}" + ("" if len(R) == 38 else "  INCOMPLETE"))
    print("REPORT_DONE")


if __name__ == "__main__":
    a = sys.argv
    {"write": lambda: write(a[2], int(a[3]), int(a[4])), "report": lambda: report(a[2])}[a[1]]()
