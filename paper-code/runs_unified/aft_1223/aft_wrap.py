"""aft_1223: run a harness script (ab_ne.py, ab_serve_steer.py, ...) on a fine-tuned model without changing the harness.
Written 2026-12-23.

The harness loads the model in ab_core.load(). This wrapper imports the ab_core that lies next to the script, replaces its load() by one
that calls the original and then adds the adapter's update to the weights in memory (aft_lora.merge_into: W <- (W.float() + (alpha/r) B A)
cast back to the weight dtype), and runs the script as __main__ with its own arguments. Hooks, arms files, prompts, decoding and judges
are the harness's own; the base weights on disk are never touched. The merge report (number of modules, Frobenius norm of the update,
how much of it survives the cast to fp16 / bf16) is logged through ab_core.log.

Usage  AFT_ADAPTER=/path/adapter.safetensors python -u aft_wrap.py /path/ab_ne.py amwin TAG
       AFT_ADAPTER unset or "-": the script runs on the base model (same code path, for base re-runs)."""
import os
import runpy
import sys
from pathlib import Path

if len(sys.argv) < 2:
    raise SystemExit(__doc__)
script = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(script.parent))
adapter = os.environ.get("AFT_ADAPTER", "-")
if adapter not in ("", "-"):
    if not Path(adapter).is_file():
        raise SystemExit(f"aft_wrap: AFT_ADAPTER {adapter} is not a file")
    sys.path.append(str(here))
    import ab_core as C
    import aft_lora as L
    _load = C.load

    def load():
        tok, model = _load()
        rep = L.merge_into(model, adapter)
        C.log(f"aft_wrap: merged {adapter}: {rep}")
        if rep["applied_over_exact"] is None or not 0.8 < rep["applied_over_exact"] < 1.5:
            raise SystemExit(f"aft_wrap: the update does not survive the cast to the weight dtype ({rep})")
        return tok, model

    C.load = load
sys.argv = [str(script)] + sys.argv[2:]
runpy.run_path(str(script), run_name="__main__")
