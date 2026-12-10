"""Zip-fix smoke: one hdetect episode (Claude Haiku user) on TRAIN retail task SMOKE_TASK (default 0, name + zip
authentication) with the patched tree tmp_zip/src (PYTHONPATH) and the live pool.py; outputs under pilot_smoke_zipfix/."""

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

pool.PREFIX = "pilot_smoke_zipfix"
DOMAIN = "retail"
TASK = os.environ.get("SMOKE_TASK", "0")
COND = "hdetect"


def health():
    try:
        with urllib.request.urlopen("http://127.0.0.1:18091/health", timeout=10) as r:
            return json.loads(r.read())
    except Exception as error:  # noqa: BLE001
        return {"error": repr(error)}


def main() -> int:
    import tau2
    import tau2.agent.jlens_backend as backend
    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert pool.gpu_ok(uuid), uuid
    assert "/tmp_zip/src/" in tau2.__file__ and hasattr(backend, "tool_parameter_schemas"), (tau2.__file__, backend.__file__)
    assert str(pool.__file__).endswith("pilot/pool.py"), pool.__file__
    before = health()
    print("GPU", uuid, "tau2", tau2.__file__, "proxy", before, flush=True)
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
            print(f"  turn {rec['turn_index']:2d} ntok {len(rec['generated_ids'])} "
                  f"eos {rec['generated_text'].rstrip().endswith(('<|im_end|>', '<|endoftext|>'))} "
                  f"tools {[(c['name'], c['arguments']) for c in rec['tool_calls']]}", flush=True)
    path = pool.SIM / pool.save_to(DOMAIN, TASK, COND) / "results.json"
    res = json.loads(path.read_text())
    for s in res.get("simulations") or []:
        msgs = s["messages"]
        calls = errors = 0
        name_zip = []
        for i, m in enumerate(msgs):
            role = m.get("role")
            if role == "assistant" and m.get("tool_calls"):
                for c in m["tool_calls"]:
                    calls += 1
                    print(f"   [{i:2d} call] {c['name']} {json.dumps(c['arguments'])}", flush=True)
            elif role == "tool":
                errors += bool(m.get("error"))
                print(f"   [{i:2d} tool] error={m.get('error')} {(m.get('content') or '')[:140]!r}", flush=True)
            elif role == "user":
                print(f"   [{i:2d} user] {(m.get('content') or '')[:200]!r}", flush=True)
        for i, m in enumerate(msgs):
            for c in m.get("tool_calls") or []:
                if c["name"] == "find_user_id_by_name_zip":
                    reply = next((x for x in msgs[i + 1:] if x.get("role") == "tool" and x.get("id") == c.get("id")), None)
                    name_zip.append((c["arguments"], None if reply is None else (reply.get("error"), (reply.get("content") or "")[:60])))
        print("  find_user_id_by_name_zip", name_zip, flush=True)
        print("  reward", (s.get("reward_info") or {}).get("reward"), "termination", s.get("termination_reason"),
              "messages", len(msgs), "tool calls", calls, "tool errors", errors, flush=True)
    after = health()
    print("transcript", (R / "tau2-bench" / path).resolve(), flush=True)
    print("proxy after", after, flush=True)
    try:
        print(f"proxy cost delta {after['cost_usd'] - before['cost_usd']:.4f} USD (Max quota)", flush=True)
    except (KeyError, TypeError):
        pass
    print("SMOKE_ZIP_DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
