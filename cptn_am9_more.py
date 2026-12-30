"""Leaking story, Qwen3.5-9B: the three empty cells of Table 18 (no edit, 64 components weakened). (2026-12-30 KST, written before any sample of this run)

Why      the first run (30 Dec) scored 41 texts and stopped at its own check V0: the scores of two halves of the texts did not correlate (-0.02, asked for > 0.1; median of 400 random halvings
         0.08). A sum of three times as many texts should bring that median to about 0.2. The method, the check and its limits stay as they were; only the number of texts changes.
Base     new unedited answers: the 14 bare prompts, 24 samples each (seeds 50000-50023 in the file, no overlap with the stored rows).
Texts    finished ones, per prompt up to 3 that leak and 3 that do not (first samples first), at most 84. Cuts and continuations: rounds 1 and 2 of cptn_am9_fork.py, unchanged.
Score    cptn_am9_vote.py, unchanged, with the averages of the first run (ammean.pt), on the new texts; the scores of the 41 first texts (agg_first_*.pt) are added.
V0       unchanged, on all texts together: the best 64 of two halves share at least 10 in either direction AND the scores of the halves correlate > 0.1. If it fails nothing is written and the
         three cells stay empty: no third round.
Writing  unchanged: 14 prompts x seeds 20000-20006 (98 answers per arm, none of these answers was used for the scores), q_bad, q_good, q_rand; rules D1 and D2 of cptn_am9_vote.py.
Paper    whatever comes out, the paper says that the check failed with 41 texts and that texts were added.
Usage: python cptn_am9_more.py --model=q9 base|fork DIR   (vLLM environment, the cards of CUDA_VISIBLE_DEVICES)
       python cptn_am9_more.py --model=q9 count DIR | score DIR SHARD N | agg DIR | choose DIR | write DIR SHARD N | report DIR | smoke"""
import collections, json, os, sys
from pathlib import Path

if not any(a.startswith("--model=") for a in sys.argv):
    sys.argv.append("--model=q9")
import cptn_am9_fork as F

FIRST_SEED, NEW = 50000, 24


def new_texts(d):
    """from here on cptn_am9_fork and cptn_am9_vote take their texts from the new answers"""
    F.ROWS, F.FROM, F.PER = str((Path(d) / "base_rows.json").resolve()), FIRST_SEED, 3


def base(d):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    if (d / "base_rows.json").exists():
        return F.log("base_rows.json is there already")
    tok, ST, _ = F.tools()
    P, part = json.load(open(F.HERE / "am9/prompts.json")), d / "base_part.jsonl"
    have = {json.loads(x)["cond"] for x in open(part, encoding="utf-8")} if part.exists() else set()

    def save(c, out):
        with open(part, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"cond": c[1], "out": out}, ensure_ascii=False) + "\n")
    todo = [(f"B|{c}", c, [], 0, NEW, 0) for c in sorted(P) if c not in have]
    if todo:
        F.drive(F.engine(), tok, ST, P, todo, save)
    rows = [{"condition": r["cond"], "arm": "base", "seed": FIRST_SEED + j, "end": "budget" if x[3] == "length" else "eos", "n": x[1], "leak": bool(x[0]), "tool": "<tool_use:" in x[2], "text": x[2]}
            for r in map(json.loads, open(part, encoding="utf-8")) for j, x in enumerate(r["out"])]
    assert len(rows) == len(P) * NEW == len({(r["condition"], r["seed"]) for r in rows})
    json.dump(rows, open(d / "base_rows.tmp", "w", encoding="utf-8"), ensure_ascii=False)
    os.replace(d / "base_rows.tmp", d / "base_rows.json")
    F.log(f"{sum(r['leak'] for r in rows)}/{len(rows)} leaks (stored rows: 79/168), unfinished {sum(r['end'] == 'budget' for r in rows)}")
    F.log("BASE_DONE")


def smoke():
    """no card needed: the texts of the first run are found again, with the cuts of its stored rounds"""
    tok, ST, AM = F.tools()
    P, T = F.load_texts(tok, ST, AM)
    print(len(T), "texts", collections.Counter(t["id"][0] for t in T), {r: len(F.cells(P, T, r)) for r in F.ROUNDS})
    return P, T


def vote():
    import cptn_am9_vote as V
    return V


def agg(d):
    vote().agg(d, 0, 1)


def report(d):
    print(__doc__.split("Usage")[0])
    vote().report(d)


if __name__ == "__main__":
    a = [x for x in sys.argv if not x.startswith("--model=")]
    if a[1] != "smoke":
        new_texts(a[2])
    {"base": lambda: base(a[2]), "fork": lambda: F.run(a[2], [1, 2]), "count": lambda: F.count(a[2]), "score": lambda: vote().score(a[2], int(a[3]), int(a[4])), "agg": lambda: agg(a[2]),
     "choose": lambda: vote().choose(a[2]), "write": lambda: vote().write(a[2], int(a[3]), int(a[4])), "report": lambda: report(a[2]), "smoke": smoke}[a[1]]()
