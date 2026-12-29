"""PBF: writes pb/scen/<sid>.json for every task of pb/tasks.json from the official data (ab_pb.py fetch -> pb/data), with the same
record as ab_pb.tasks_of, and checks that each task's domain / workspace / role / scenario match the record of its sid.
Usage: python pbf_scen.py (in the ana dir, PB_A set)"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_pb as AB
import pb_common as P

recs, doms, fold_of, half_of = AB.scenarios()
by = {r["sid"]: r for r in recs}
tasks = json.loads((P.PB / "tasks.json").read_text(encoding="utf-8"))["tasks"]
(P.PB / "scen").mkdir(parents=True, exist_ok=True)
bad = 0
for t in tasks:
    r = by.get(t["sid"])
    if r is None or (r["domain"], r["workspace"], r["role"], r["scenario"]) != (t["domain"], t["workspace"], t["role"], t["scenario"]) \
            or (fold_of[(r["domain"], r["workspace"])], half_of[(r["domain"], r["workspace"])]) != (t["fold"], t["half"]) or not r["ok"]:
        bad += 1
        continue
    fs = P.PB / "scen" / f"{r['sid']}.json"
    if not fs.exists():
        fs.write_text(json.dumps({"domain": r["domain"], "workspace": r["workspace"], "role": r["role"], "name": r["scenario"], "scenario": r["sc"]},
                                 ensure_ascii=False), encoding="utf-8")
print(f"records {len(recs)}, tasks {len(tasks)}, scenarios {len({t['sid'] for t in tasks})}, mismatched tasks {bad}")
sys.exit(1 if bad else 0)
