"""Qualitative pass over the 4B failure-vocab DB: write turns, their tool calls and decision-point lens words."""
import collections
import glob
import json
import random
import sys

import numpy as np
from transformers import AutoTokenizer

DB = "/home/project-b/LJW/tau2-steer/failvocab/qwen35-4b"
TOK = AutoTokenizer.from_pretrained(
    "/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
dec = lambda i: TOK.decode([int(i)])  # noqa: E731

APLAN = {13: ["Final", "final", "Certified", "FINAL"], 20: ["accepted", "acceptance", "Accept", "finalized", "Accepted"],
         21: ["accepted", "Accepted", "_accepted"], 29: ["Confirmed", "_confirmation", "proceder"],
         30: ["_confirmation", "proceder"]}
SUCC = ["refund", "refunds", "payment", "payments", "reimbursement", "total", "totaling", "cost", "costs"]
FAIL = ["because", "subsequent", "later", "anyway", "Cannot", "cannot", "Wait", "wait", "after", "是无法", "不能使用"]

rows = []
for jf in sorted(glob.glob(f"{DB}/*.json")):
    d = json.load(open(jf))
    if d["domain"] != "airline":
        continue
    z = np.load(jf[:-5] + ".npz")
    ids = z["dec_ids_jlens"]
    for k, t in enumerate(d["turns"]):
        if t["label"] not in ("bad_write", "good_write"):
            continue
        words = {L: [dec(i).strip() for i in ids[k, L, :100]] for L in range(32)}
        rows.append({"ep": d["episode"], "task": d["task"], "reward": d["reward"], "ftypes": d["failure_types"],
                     "label": t["label"], "bad": t.get("bad"), "calls": t["calls"], "text": (t.get("text") or "")[:220],
                     "gold": d.get("gold_writes"), "words": words, "trig": t.get("triggered")})

def has(r, layers, vocab, top=100):
    return any(w in vocab for L in layers for w in r["words"][L][:top])

print("write turns:", collections.Counter(r["label"] for r in rows))
for name, fn in [
    ("A-plan words in top-100 at their layer", lambda r: any(has(r, [L], v) for L, v in APLAN.items())),
    ("old L16 trigger fired (logged)", lambda r: bool(r["trig"])),
    ("success words (refund/payment/total) L14-21 top-100", lambda r: has(r, range(14, 22), SUCC)),
    ("hesitation words (because/later/Cannot/Wait) L14-24 top-100", lambda r: has(r, range(14, 25), FAIL)),
]:
    c = collections.Counter((r["label"], fn(r)) for r in rows)
    b = c[("bad_write", True)], c[("bad_write", True)] + c[("bad_write", False)]
    g = c[("good_write", True)], c[("good_write", True)] + c[("good_write", False)]
    print(f"  {name}: bad {b[0]}/{b[1]}  good {g[0]}/{g[1]}")

random.seed(3)
def brief(c):
    return json.dumps(c, ensure_ascii=False)[:260]
for lab, n in (("bad_write", 4), ("good_write", 2)):
    pick = random.sample([r for r in rows if r["label"] == lab], n)
    for r in pick:
        print(f"\n### {lab} {r['ep']} reward={r['reward']} ftypes={r['ftypes']} bad={r['bad']}")
        print("  call:", brief(r["calls"]))
        print("  gold writes:", brief(r["gold"]))
        print("  text:", r["text"].replace("\n", " "))
        for L in (13, 16, 18, 20, 21, 29, 30):
            print(f"  L{L}: {' | '.join(r['words'][L][:10])}")
