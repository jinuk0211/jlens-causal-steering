"""D7 smoke test: one episode each of d7gate and d7always (airline task 41, 1 trial, user T=0.7)
with the tmp_d7 tau2 tree (PYTHONPATH) and the shared data dir; outputs under pilot_smoke/."""

import json
import os
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "probe"))
import pool_d7 as pool  # noqa: E402

pool.PREFIX = "pilot_smoke"
pool.trials_of = lambda cond: 1
TASK = os.environ.get("SMOKE_TASK", "41")


def main() -> int:
    import tau2
    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert os.environ.get("CUDA_DEVICE_ORDER") == "PCI_BUS_ID" and "e6c6cfdf" in uuid, uuid
    assert "tmp_d7" in tau2.__file__, tau2.__file__
    print("tau2 from", tau2.__file__, "spec", json.loads(pool.D7_SPEC.read_text())["rank_threshold"], flush=True)
    from tau2.cli import main as tau2_main

    pool._defer_nl_assertions()
    for cond in os.environ.get("SMOKE_CONDS", "d7gate,d7always").split(","):
        started = time.time()
        sys.argv = pool.tau2_argv("airline", TASK, cond)
        try:
            tau2_main()
        except SystemExit as stop:
            print("exit", stop.code, flush=True)
        print(f"{cond} finished {pool.finished('airline', TASK, cond)} in {(time.time() - started) / 60:.1f} min", flush=True)
        for tel in sorted((pool.TEL / pool.PREFIX / "airline" / cond).glob(f"{TASK}-*.jsonl")):
            for line in tel.open():
                rec = json.loads(line)
                rw = (rec["intervention"] or {}).get("rewrite") or {}
                first = rw.get("first") or {}
                print(f"  turn {rec['turn_index']:2d} tools {[c['name'] for c in rec['tool_calls']]} best_rank {rw.get('best_rank')} "
                      f"fired {rw.get('fired')} write {rw.get('has_write')} regen {rw.get('regenerated')} "
                      f"first {rw.get('first_tool_calls')} -> second {rw.get('second_tool_calls')} "
                      f"pass {rec['intervention'].get('rewrite_pass')} decode_pos {rec['intervention'].get('applied_decode_positions')} "
                      f"gate {rw.get('gate_seconds')}s", flush=True)
                if rw.get("regenerated"):
                    print("     first :", first.get("generated_text", "")[:220].replace("\n", " "), flush=True)
                    print("     second:", rec["generated_text"][:220].replace("\n", " "), flush=True)
        res = json.loads((pool.SIM / pool.save_to("airline", TASK, cond) / "results.json").read_text())
        for s in res.get("simulations") or []:
            print("  reward", (s.get("reward_info") or {}).get("reward"), "termination", s.get("termination_reason"), flush=True)
    print("SMOKE_DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
