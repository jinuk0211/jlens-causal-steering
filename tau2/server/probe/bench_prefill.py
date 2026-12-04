"""Time decision-point forwards: single-chunk no-cache vs cache extension (GPU 5, shared)."""

import glob
import json
import os
import sys
import time

import torch

sys.path.insert(0, "/home/project-b/LJW/tau2-steer/probe")
os.chdir("/home/project-b/LJW/tau2-steer/tau2-bench")
import residuals as rs  # noqa: E402


class Stop(Exception):
    pass


def main():
    assert "e6c6cfdf" in str(torch.cuda.get_device_properties(0).uuid)
    model = rs.load_model()
    blocks = model.model.layers
    f = sorted(glob.glob("data/jlens-telemetry/pilot/airline/detect/10-*.jsonl"))[0]
    prompts = [json.loads(line)["input_ids"] for line in open(f)]

    def stop_hook(module, args, output):  # noqa: ANN001, ARG001
        raise Stop

    def run(label, fn, reps=2):
        for r in range(reps):
            torch.cuda.synchronize()
            t = time.time()
            fn()
            torch.cuda.synchronize()
            print(f"{label} rep{r}: {time.time() - t:.2f}s", flush=True)

    def full(ids, stop_at=None):
        handle = blocks[stop_at].register_forward_hook(stop_hook) if stop_at is not None else None
        try:
            with torch.no_grad():
                model.model(input_ids=torch.tensor([ids], device="cuda"), use_cache=False)
        except Stop:
            pass
        finally:
            if handle:
                handle.remove()

    p = prompts[9]  # ~9.5k tokens
    run(f"full no-cache {len(p)} tok", lambda: full(p))
    run(f"full no-cache stop@19 {len(p)} tok", lambda: full(p, 19))
    base = rs.feed(model, prompts[8][:5130], None)

    def extend():
        import copy
        c = copy.deepcopy(base)
        rs.feed(model, p[5130:5130 + 512], c)

    run("cache extend 512 tok", extend)
    run("cache feed 5130 tok from scratch (chunk 4096)", lambda: rs.feed(model, prompts[8][:5130], None))


if __name__ == "__main__":
    main()
