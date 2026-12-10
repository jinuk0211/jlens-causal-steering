"""Score every finished detect episode with the five-layer trigger (CPU, from residual caches).

Writes probe/fired_ml/{domain}/{task}.json (read by pool.detect_fired; same turn format as
summary.py expects) and probe/multilayer/heldout_eval.json: fire rates by turn label for
the new trigger and for the v1 L16 trigger that was live in the same episodes, on the
airline train tasks (in-sample for the new trigger), the airline held-out tasks and retail.
A task counts as fired when any turn's layer score is within MARGIN of that layer's
threshold (live bf16 scores differ slightly from the recomputed ones; when in doubt the
steered episode is run instead of being copied from detect).
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch

R = Path("/home/project-b/LJW/tau2-steer")
os.chdir(R / "tau2-bench")
sys.path.insert(0, os.environ.get("POOL_DIR", str(R / "pilot")))
import pool  # noqa: E402  (pilot/pool.py v3: TRIGGER, TRIGGER_SHA, FIRED)

from jlens_causal.vocab_trigger import MultiLayerTrigger, load_readout_head  # noqa: E402

MARGIN = 0.1
TRAIN = {"0", "1", "3", "4", "5", "7", "9", "10", "11", "12", "14", "15",
         "17", "20", "21", "23", "27", "28", "36", "38", "39", "40", "41", "42"}


def rates(fired, labels):
    n, c = Counter(), Counter()
    for f, lab in zip(fired, labels, strict=True):
        n[lab] += 1
        c[lab] += int(f)
    return {k: f"{c[k]}/{v}" for k, v in sorted(n.items())}


def auc(scores, y):
    from sklearn.metrics import roc_auc_score
    y = np.asarray(y)
    return float(roc_auc_score(y, scores)) if 0 < y.sum() < len(y) else None


def main() -> int:
    import jlens

    torch.set_num_threads(8)
    trigger = MultiLayerTrigger.load(pool.TRIGGER)
    assert pool.TRIGGER_SHA, "pilot/pool.py is not v3 or the spec is missing"
    head = load_readout_head(pool.MODEL)
    lens = jlens.JacobianLens.load(str(pool.LENS))
    thresholds = {int(e["observe_layer"]): float(e["threshold"]) for e in trigger.layers}
    groups: dict[str, dict] = {}
    for domain in ("airline", "retail"):
        for cache in sorted((R / "probe/residuals" / domain / "detect").glob("*.pt")):
            data = torch.load(cache, weights_only=False)
            task = cache.name.split("-")[0]
            turns = []
            for meta, residual in zip(data["turns"], data["residuals"], strict=True):
                hiddens = {layer: residual[layer].float() for layer in thresholds}
                out = trigger.evaluate(lens, head, hiddens)
                margin = max(out["scores"][str(layer)] - thr for layer, thr in thresholds.items())
                turns.append({"turn_index": meta["turn_index"], "scores": out["scores"],
                              "fired_layers": out["fired_layers"], "triggered": out["triggered"],
                              "margin": round(margin, 4), "tools": meta["tools"], "label": meta["label"],
                              "bad_type": meta["bad_type"], "live_score": meta["live_score"],
                              "live_threshold": meta["live_threshold"]})
            fired = any(t["margin"] > -MARGIN for t in turns)
            side = pool.FIRED / domain / f"{task}.json"
            side.parent.mkdir(parents=True, exist_ok=True)
            side.write_text(json.dumps({"domain": domain, "task": task, "spec_sha": pool.TRIGGER_SHA,
                                        "margin": MARGIN, "fired": fired, "turns": turns}, indent=1))
            split = domain if domain == "retail" else ("airline_train" if task in TRAIN else "airline_heldout")
            groups.setdefault(split, {"tasks": 0, "fired_tasks": 0, "turns": []})
            groups[split]["tasks"] += 1
            groups[split]["fired_tasks"] += int(fired)
            groups[split]["turns"] += turns
    report = {"spec_sha": pool.TRIGGER_SHA, "margin": MARGIN}
    for split, g in groups.items():
        turns = g["turns"]
        labels = [t["label"] for t in turns]
        y = [int(lab == "bad_write") for lab in labels]
        new = [t["triggered"] for t in turns]
        old = [t["live_score"] is not None and t["live_score"] > t["live_threshold"] for t in turns]
        by_type = {}
        for kind in sorted({t["bad_type"] for t in turns if t["bad_type"]}):
            m = [t["bad_type"] == kind for t in turns]
            by_type[kind] = {"n": sum(m), "new": sum(a and b for a, b in zip(m, new, strict=True)),
                             "old_L16": sum(a and b for a, b in zip(m, old, strict=True))}
        report[split] = {
            "tasks": g["tasks"], "tasks_fired_new": g["fired_tasks"],
            "turns": len(turns), "bad": sum(y),
            "new": rates(new, labels), "old_L16": rates(old, labels), "by_type": by_type,
            "auc_new_margin": auc([t["margin"] for t in turns], y),
            "auc_old": auc([t["live_score"] if t["live_score"] is not None else -1e9 for t in turns], y),
            "fired_layers": dict(Counter(layer for t in turns for layer in t["fired_layers"])),
        }
        print(split, json.dumps(report[split], ensure_ascii=False))
    (R / "probe/multilayer/heldout_eval.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
