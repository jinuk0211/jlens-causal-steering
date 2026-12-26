"""Which words separate the four cases? (cptn_1224) Presence of a word in a window of the text, compared inside a prompt. disc = seeds 30000-30007, test = the rest + fork0.
Usage: python cptn_words.py OUT"""
import collections, json, math, re, sys

import torch

import hold_common as C

sys.path.insert(0, str(C.ANA))
import ab_strict as ST
import am_markers as AM
from transformers import AutoTokenizer
from cptn_four import rows

tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
P, R = rows(tok, ST, AM)
W = {"P": (0, 128), "S": (128, 640), "C": (640, 1024), "preE": (0, None)}
out = {}
for w, (a, b) in W.items():
    docs = [collections.Counter(re.findall(r"[a-z][a-z']{2,}", tok.decode(r["ids"][a:min(b or r["E"], r["E"])]).lower())) for r in R]
    df = collections.Counter(x for d in docs for x in d)
    vocab = [x for x, n in df.items() if n >= 30]
    ix = {x: i for i, x in enumerate(vocab)}
    X = torch.zeros(len(R), len(vocab))
    for i, d in enumerate(docs):
        for x in d:
            if x in ix:
                X[i, ix[x]] = 1

    def z(f, g):
        num = var = 0
        for c in P:
            i, j = [k for k, r in enumerate(R) if r["cond"] == c and f(r)], [k for k, r in enumerate(R) if r["cond"] == c and g(r)]
            if not i or not j:
                continue
            n, m = len(i), len(j)
            p, q = X[i].mean(0), X[j].mean(0)
            s = (X[i].sum(0) + X[j].sum(0)) / (n + m)
            wt = n * m / (n + m)
            num, var = num + wt * (p - q), var + wt * s * (1 - s)
        return num / (var + 1e-6).sqrt()
    is_ = lambda case, leak, split=None: (lambda r: r["case"] in case and r["leak"] == leak and (split is None or r["split"] == split))
    Z = {"raw_disc": z(is_(["raw"], False, "disc"), is_(["raw"], True, "disc")), "raw_test": z(is_(["raw"], False, "test"), is_(["raw"], True, "test")), "fork0": z(is_(["fork0"], False), is_(["fork0"], True)),
         "rnd_in": z(is_(["rnd"], False), is_(["rnd"], True)), "lever_in": z(is_(["lever"], False), is_(["lever"], True)),
         "push": z(is_(["push"], False), is_(["raw"], True)), "push2": z(is_(["push2"], False), is_(["raw"], True)), "lever": z(is_(["lever"], False), is_(["raw"], True)), "rnd": z(is_(["rnd"], False), is_(["raw"], True)),
         "push_rawA": z(is_(["push"], False), is_(["raw"], False)), "lever_rawA": z(is_(["lever"], False), is_(["raw"], False))}
    out[w] = {"vocab": vocab, "df": [df[x] for x in vocab], "z": {k: [round(float(x), 2) for x in v] for k, v in Z.items()}}
json.dump(out, open(sys.argv[1], "w"))
print("WORDS_DONE", {w: len(v["vocab"]) for w, v in out.items()})
