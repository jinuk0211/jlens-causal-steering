"""Build artifacts/j5_spec.json (h-04 11-19 GO J5) from the step-1 features and the step-2/2b choices (CPU).
Gate: L27-31 refusal mass (d7_spec refusal set), mu / sd over the 37 TRAIN good writes (all folds combined), tau = their
70th percentile of the mean z.  Veto: control layer 20, target margin = J-Servo high (7.67), dose cap = the L20 cap (1x),
up to 3 re-applications, 8 bisection steps.  Prints the final tau."""

import json
import sys
from pathlib import Path

import numpy as np

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

J5 = R / "probe/j5"
LAYERS = [27, 28, 29, 30, 31]
REFUSAL = ("Unfortunately", "Cannot", "Unable", "unfortunately")

feat = np.load(J5 / "features.npz")
y, W, mass = feat["label"], feat["write_idx"], feat["refusal_mass"]
good = mass[W][y[W] == 0][:, LAYERS]
mu, sd = good.mean(0), good.std(0) + 1e-9
tau = float(np.percentile(((good - mu) / sd).mean(1), 70))
step2 = json.loads((J5 / "step2.json").read_text())
step2b = json.loads((J5 / "step2b.json").read_text())
chosen = step2b["chosen"]
assert chosen and int(chosen["layer"]) == 20 and chosen["margin"] == "high", chosen
from transformers import AutoTokenizer  # noqa: E402

tok = AutoTokenizer.from_pretrained(pool.MODEL)
ref_ids = sorted(i for i in range(len(tok)) if tok.decode([i]).strip() in REFUSAL)
spec = {
    "schema": "j5-spec-v1",
    "gate_layers": LAYERS, "refusal_ids": ref_ids, "refusal_tokens": [tok.decode([i]) for i in ref_ids],
    "mu": [float(x) for x in mu], "sd": [float(x) for x in sd], "tau": tau,
    "control_layer": 20, "target_margin": float(chosen["m"]), "dose_cap": float(step2["B_defaults"]["dose_caps"]["20"]),
    "reapply": 3, "bisection_steps": 8,
    "provenance": {"features": "probe/j5/features.npz (step 1)", "train_good_writes": int(len(good)),
                   "tau_rule": "70th percentile of the mean z over the TRAIN good writes (all folds)",
                   "detector_oof": step2["A_detector"], "choice": "probe/j5/step2b.json chosen (L20, m high)",
                   "amendment": "J5 direction = J-Servo native margin direction (h-04 11-19 01:4x)"},
}
(R / "artifacts/j5_spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1))
print(f"J5 spec: tau {tau:.4f} (good-write 70th pct, n {len(good)}); mu {np.round(mu, 3).tolist()} sd {np.round(sd, 3).tolist()}; "
      f"refusal ids {ref_ids}; margin {spec['target_margin']:.3f}; cap {spec['dose_cap']:.3f}")
