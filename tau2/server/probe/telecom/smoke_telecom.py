import json
import os
import sys

os.chdir("/home/project-b/LJW/tau2-steer/tau2-bench")
sys.path.insert(0, "/home/project-b/LJW/tau2-steer/pilot")
import pool

task = sys.argv[1]
argv = pool.tau2_argv("telecom", task, "f_detect")
i = argv.index("--save-to")
argv[i + 1] = "pilot_smoke_telecom/" + argv[i + 1].split("/", 1)[1]
i = argv.index("--user-llm")
argv[i + 1] = "localhf/server:http://127.0.0.1:18092/claude-haiku"
i = argv.index("--agent-llm-args")
a = json.loads(argv[i + 1])
a["jlens_telemetry_path"] = a["jlens_telemetry_path"].replace("jlens-telemetry/pilot/", "jlens-telemetry/pilot_smoke_telecom/")
argv[i + 1] = json.dumps(a, separators=(",", ":"))
print("ARGV", json.dumps(argv)[:600], flush=True)
from tau2.cli import main

pool._defer_nl_assertions()
sys.argv = argv
main()
print("SMOKE_DONE", flush=True)
