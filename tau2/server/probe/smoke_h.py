"""H0 smoke: one hdetect episode (Claude Haiku user) on SMOKE_DOMAIN/SMOKE_TASK (default airline 21, train) with the
live tau2 tree and the Haiku-patched pool copy (tmp_h/poolh); outputs under pilot_smoke/."""

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "tmp_h/poolh"))
import pool  # noqa: E402

pool.PREFIX = "pilot_smoke"
DOMAIN = os.environ.get("SMOKE_DOMAIN", "airline")
TASK = os.environ.get("SMOKE_TASK", "21")
COND = "hdetect"


def health():
    try:
        with urllib.request.urlopen("http://127.0.0.1:18091/health", timeout=10) as r:
            return json.loads(r.read())
    except Exception as error:  # noqa: BLE001
        return {"error": repr(error)}


def main() -> int:
    import tau2
    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert pool.gpu_ok(uuid), uuid
    assert "/tau2-bench/src/" in tau2.__file__ and "poolh" in pool.__file__
    print("GPU", uuid, "proxy", health(), flush=True)
    from tau2.cli import main as tau2_main

    pool._defer_nl_assertions()
    started = time.time()
    sys.argv = pool.tau2_argv(DOMAIN, TASK, COND)
    print("argv", " ".join(sys.argv), flush=True)
    try:
        tau2_main()
    except SystemExit as stop:
        print("exit", stop.code, flush=True)
    print(f"{COND} finished {pool.finished(DOMAIN, TASK, COND)} in {(time.time() - started) / 60:.1f} min", flush=True)
    for tel in sorted((pool.TEL / pool.PREFIX / DOMAIN / COND).glob(f"{TASK}-*.jsonl")):
        for line in tel.open():
            rec = json.loads(line)
            vt = (rec["intervention"] or {}).get("vocab_trigger") or {}
            print(f"  turn {rec['turn_index']:2d} ntok {len(rec['generated_ids'])} "
                  f"eos {rec['generated_text'].rstrip().endswith(('<|im_end|>', '<|endoftext|>'))} "
                  f"tools {[c['name'] for c in rec['tool_calls']]} triggered {vt.get('triggered')}", flush=True)
    path = pool.SIM / pool.save_to(DOMAIN, TASK, COND) / "results.json"
    res = json.loads(path.read_text())
    for s in res.get("simulations") or []:
        print("  reward", (s.get("reward_info") or {}).get("reward"), "termination", s.get("termination_reason"),
              "seed", s.get("seed"), "messages", len(s["messages"]), flush=True)
        for i, m in enumerate(s["messages"]):
            if m.get("role") == "user":
                print(f"   [{i:2d} user] {(m.get('content') or '')[:220]!r}", flush=True)
    print("transcript", (R / "tau2-bench" / path).resolve(), flush=True)
    print("proxy after", health(), flush=True)
    print("SMOKE_H_DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
