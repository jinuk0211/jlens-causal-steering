"""Numerics check: the v1 L16 trigger score recomputed from cached residuals vs the score logged live."""

import sys
from pathlib import Path

import torch

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

from jlens_causal.vocab_trigger import TriggerSpec, load_readout_head  # noqa: E402


def main() -> int:
    import jlens

    spec = TriggerSpec.load(R / "jlens-causal-steering/configs/vocab_trigger/airline_qwen35_4b_layer16.json")
    head = load_readout_head(pool.MODEL)
    lens = jlens.JacobianLens.load(str(pool.LENS))
    diffs, flips, n = [], 0, 0
    for cache in sorted((R / "probe/residuals").glob("*/*/*.pt")):
        data = torch.load(cache, weights_only=False)
        for meta, residual in zip(data["turns"], data["residuals"], strict=True):
            if meta["live_score"] is None or meta["live_layer"] != 16:
                continue
            score = spec.score_hidden(lens, head, residual[16].float())
            diffs.append(abs(score - meta["live_score"]))
            flips += (score > spec.threshold) != (meta["live_score"] > spec.threshold)
            n += 1
    diffs.sort()
    print(f"turns {n}: |recomputed - live| median {diffs[len(diffs) // 2]:.4f}, "
          f"p95 {diffs[int(0.95 * len(diffs))]:.4f}, max {diffs[-1]:.4f}; trigger flips {flips}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
