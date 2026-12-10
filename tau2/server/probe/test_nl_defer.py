"""Check the patched pool's NL deferral on a saved retail simulation (CPU, no API)."""
import json, sys, importlib.util, os
from pathlib import Path
os.chdir("/home/project-b/LJW/tau2-steer/tau2-bench")
spec = importlib.util.spec_from_file_location("pool_test", sys.argv[1]); pool = importlib.util.module_from_spec(spec); spec.loader.exec_module(pool)
from tau2.data_model.simulation import SimulationRun, TerminationReason
from tau2.evaluator.evaluator import evaluate_simulation, EvaluationType
from tau2.registry import registry
tasks = {str(t.id): t for t in registry.get_tasks_loader("retail")()}
for patched in (False, True):
    if patched:
        pool._defer_nl_assertions()
    for t in ["40", "33"]:
        sims = json.loads(Path(f"data/simulations/pilot/retail/detect/task_{t}/results.json").read_text())["simulations"]
        sim = SimulationRun.model_validate(sims[0])
        print("logged termination", t, sim.termination_reason)
        sim.termination_reason = TerminationReason.USER_STOP
        try:
            info = evaluate_simulation(sim, tasks[t], EvaluationType.ALL, solo_mode=False, domain="retail")
            print("patched" if patched else "original", t, "reward", info.reward, "breakdown", info.reward_breakdown,
                  "nl", (info.info or {}).get("nl"), "db", info.db_check.db_match if info.db_check else None)
        except Exception as e:
            print("patched" if patched else "original", t, "ERROR", type(e).__name__, str(e)[:120])
