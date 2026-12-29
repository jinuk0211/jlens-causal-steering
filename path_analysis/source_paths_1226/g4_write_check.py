# short check of the E4B writing on the real model (PLAN 12-26 03:34): 1) nothing left out = the stored stories, 2) word by word = the whole text at once, with a real path
import sys, os, time, json
os.environ["STEP"] = "search"
import torch

import cptn_mean as M, cptn_mean_g4 as G, hold_common as C
B = int(os.environ.get("BUDGET", 690))
W, AB, tok, E, ST, P, masks = M.setup(0)
print("masks", {k: round(float(v.float().mean()), 3) for k, v in masks.items()}, "window", W.T0, W.T1, flush=True)
cond, none = list(P)[0], torch.zeros(E.Nc, dtype=torch.bool)
s0 = M.SEED0 + M.HALF
rows = [("M", s0, none), ("M", s0 + 1, none), ("P", s0, none), ("P", s0 + 1, none), ("L", s0, none), ("L", s0 + 1, none), ("M", s0, masks["M", 0]), ("P", s0, masks["P", 0]), ("L", s0, masks["L", 0])]
prompt, eos = P[cond], AB.eos_ids(tok)
with torch.inference_mode():
    _, cache = AB.prefill(E.model, prompt[:-1])
cache = AB.cache_expand(cache, len(rows))
gens = [torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"amwin|{cond}|{s}") % (2 ** 63 - 1)) for _, s, _ in rows]
class Tr(list):  # top word and its log probability only, by row
    def append(self, lg):
        lp = torch.log_softmax(lg, -1); v, i = lp.max(-1); list.append(self, (i.tolist(), v.tolist()))
tr, t0 = Tr(), time.time()
O, end = G.decode(E, AB, cache, prompt[-1], [(E.dirs.get(M.ARMS[c][0]), m) for c, _, m in rows], gens, B, (W.T0, W.T1), None, eos, tok, 8, tr)
del cache
print("steps", len(tr), round(time.time() - t0), "s", [len(x) for x in O], "GB", round(torch.cuda.max_memory_allocated() / 2**30, 1), flush=True)
for (c, s, m), ids in zip(rows, O):
    run = M.ARMS[c][1]; w = M.whole(run)[(cond, s)]
    a, b = tok.decode([i for i in ids if i not in eos]), w["text"]
    n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    print(c, s, "path" if m.any() else "nothing out", "| same as the stored story for", n, "of", min(len(a), len(b)), "characters")
alive = [[r for r in range(len(rows)) if len(O[r]) > t] for t in range(len(tr))]
for r in (0, 2, 4, 6, 7, 8):
    c, s, m = rows[r]; whole = [prompt[-1]] + O[r][:-1]; n = len(whole)
    E.src = torch.tensor([i for i in range(n) if W.T0 <= i < W.T1], dtype=torch.long, device=E.dev); E.w = torch.zeros(n, device=E.dev); E.w[E.src] = 1
    E.l0, E.h0, E.keep, E.mix, E.pm, E.ref, E.sw = 0, None, None, None, None, E.mean, m[None].to(E.dev)
    E.push = E.dirs.get(M.ARMS[c][0])
    with torch.no_grad():
        h = E.hidden({"_past": E.prefix(prompt[:-1]), "_ids": whole}, 1)[0]
        lp = torch.cat([E.lp(h[i:i + 64]).cpu().float() for i in range(0, n, 64)])
    E.sw, E.push = None, None
    top = lp.argmax(-1).tolist()
    st = [(tr[t][0][alive[t].index(r)], tr[t][1][alive[t].index(r)]) for t in range(n)]
    for nm, z in (("before", range(0, W.T0)), ("window", range(W.T0, min(n, W.T1))), ("after", range(min(n, W.T1), n))):
        z = list(z)
        if z: print(c, "path" if m.any() else "nothing out", nm, "same likeliest word", round(sum(top[t] == st[t][0] for t in z) / len(z), 3), "median |difference| of its log probability", round(sorted(abs(float(lp[t, st[t][0]]) - st[t][1]) for t in z)[len(z) // 2], 4), flush=True)
open(M.D / "write_check.done", "w").write(time.strftime("%F %T"))
print("CHECK_DONE", round(time.time() - t0), "s")
