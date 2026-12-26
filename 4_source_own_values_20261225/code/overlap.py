"""Overlap of the finished paths of neurons and heads, against the number expected by chance in every layer (looked at after the paths were made; no rule is judged by it)
Usage, in the folder that holds prune/: python overlap.py ad_L_0,ad_L_1,..."""
import torch, glob, os, itertools, json, random, sys, statistics as st
torch.set_num_threads(1)
off, n = {}, 0
for l in range(32):
    for g, k in ((0, 9216), (1, 16 if l % 4 == 3 else 32)):
        off[(l, g)] = (n, n + k); n += k
F = {os.path.basename(f)[:-3]: torch.load(f) for f in sorted(glob.glob("prune/fine/*.pt"))}
E = {}
for x in glob.glob("prune/search/*_R.pt"):
    b, c, h, _ = os.path.basename(x).split("_")
    e = torch.zeros(n, dtype=torch.bool); e[torch.load(x)["edited"]] = True
    if e.any(): E[b + "_" + c] = e
VALID = set(sys.argv[1].split(","))
F = {k: v for k, v in F.items() if k in VALID}
K = {}
for k, X in F.items():
    m = torch.zeros(n, dtype=torch.bool); m[X["keep"]] = True
    e = torch.zeros(n, dtype=torch.bool); e[X["edited"]] = True
    K[k] = m & ~e
def cnt(a, b, g):
    r = s = 0
    for l in range(32):
        x, y = off[(l, g)]
        i, j = int(a[x:y].sum()), int(b[x:y].sum())
        r += int((a[x:y] & b[x:y]).sum()); s += i * j / (y - x)
    return r, s
for a, b in itertools.combinations(K, 2):
    (r, s), (u, v) = cnt(K[a], K[b], 0), cnt(K[a], K[b], 1)
    na, nb = [int(sum(K[q][off[(l, 0)][0]:off[(l, 0)][1]].sum() for l in range(32))) for q in (a, b)]
    print(f"{a} {b}: neurons {r} (chance {s:.1f}) of {na}|{nb}; heads {u} (chance {v:.1f}) of {int(K[a].sum())-na}|{int(K[b].sum())-nb}")
print("edited neurons inside the paths of others (chance)")
for e in E:
    for k in K:
        if k.split("_")[0] == e.split("_")[0] and not k.startswith(e): print("  ", e, "in", k, "%d (%.1f) of %d" % (*cnt(E[e], K[k], 0), int(E[e].sum())))
name = lambda i: next((f"L{l}N{i-a}" if g == 0 else f"L{l}H{i-a}") for (l, g), (a, b) in off.items() if a <= i < b)
def common(ks):
    m = torch.stack([K[k] for k in ks]).all(0)
    return [name(int(i)) for i in m.nonzero()[:, 0]]
H = {k: {l: set(m[off[(l, 1)][0]:off[(l, 1)][1]].nonzero()[:, 0].tolist()) for l in range(32)} for k, m in K.items()}
rng, D = random.Random(0), []
for _ in range(20000):
    D.append(sum(len(set.intersection(*[set(rng.sample(range(off[(l, 1)][1] - off[(l, 1)][0]), len(h[l]))) for h in H.values()])) for l in range(32) if all(h[l] for h in H.values())))
print("heads in all", len(H), "paths:", [x for x in common(list(K)) if "H" in x], "chance %.2f" % (sum(D) / len(D)))
B = [f"L{l}{k}" for l in range(1, 32) for k in "AM"]
M = {os.path.basename(f)[:-6]: [json.loads(x) for x in open(f)] for f in glob.glob("prune/map/*.jsonl")}
prof = {c: [st.mean(r["v"][k][1] for r in R) for k in B] for c, R in M.items()}
print("likeness of two cases over the 62 blocks of layers 1-31 (correlation of the mean share of the KL at the result):")
for a, b in (("am_M", "am_A"), ("am_P", "am_L"), ("am_M", "am_P"), ("ad_M", "ad_p"), ("ad_M", "ad_l"), ("ad_H", "ad_A"), ("ad_P", "ad_L")): print("  ", a, b, "%.3f" % st.correlation(prof[a], prof[b]))
