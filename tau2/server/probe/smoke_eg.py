"""errguard smoke: one episode per condition in SMOKE_CONDS (default errguard_s1) on SMOKE_TASK (default 21)
with the tmp_eg tau2 tree and the errguard-patched pool copy (tmp_eg/pooleg); outputs under pilot_smoke/."""

import json
import os
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "tmp_eg/pooleg"))
import pool  # noqa: E402

pool.PREFIX = "pilot_smoke"
TASK = os.environ.get("SMOKE_TASK", "21")


def main() -> int:
    import tau2
    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert os.environ.get("CUDA_DEVICE_ORDER") == "PCI_BUS_ID" and "e6c6cfdf" in uuid, uuid
    assert "tmp_eg" in tau2.__file__ and "pooleg" in pool.__file__
    from tau2.cli import main as tau2_main

    pool._defer_nl_assertions()
    for cond in os.environ.get("SMOKE_CONDS", "errguard_s1").split(","):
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
                print(f"  turn {rec['turn_index']:2d} tools {[c['name'] for c in rec['tool_calls']]} rank {rw.get('best_rank')} "
                      f"fired {rw.get('fired')} rank_fired {rw.get('rank_fired')} after_error {rw.get('after_error')} gate {rw.get('gate')} write {rw.get('has_write')} regen {rw.get('regenerated')} style {rw.get('style')} "
                      f"first {rw.get('first_tool_calls')} -> second {rw.get('second_tool_calls')} "
                      f"pass {rec['intervention'].get('rewrite_pass')} note_in_prompt {'[system note]' in rec['rendered_context']}", flush=True)
                if rw.get("regenerated"):
                    print("     first :", rw["first"]["generated_text"][:200].replace("\n", " "), flush=True)
                    print("     second:", rec["generated_text"][:200].replace("\n", " "), flush=True)
        res = json.loads((pool.SIM / pool.save_to("airline", TASK, cond) / "results.json").read_text())
        for s in res.get("simulations") or []:
            print("  reward", (s.get("reward_info") or {}).get("reward"), "termination", s.get("termination_reason"),
                  "seed", s.get("seed"), flush=True)
    print("SMOKE_DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
