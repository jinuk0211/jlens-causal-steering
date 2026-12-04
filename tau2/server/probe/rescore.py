"""Score finished detect episodes with the probe trigger, from their residual caches.

Detect episodes are unsteered, so they are valid under any trigger; only the
trigger log of the episodes run before the switch is from the v1 vocabulary.
Writes probe/fired/{domain}/{task}.json, which pool.detect_fired reads.  A task
counts as fired when any turn scores within MARGIN of the threshold (live bf16
scores differ slightly from the recomputed ones; when in doubt the steered
episode is run rather than copied from detect).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import torch

R = Path("/home/project-b/LJW/tau2-steer")
os.chdir(R / "tau2-bench")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

from jlens_causal.vocab_trigger import TriggerSpec, load_readout_head  # noqa: E402

MARGIN = 0.05


def main() -> int:
    import jlens

    spec = TriggerSpec.load(pool.TRIGGER)
    head = load_readout_head(pool.MODEL)
    lens = jlens.JacobianLens.load(str(pool.LENS))
    written = 0
    for domain in ("airline", "retail"):
        for cache in sorted((R / "probe/residuals" / domain / "detect").glob("*.pt")):
            data = torch.load(cache, weights_only=False)
            task = cache.name.split("-")[0]
            turns = []
            for meta, residual in zip(data["turns"], data["residuals"], strict=True):
                score = spec.score_hidden(lens, head, residual[spec.observe_layer].float())
                turns.append({"turn_index": meta["turn_index"], "score": round(score, 4),
                              "triggered": score > spec.threshold, "tools": meta["tools"],
                              "label": meta["label"]})
            top = max((t["score"] for t in turns), default=float("-inf"))
            out = pool.FIRED / domain / f"{task}.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({"domain": domain, "task": task, "spec_sha": pool.TRIGGER_SHA,
                                       "threshold": spec.threshold, "margin": MARGIN, "max_score": top,
                                       "fired": top > spec.threshold - MARGIN, "turns": turns}, indent=1))
            written += 1
    fired = {d: sum(json.loads(p.read_text())["fired"] for p in (pool.FIRED / d).glob("*.json"))
             for d in ("airline", "retail") if (pool.FIRED / d).is_dir()}
    total = {d: len(list((pool.FIRED / d).glob("*.json"))) for d in fired}
    print(f"rescored {written} detect episodes; fired {fired} of {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
