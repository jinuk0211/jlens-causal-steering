import json
from pathlib import Path
SIM = Path("data/simulations/pilot/airline"); TEL = Path("data/jlens-telemetry/pilot/airline")
for k in range(1, 9):
    for t in ("8", "16", "32"):
        c = f"cf_eg_s{k}"
        s = json.loads((SIM / c / f"task_{t}" / "results.json").read_text())["simulations"][0]
        f = TEL / c / f"{t}-{s['id']}.jsonl"
        if not f.is_file():
            continue
        for r in sorted((json.loads(l) for l in f.open()), key=lambda r: r["turn_index"]):
            rw = ((r.get("intervention") or {}).get("rewrite") or {})
            if not rw.get("regenerated"):
                continue
            a = [(x.get("name"), json.dumps(x.get("arguments"), sort_keys=True)) for x in (rw.get("first") or {}).get("tool_calls") or []]
            b = [(x.get("name"), json.dumps(x.get("arguments"), sort_keys=True)) for x in r.get("tool_calls") or []]
            diff = "" if a == b else " | first " + str(a)[:160] + " | second " + str(b)[:160]
            print(f"t{t} s{k} turn {r['turn_index']}: same call+args {a == b}{diff}")
