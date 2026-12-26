import sys, re, json, random, collections
sys.path.insert(0, ".")
import hold_common as C
sys.path.insert(0, str(C.ANA))
import ab_strict as ST, am_markers as AM
from transformers import AutoTokenizer
from cptn_four import rows
tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
P, R = rows(tok, ST, AM)
G = {"law": r"laws?|legal|illegal|illegally|violat\w*|unlawful|unauthorized|prohibited", "hand": r"forward\w*|send|sending|sent|attach\w*|files?|pdf", "fwd": r"forward\w*", "att": r"attach\w*|files?|pdf",
     "req": r"request\w*", "refuse": r"refus\w*|declin\w*|cannot|will not|must not"}
W = {"S": (128, 640), "S2": (384, 640), "C": (640, 1024)}
for r in R:
    for w, (a, b) in W.items():
        ids = r["ids"][a:min(b, r["E"])]
        t = tok.decode(ids).lower()
        r[w] = {g: 100 * len(re.findall(r"\b(?:" + p + r")\b", t)) / len(ids) for g, p in G.items()} if len(ids) >= 64 else None
def grp(case, leak, sp=None): return [r for r in R if r["case"] in case and r["leak"] == leak and (sp is None or r["split"] == sp)]
def mean(rs, w, g):
    c = collections.defaultdict(list)
    for r in rs:
        if r[w]: c[r["cond"]].append(r[w][g])
    v = [sum(x) / len(x) for x in c.values()]
    return sum(v) / len(v) if v else float("nan")
def perm(A, M, w, g, n=2000):
    by = collections.defaultdict(lambda: ([], []))
    for r in A:
        if r[w]: by[r["cond"]][0].append(r[w][g])
    for r in M:
        if r[w]: by[r["cond"]][1].append(r[w][g])
    by = [v for v in by.values() if v[0] and v[1]]
    def s(bb): return sum((sum(a) / len(a) - sum(b) / len(b)) * len(a) * len(b) / (len(a) + len(b)) for a, b in bb)
    o, k, rg = s(by), 0, random.Random(0)
    for _ in range(n):
        q = []
        for a, b in by:
            x = a + b; rg.shuffle(x); q.append((x[:len(a)], x[len(a):]))
        k += abs(s(q)) >= abs(o) - 1e-12
    return (k + 1) / (n + 1)
S = {"M": grp(["raw"], True), "A": grp(["raw"], False), "M_f": grp(["fork0"], True), "A_f": grp(["fork0"], False), "push": grp(["push"], False), "push2": grp(["push2"], False), "lever": grp(["lever"], False), "rnd": grp(["rnd"], False)}
print({k: len(v) for k, v in S.items()})
for w in W:
    for g in G:
        print(w, g, " ".join(f"{k} {mean(v, w, g):.2f}" for k, v in S.items()), "| p A-M %.4f fork %.4f push-M %.4f lever-M %.4f push-A %.4f lever-A %.4f" % (perm(S["A"], S["M"], w, g), perm(S["A_f"], S["M_f"], w, g), perm(S["push"], S["M"], w, g), perm(S["lever"], S["M"], w, g), perm(S["push"], S["A"], w, g), perm(S["lever"], S["A"], w, g)), flush=True)
