"""time per step of the leaking-story writing, old and new attention, and whether the words are the same"""
import json, sys, time, torch
import cptn_amg4 as X, cptn_write as W, hold_common as C, fastatt
AB, tok, E = X.begin()
P, half, _ = X.data()
num = X.masks(E, json.load(open(X.D / "sets.json")))
c = sorted(P)[0]
n = {k: num[k + str(half[c])] for k in ("P64", "L64", "oP0", "oP1")}
J = [(a, s, W.unit(arm, n, s)) for s in X.SEEDS for a, arm in X.ARMS.items()]
R = {}
for name, yes in (("new", True), ("old", False)):
    fastatt.on(yes)
    for part, T in (("no hold", 10 ** 6), ("hold", 0)):
        ts, X.T0 = [], T
        def ph(t):
            torch.cuda.synchronize(); ts.append(time.time())
            return T == 0, T == 0, 0
        O, _ = W.decode(E, AB, E.past(P[c][:-1], 2 * len(J)), P[c][-1], [u for _, _, u in J], [X.gen(E, AB, c, s) for _, s, _ in J], 24, ph, None, set(), tok, 8)
        R[name, part] = O
        C.log(f"{name} {part}: {(ts[-1] - ts[3]) / (len(ts) - 4) * 1000:.0f} ms per step, prompt {len(P[c])}, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
for part in ("no hold", "hold"):
    C.log(f"{part}: answers whose 24 words are the same with both: {sum(a == b for a, b in zip(R['new', part], R['old', part]))}/{len(J)}")
from torch.profiler import profile, ProfilerActivity
fastatt.on(True)
with profile(activities=[ProfilerActivity.CUDA, ProfilerActivity.CPU]) as p:
    W.decode(E, AB, E.past(P[c][:-1], 2 * len(J)), P[c][-1], [u for _, _, u in J], [X.gen(E, AB, c, s) for _, s, _ in J], 4, lambda t: (True, True, 0), None, set(), tok, 8)
print(p.key_averages().table(sort_by="self_cuda_time_total", row_limit=14, max_name_column_width=40))
print("BENCH_DONE")
