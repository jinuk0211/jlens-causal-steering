"""where does the time of free writing go? 50 s of the writing trial under the profiler. python prof.py --model=q9"""
import cProfile, os, pstats, signal, sys, torch
import cptn_path as PA, cptn_write as W, hold_common as C
os.makedirs("trial_p", exist_ok=True)
torch.save({"mu": {}}, "trial_p/mean.pt")
v = lambda I: [sorted((i for i in I if i["split"] == "disc"), key=lambda i: len(i["ids"]))[-3]]
P = cProfile.Profile()
def stop(*a): raise KeyboardInterrupt
signal.signal(signal.SIGALRM, stop)
g = W.group
def group(*a, **k):
    signal.alarm(50); P.enable()
    return g(*a, **k)
W.group = group
n = [0, 0]
d = W.decode
def decode(E, AB, cache, cur, units, *a, **k):
    n[0] += 1; print("decode", len(units), "answers", flush=True)
    m = E.model.forward
    def fw(*x, **y):
        n[1] += 1
        return m(*x, **y)
    E.model.forward = fw
    try: return d(E, AB, cache, cur, units, *a, **k)
    finally: E.model.forward = m
W.decode = decode
try: W.ad("trial_p", 0, 1, None, {a: W.ALL_ARMS[a] for a in ("plain", "P", "L", "R")}, 16, "trial_write", v)
except KeyboardInterrupt: pass
P.disable(); print("batches, steps", n)
pstats.Stats(P).sort_stats("cumtime").print_stats(45)
pstats.Stats(P).sort_stats("tottime").print_stats(22)
