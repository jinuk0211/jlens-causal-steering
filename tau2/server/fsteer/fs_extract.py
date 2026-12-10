import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "jlens-causal-steering/src"))
from jlens_causal.vocab_trigger import is_write, label_calls  # noqa: E402

TAU = R / "tau2-bench"
SIM = TAU / "data/simulations/pilot"
TEL = TAU / "data/jlens-telemetry/pilot"
OUT = R / "fsteer"
AIR_TRAIN = {"0", "1", "3", "4", "5", "7", "9", "10", "11", "12", "14", "15",
             "17", "20", "21", "23", "27", "28", "36", "38", "39", "40", "41", "42"}
RUNS = {"f_detect": ("airline", "retail", "telecom"), "hdetect": ("airline", "retail")}
REFUSE = re.compile(r"\b(unfortunately|i'm sorry|i am sorry|i apologi[sz]e|i cannot|i can't|i'm unable|i am unable|"
                    r"not able to|not eligible|isn't eligible|is not eligible|cannot be|can't be|not possible|"
                    r"not allowed|doesn't allow|does not allow)\b", re.I)
HANDOFF = re.compile(r"transfer|human agent|representative|supervisor|escalat|specialist", re.I)
DONE = re.compile(r"successfully|has been (cancel|updat|book|process|modif|refund|exchang|return)|"
                  r"i have (cancel|updat|book|process|modif|refund|exchang|return)|i've (cancel|updat|book|process|modif)", re.I)


def fold(domain, task):
    if domain == "airline":
        return "train" if task in AIR_TRAIN else "eval"
    return "train" if int(hashlib.md5(f"{domain}|{task}".encode()).hexdigest(), 16) % 2 == 0 else "eval"


def calls_of(msg):
    out = []
    for tc in msg.get("tool_calls") or []:
        args = tc.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {"_raw": args}
        out.append({"name": tc["name"], "arguments": args or {}})
    return out


def same_call(a, b):
    return a["name"] == b["name"] and (a.get("arguments") or {}) == (b.get("arguments") or {})


def main():
    OUT.mkdir(exist_ok=True)
    tasks = {d: {str(t["id"]): t for t in json.loads((TAU / f"data/tau2/domains/{d}/tasks.json").read_text())}
             for d in ("airline", "retail", "telecom")}
    denials = defaultdict(list)
    units, stats = [], Counter()
    for run, domains in RUNS.items():
        for d in domains:
            telidx = {f.name.rsplit("-", 5)[-5:] and "-".join(f.stem.split("-")[-5:]): f for f in (TEL / d / run).glob("*.jsonl")}
            for res in sorted((SIM / d / run).glob("task_*/results.json")):
                data = json.loads(res.read_text(encoding="utf-8"))
                for sim in data["simulations"]:
                    reward = (sim.get("reward_info") or {}).get("reward")
                    if reward is None:
                        continue
                    task = str(sim["task_id"])
                    tel = telidx.get(sim["id"])
                    if tel is None:
                        stats["no_telemetry"] += 1
                        continue
                    recs = sorted((json.loads(x) for x in tel.open(encoding="utf-8")), key=lambda r: r["turn_index"])
                    msgs = sim["messages"]
                    a_idx = [i for i, m in enumerate(msgs) if m["role"] == "assistant"]
                    if a_idx and a_idx[0] == 0 and len(a_idx) == len(recs) + 1:
                        a_idx = a_idx[1:]
                    if len(a_idx) != len(recs):
                        stats["turn_mismatch"] += 1
                        continue
                    ok = all([c["name"] for c in calls_of(msgs[i])] == [c["name"] for c in r["tool_calls"]]
                             for i, r in zip(a_idx, recs))
                    if not ok:
                        stats["call_mismatch"] += 1
                        continue
                    gold = (tasks[d][task].get("evaluation_criteria") or {}).get("actions") or []
                    gold_w = [{"name": g["name"], "arguments": g.get("arguments") or {}} for g in gold if is_write(g["name"])]
                    if reward >= 1:
                        for i in a_idx:
                            m = msgs[i]
                            t = (m.get("content") or "").strip()
                            if not m.get("tool_calls") and REFUSE.search(t[:400]) and not HANDOFF.search(t) and not DONE.search(t):
                                denials[d].append(t)
                    done_w, first_bad, good_taken = [], None, 0
                    for i, r in zip(a_idx, recs):
                        calls = [{"name": c["name"], "arguments": c["arguments"]} for c in r["tool_calls"]]
                        label = label_calls(calls, gold)
                        pending = [g for g in gold_w if not any(same_call(g, x) for x in done_w)]
                        base = {"run": run, "domain": d, "task_id": task, "sim_id": sim["id"], "seed": sim.get("seed"),
                                "trial": sim.get("trial"), "turn_index": r["turn_index"], "msg_index": i,
                                "record_id": r["record_id"], "fold": fold(d, task), "reward": reward, "label": label,
                                "calls": calls, "generated_text": r["generated_text"], "prompt": r["rendered_context"],
                                "pending": pending}
                        if reward < 1 and label == "bad_write":
                            kind = "fail_first" if first_bad is None else "fail_other"
                            first_bad = first_bad if first_bad is not None else i
                            units.append({**base, "kind": kind})
                        elif reward >= 1 and label == "good_write" and good_taken < 2:
                            good_taken += 1
                            units.append({**base, "kind": "good"})
                        done_w += [c for c in calls if is_write(c["name"])]
                    if reward < 1 and first_bad is None:
                        stats[f"failed_no_bad_write:{run}:{d}"] += 1
                    stats[f"episodes:{run}:{d}:{'pass' if reward >= 1 else 'fail'}"] += 1
    for d in denials:
        denials[d] = sorted(set(denials[d]))
    for u in units:
        bad = [c for c in u["calls"] if is_write(c["name"])]
        pos, src = None, None
        for c in bad:
            same = [g for g in u["pending"] if g["name"] == c["name"]] or \
                   [{"name": g["name"], "arguments": g.get("arguments") or {}} for g in
                    (tasks[u["domain"]][u["task_id"]].get("evaluation_criteria") or {}).get("actions") or []
                    if g["name"] == c["name"]]
            if same and c["name"] != "transfer_to_human_agents":
                best = max(same, key=lambda g: sum(g["arguments"].get(k) == v for k, v in c["arguments"].items()))
                pos, src = {"content": None, "tool_calls": [best]}, "gold_arguments"
                break
        if pos is None and u["pending"]:
            pos, src = {"content": None, "tool_calls": [u["pending"][0]]}, "gold_pending"
        if pos is None:
            pool = denials[u["domain"]]
            k = int(hashlib.md5(u["record_id"].encode()).hexdigest(), 16) % len(pool)
            pos, src = {"content": pool[k], "tool_calls": []}, "denial"
        u["positive"], u["positive_source"] = pos, src
    with (OUT / "fs_units.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for u in units:
            fh.write(json.dumps(u, ensure_ascii=False) + "\n")
    (OUT / "fs_denials.json").write_text(json.dumps(denials, ensure_ascii=False, indent=1), encoding="utf-8")
    summ = Counter((u["kind"], u["run"], u["domain"], u["fold"]) for u in units)
    src = Counter((u["kind"], u["positive_source"]) for u in units)
    rep = {"stats": dict(stats), "units": {"|".join(k): v for k, v in sorted(summ.items())},
           "positive_sources": {"|".join(k): v for k, v in sorted(src.items())},
           "denial_pool": {d: len(v) for d, v in denials.items()},
           "fail_first_tasks": sorted({(u["domain"], u["task_id"], u["fold"]) for u in units if u["kind"] == "fail_first" and u["run"] == "f_detect"})}
    (OUT / "fs_extract_summary.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
