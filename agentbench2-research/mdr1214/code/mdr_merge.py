"""mdr1214: join mdr_tc.py captures of consecutive parts of one list into one capture (bins, meta rows, tok rows renumbered; c from part 1).
usage: python mdr_merge.py <out prefix> <part prefix> [<part prefix> ...]"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np

outp, parts = sys.argv[1], sys.argv[2:]
if Path(outp + "_meta.json").exists():
    raise SystemExit(f"{outp}_meta.json exists")
metas = [json.loads(Path(p + "_meta.json").read_text(encoding="utf-8")) for p in parts]
B = [np.load(p + "_bins.npy", mmap_mode="r") for p in parts]
for p, m, b in zip(parts, metas, B):
    if m["lex"] != metas[0]["lex"] or b.shape[1:] != B[0].shape[1:] or len(m["rows"]) != b.shape[0]:
        raise SystemExit(f"part {p} does not match")
for p in parts[1:]:
    if not np.array_equal(np.load(p + "_c.npy"), np.load(parts[0] + "_c.npy")):
        raise SystemExit(f"lens weights of {p} differ")
n = sum(b.shape[0] for b in B)
arr = np.lib.format.open_memmap(outp + "_bins.npy", mode="w+", dtype=B[0].dtype, shape=(n,) + B[0].shape[1:])
k = 0
for b in B:
    arr[k:k + b.shape[0]] = b
    k += b.shape[0]
arr.flush()
shutil.copyfile(parts[0] + "_c.npy", outp + "_c.npy")
toks, k = {}, 0
if all(Path(p + "_tok.npz").exists() for p in parts):
    for p, b in zip(parts, B):
        z = np.load(p + "_tok.npz")
        for i in range(b.shape[0]):
            toks[f"r{k + i}"] = z[f"r{i}"]
        k += b.shape[0]
    np.savez(outp + "_tok.npz", **toks)
M = dict(metas[0], rows=[r for m in metas for r in m["rows"]])
Path(outp + "_meta.json").write_text(json.dumps(M), encoding="utf-8")
print(f"MERGE_DONE {n} rows from {len(parts)} parts, tok {len(toks)}")
