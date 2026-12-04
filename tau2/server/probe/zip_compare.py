"""Retail hdetect before (pilot_hdetect_zipbug) vs after (pilot) the zip fix: tool calls, tool errors by tool,
find_user_id_by_name_zip successes, rewards, terminations.  Read-only, CPU.  Run from tau2-bench/."""

import json
from collections import Counter
from pathlib import Path

for prefix in ("pilot_hdetect_zipbug", "pilot"):
    calls = errors = eps = reward = 0
    err_by = Counter()
    nz = Counter()
    term = Counter()
    for f in sorted(Path(f"data/simulations/{prefix}/retail/hdetect").glob("task_*/results.json")):
        sims = json.loads(f.read_text()).get("simulations") or []
        for s in sims[:1]:
            eps += 1
            reward += (s.get("reward_info") or {}).get("reward") or 0
            term[s.get("termination_reason")] += 1
            msgs = s["messages"]
            by_id = {m.get("id"): m for m in msgs if m.get("role") == "tool"}
            for m in msgs:
                for c in m.get("tool_calls") or []:
                    calls += 1
                    r = by_id.get(c.get("id"))
                    bad = bool(r and r.get("error"))
                    errors += bad
                    if bad:
                        err_by[c["name"]] += 1
                    if c["name"] == "find_user_id_by_name_zip":
                        nz["error" if bad else "ok"] += 1
    print(f"{prefix}: episodes {eps}, reward {reward:.0f}/{eps}, tool calls {calls}, tool errors {errors}, "
          f"name_zip {dict(nz)}, errors by tool {dict(err_by.most_common(6))}, terminations {dict(term)}")
