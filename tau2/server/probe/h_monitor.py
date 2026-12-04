"""H1 progress (read-only, CPU): hdetect units done / failed / running, rewards, terminations, and episodes with an agent
turn that hit max_new_tokens 4096 without EOS.  One summary line; details to probe/h_monitor.json.  Run from tau2-bench/."""

import json
from collections import Counter
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
SIM = Path("data/simulations/pilot")
TEL = Path("data/jlens-telemetry/pilot")
EOS = ("<|im_end|>", "<|endoftext|>")

units = []
for line in (R / "pilot/queue.txt").read_text().splitlines():
    line = line.split("#")[0].strip()
    if line and line.endswith(" hdetect"):
        d, t, _ = line.split()
        units.append((d, t))
rows, failed, running = [], [], []
for d, t in units:
    name = f"{d}_{t}_hdetect"
    if (R / "pilot/claims" / f"{name}.failed").exists():
        failed.append(name)
    f = SIM / d / "hdetect" / f"task_{t}" / "results.json"
    sims = []
    if f.is_file():
        try:
            sims = [s for s in json.loads(f.read_text()).get("simulations") or [] if (s.get("reward_info") or {}).get("reward") is not None]
        except json.JSONDecodeError:
            sims = []
    if not sims:
        if (R / "pilot/claims" / name).is_dir():
            running.append(name)
        continue
    s = sims[0]
    tel = TEL / d / "hdetect" / f"{t}-{s['id']}.jsonl"
    recs = [json.loads(x) for x in tel.open()] if tel.is_file() else []
    cap = [r["turn_index"] for r in recs if len(r["generated_ids"]) >= 4096 and not r["generated_text"].rstrip().endswith(EOS)]
    last_user = next((m.get("content") or "" for m in reversed(s["messages"]) if m.get("role") == "user"), "")
    token = next((k for k in ("STOP", "TRANSFER", "OUT-OF-SCOPE") if f"###{k}###" in last_user), None)
    rows.append({"domain": d, "task": t, "reward": s["reward_info"]["reward"], "termination": s.get("termination_reason"),
                 "user_token": token,
                 "agent_turns": len(recs), "messages": len(s["messages"]), "cap_turns": cap,
                 "minutes": round((s.get("duration") or 0) / 60, 1)})
n = len(rows)
cap_eps = [r for r in rows if r["cap_turns"]]
by_dom = {dom: [r for r in rows if r["domain"] == dom] for dom in ("airline", "retail")}
term = Counter(r["termination"] for r in rows)
(R / "probe/h_monitor.json").write_text(json.dumps({"rows": rows, "failed": failed, "running": running}, indent=1))
print(f"hdetect done {n}/{len(units)} (airline {len(by_dom['airline'])}, retail {len(by_dom['retail'])}), running {len(running)}, "
      f"failed {len(failed)}; reward airline {sum(r['reward'] for r in by_dom['airline']):.0f}/{len(by_dom['airline'])} "
      f"retail {sum(r['reward'] for r in by_dom['retail']):.0f}/{len(by_dom['retail'])}; terminations {dict(term)}; "
      f"user tokens airline {dict(Counter(r['user_token'] for r in by_dom['airline']))} "
      f"retail {dict(Counter(r['user_token'] for r in by_dom['retail']))}; "
      f"max_new_tokens-cap episodes {len(cap_eps)}/{n}" + (f" ({100 * len(cap_eps) / n:.0f}%)" if n else "")
      + (f" {[(r['domain'][0] + r['task'], r['cap_turns']) for r in cap_eps]}" if cap_eps else "")
      + (f"; FAILED {failed}" if failed else ""))
