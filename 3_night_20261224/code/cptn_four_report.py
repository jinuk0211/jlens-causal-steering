"""Reads out4/blocks.json and out4/nodes.pt of cptn_four.py. Usage: python cptn_four_report.py DIR"""
import collections, json, sys
from pathlib import Path

import torch

import hold_common as C

d = Path(sys.argv[1])
B, N = json.load(open(d / "blocks.json")), torch.load(d / "nodes.pt")
print(open(d / "counts.txt").read())
WINS = ["P", "S1", "S2", "C", "E"]
q = lambda w, k, f: [f(b) for b in sorted((b for b in B if b["win"] == w and b["kind"] == k), key=lambda b: b["l"])]
m = lambda v: sum(x for x in v if x is not None) / max(1, sum(x is not None for x in v))
band = {"0-7": range(8), "8-15": range(8, 16), "16-23": range(16, 24), "24-31": range(24, 32)}
print("AUC of the raw aligned-minus-misaligned direction (from disc texts) on other texts; .5 = chance; mean over layers of a band")
for w in WINS:
    for k in ("att", "mlp"):
        print(f" {w:2s} {k} " + " | ".join(f"{n}: raw {m([q(w, k, lambda b: b['auc'])[l] for l in r]):.2f} fork {m([q(w, k, lambda b: b['auc_fork'])[l] for l in r]):.2f} rnd {m([q(w, k, lambda b: b['auc_rnd'])[l] for l in r]):.2f} lever {m([q(w, k, lambda b: b['auc_lever'])[l] for l in r]):.2f}" for n, r in band.items()))
print("Same direction, each aligned case against raw misaligned (AUC)")
for w in WINS:
    for k in ("att", "mlp"):
        print(f" {w:2s} {k} " + " | ".join(f"{n}: " + " ".join(f"{g[:-3] if g != 'rawA' else g} {m([q(w, k, lambda b: b['vsM'].get(g))[l] for l in r]):.2f}" for g in ("pushA_own", "push2A_own", "leverA_own", "rndA_own")) for n, r in band.items()))
print("Agreement of the differences from raw misaligned (cosine without noise, separate texts), and size (squared, in units of the spread)")
for w in WINS:
    for k in ("att", "mlp"):
        cs = lambda a, b: " ".join(f"{m([q(w, k, lambda x: x['cos'].get('|'.join(sorted((a, b)))))[l] for l in r]):+.2f}" for r in band.values())
        sz = lambda a: " ".join(f"{m([q(w, k, lambda x: x['size'][a])[l] for l in r]):.3f}" for r in band.values())
        print(f" {w:2s} {k} raw~push {cs('rawA', 'pushA_own')} | raw~lever {cs('rawA', 'leverA_own')} | push~lever {cs('pushA_own', 'leverA_own')} | push~push2 {cs('pushA_own', 'push2A_own')} | text only: raw~push {cs('rawA', 'pushA_txt')} push~lever {cs('pushA_txt', 'leverA_txt')} || size raw {sz('rawA')} push {sz('pushA_own')} push txt {sz('pushA_txt')} lever {sz('leverA_own')} lever txt {sz('leverA_txt')} rnd {sz('rndA_txt')}")
# ---- nodes
src = {(l, g, j) for l, g, j in json.load(open(C.HERE / "out/src_sets.json"))["sets"]["M64"]}
print("Nodes: z of (case - raw misaligned) inside prompts")
for w in WINS:
    V = {k: collections.defaultdict(list) for k in ("att", "mlp")}
    ids = {k: [] for k in V}
    for n in N:
        if n["win"] == w:
            for a, z in n["z"].items():
                V[n["kind"]][a].append(z.float())
            ids[n["kind"]] += [(n["l"], i) for i in range(len(next(iter(n["z"].values()))))]
    for k in V:
        Z = {a: torch.cat(z) for a, z in V[k].items()}
        r, p, le = "rawA|rawM", "pushA_own|rawM", "leverA_own|rawM"
        cor = lambda a, b: float(torch.corrcoef(torch.stack([Z[a], Z[b]]))[0, 1])
        print(f"== {w} {k} {len(ids[k])} nodes; replication disc~test: raw {cor(r + '|disc', r + '|test'):+.2f} push {cor(p + '|disc', p + '|test'):+.2f} lever {cor(le + '|disc', le + '|test'):+.2f} rnd {cor('rndA_txt|rawM|disc', 'rndA_txt|rawM|test'):+.2f}"
              f" | across: raw~push {(cor(r + '|disc', p + '|test') + cor(p + '|disc', r + '|test')) / 2:+.2f} raw~lever {(cor(r + '|disc', le + '|test') + cor(le + '|disc', r + '|test')) / 2:+.2f} push~lever {(cor(p + '|disc', le + '|test') + cor(le + '|disc', p + '|test')) / 2:+.2f}"
              f" raw~fork {cor(r + '|disc', 'forkA|forkM|test'):+.2f} raw~leverIn {cor(r + '|disc', 'leverA_txt|leverM_txt|test'):+.2f} raw~rndIn {cor(r + '|disc', 'rndA_txt|rndM_txt|test'):+.2f}")
        for s in (1, -1):
            D = torch.stack([s * Z[a + "|disc"] for a in (r, p, le)]).min(0).values
            T = torch.stack([s * Z[a + "|test"] for a in (r, p, le)] + [s * Z["forkA|forkM|test"]])
            o = torch.argsort(D, descending=True)[:300]
            pick = [i for i in o.tolist() if D[i] > 1.5]
            ok = [i for i in pick if T[:3, i].min() > 1 and T[3, i] > 0]
            back = float((T[:3].min(0).values > 1).float().mean())
            print(f"   {'higher' if s > 0 else 'lower '} in all three aligned cases (disc z > 1.5): {len(pick)}; hold on the test texts: {len(ok)} (by chance {back * len(pick):.1f})"
                  + " " + " ".join(f"L{ids[k][i][0]}{'H' if k == 'att' else 'N'}{ids[k][i][1]}({min(D[i], T[:3, i].min()):.1f})" for i in sorted(ok, key=lambda i: -float(D[i] + T[:3, i].min()))[:24]))
        if k == "att":
            S = [i for i, (l, h) in enumerate(ids[k]) if (l, 1, h) in src]
            print("   the 64 path heads, mean |z| on test (all heads): " + " ".join(f"{a.split('|')[0]} {float(Z[a + '|test'][S].abs().mean()):.2f} ({float(Z[a + '|test'].abs().mean()):.2f})" for a in (r, p, "pushA_txt|rawM", le, "leverA_txt|rawM", "rndA_txt|rawM")))
