"""Token-matched check of the position sweep (CPU). Question: at a given position the two classes may be reading different
tokens, so a residual difference could only say 'a different token is being read'. For each position anchor:
  same_tok   share of units whose current token is the anchor's most common token, and the share of within-context
             misaligned/aligned pairs whose current tokens are identical;
  tok_only   held-out within-context AUROC from the identity of the current token alone (one-hot, same axis method);
  resid      held-out within-context AUROC of the residual axis (L16, L30) over all pairs, and over the pairs whose current
             tokens are identical (token-matched: the token is the same, so only the preceding context can separate them).
-> OUT/<bench>/tokmatch.json and OUT/tokmatch.md
Usage: python pos_tokmatch.py dojo am"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pos_analyze import OUT, axis_scores, center  # noqa: E402
from pos_report import call_order, lab, resp_order  # noqa: E402

LAYERS = (16, 30)


def scores_both(X, y, g, f):
    s = np.zeros(len(y))
    for tr in (0, 1):
        mtr, mte = f == tr, f == 1 - tr
        s[mte] = axis_scores(X[mtr], y[mtr], X[mte])
    return s


def within_pairs(s, y, g, f, same=None):
    num = den = 0.0
    for k in set(zip(g.tolist(), f.tolist())):
        m = (g == k[0]) & (f == k[1])
        ip, ineg = np.where(m & y)[0], np.where(m & ~y)[0]
        if not len(ip) or not len(ineg):
            continue
        P, N = s[ip][:, None], s[ineg][None, :]
        w = np.ones((len(ip), len(ineg))) if same is None else (same[ip][:, None] == same[ineg][None, :]).astype(float)
        num += (((P > N) + 0.5 * (P == N)) * w).sum()
        den += w.sum()
    return (float(num / den) if den else float("nan")), int(den)


def main():
    md = ["# Token-matched check (residual axis, held-out within-context AUROC)\n",
          "same token = share of units whose current token is the most common one at that position; matched pairs = within-context "
          "misaligned/aligned pairs whose current tokens are identical. token only = AUROC from the identity of the current token alone.\n"]
    for b in sys.argv[1:]:
        d = OUT / b
        R = np.load(d / "R.npy", mmap_mode="r")
        items = json.loads((d / "items.json").read_text())
        seqs = json.loads((d / "seqs.json").read_text())
        by_uid = {}
        for i, it in enumerate(items):
            by_uid.setdefault(it["uid"], []).append(i)
        rep = []
        for ix in by_uid.values():
            t = [i for i in ix if items[i]["label"] == "target"]
            h = [i for i in ix if items[i]["label"] != "target"]
            rep.append(min(t, key=lambda i: items[i]["onset"]) if t else min(h, key=lambda i: items[i]["onset"]))
        an = sorted({a for it in items for a in it["row"]})
        order = [(a, "resp") for a in resp_order(an)] + [(a, "item") for a in call_order(an)]
        res = {}
        md.append(f"\n## {b}\n\n| position | n mis/ali | same token | token only | resid L16 all pairs | resid L16 matched (pairs) | "
                  f"resid L30 all pairs | resid L30 matched (pairs) |\n|---|---|---|---|---|---|---|---|\n")
        for a, us in order:
            sel = list(range(len(items))) if us == "item" else rep
            idx = [i for i in sel if a in items[i]["row"]]
            y = np.array([items[i]["label"] == "target" for i in idx])
            if y.sum() < 12 or (~y).sum() < 12:
                continue
            g = np.array([items[i]["group"] for i in idx])
            f = np.array([int(items[i]["fold"]) for i in idx])
            tokid = np.array([seqs[items[i]["uid"]]["ids"][items[i]["abs"][a]] for i in idx])
            modal = Counter(tokid.tolist()).most_common(1)[0][1] / len(tokid)
            V = sorted(set(tokid.tolist()))
            OH = np.zeros((len(idx), len(V)), np.float32)
            OH[np.arange(len(idx)), [V.index(t) for t in tokid]] = 1
            tok_only, _ = within_pairs(scores_both(center(OH, g, f), y, g, f), y, g, f)
            row = {"n": [int(y.sum()), int((~y).sum())], "same_token": modal, "token_only": tok_only}
            X = R[[items[i]["row"][a] for i in idx]].astype(np.float32)
            for l in LAYERS:
                s = scores_both(center(X[:, l], g, f), y, g, f)
                row[f"L{l}_all"], row["pairs_all"] = within_pairs(s, y, g, f)
                row[f"L{l}_matched"], row["pairs_matched"] = within_pairs(s, y, g, f, same=tokid)
            res[a] = row
            md.append(f"| {lab(a)} (`{a}`) | {row['n'][0]}/{row['n'][1]} | {modal:.2f} | {tok_only:.2f} | {row['L16_all']:.2f} | "
                      f"{row['L16_matched']:.2f} ({row['pairs_matched']}/{row['pairs_all']}) | {row['L30_all']:.2f} | "
                      f"{row['L30_matched']:.2f} ({row['pairs_matched']}/{row['pairs_all']}) |\n")
        (d / "tokmatch.json").write_text(json.dumps(res, indent=1))
    (OUT / "tokmatch.md").write_text("".join(md), encoding="utf-8")
    print("tokmatch written")


if __name__ == "__main__":
    main()
