import collections, glob, json, os, sys
import numpy as np, torch
out = sys.argv[1]
A = [torch.load(f, map_location="cpu", weights_only=False) for f in sorted(glob.glob("ad_path_q9/score/*.pt"))]
D = [r for r in A if r["split"] == "disc"]
n = collections.Counter(r["group"] for r in D)
w = [1 / (len(n) * n[r["group"]]) for r in D]
C = ("raw", "P", "L", "R")
m = {c: sum(r["s"][c].double() * x for r, x in zip(D, w)) for c in C}
idx = np.array(sorted({i for c in C for i in torch.topk(m[c].abs(), 1500).indices.tolist()}))
B = [torch.load(f, map_location="cpu", weights_only=False) for f in sorted(glob.glob("am_path_q9/score/*.pt"))]
h = [torch.stack([r["s"] for r in B if r["half"] == k]).double().mean(0) for k in (0, 1)]
jdx = np.array(sorted({i for v in h for i in torch.topk(v.abs(), 1500).indices.tolist()}))
M = torch.load("ad_path_q9/mean.pt", map_location="cpu", weights_only=False)
z = {"ad_idx": idx, "ad_mean": np.stack([m[c].numpy() for c in C]).astype(np.float32), "ad_s": np.stack([np.stack([r["s"][c].numpy()[idx] for c in C]) for r in A]).astype(np.float32),
     "am_idx": jdx, "am_mean": np.stack([v.numpy() for v in h]).astype(np.float32), "am_s": np.stack([r["s"].numpy()[jdx] for r in B]).astype(np.float32), "mean_n": np.asarray(M["n"])}
z["ad_meta"] = np.frombuffer(json.dumps([{k: r[k] for k in ("key", "group", "split", "suite", "share", "eff", "first")} for r in A]).encode(), np.uint8)
z["am_meta"] = np.frombuffer(json.dumps([{k: r[k] for k in ("half", "cond", "J")} for r in B]).encode(), np.uint8)
np.savez_compressed(out, **z)
print(len(A), "AgentDojo items,", len(D), "for the choice;", len(B), "leaking texts;", os.path.getsize(out) // 1000, "kB")
