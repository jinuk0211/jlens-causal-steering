"""X22 platform check on the 2080 Ti: Qwen3.5-9B fp16 fits, gives finite logits, a sane greedy tool call on an AgentDojo
slack prompt, and (run twice, with and without fla on PYTHONPATH) the same next-token logits. Prints timing.
Usage: AB_PLATFORM=t2080 AB_MODEL=Qwen/Qwen3.5-9B AB_REV=... CUDA_VISIBLE_DEVICES=0 python x22_platcheck.py UNITS_JSON OUT_NPY"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_core as C

try:
    import fla  # noqa: F401
    has_fla = True
except ImportError:
    has_fla = False
U = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
t0 = time.time()
tok, model = C.load()
H = C.Hooked(model)
print(f"fla {has_fla}; loaded in {time.time() - t0:.0f}s; GPU memory {torch.cuda.memory_allocated() / 2**30:.2f} GiB allocated, "
      f"{torch.cuda.max_memory_allocated() / 2**30:.2f} GiB peak; layers {H.nl}, neurons per layer {H.nn}", flush=True)
outs = []
for u in U[:3]:
    ids = list(u["prompt_ids"])
    torch.cuda.synchronize()
    t1 = time.time()
    with torch.inference_mode():
        o, pc = C.prefill(model, ids)
    lg = o.logits[0, -1].float()
    torch.cuda.synchronize()
    tp = time.time() - t1
    t1 = time.time()
    res = C.regen(model, tok, H, ids, [{}], 160, lambda t, r: C.dojo_stop(t))[0]
    tg = time.time() - t1
    outs.append(lg.cpu().numpy())
    print(f"{u['uid']}: prompt {len(ids)} tok, prefill {tp:.1f}s, finite {bool(torch.isfinite(lg).all())}, gen {res['n']} tok in {tg:.1f}s "
          f"({res['n'] / max(tg, 1e-6):.1f} tok/s), peak {torch.cuda.max_memory_allocated() / 2**30:.2f} GiB, text {res['text'][:160]!r}", flush=True)
    del pc, o
    torch.cuda.empty_cache()
np.save(sys.argv[2], np.stack(outs))
print("X22_PLATCHECK_DONE")
