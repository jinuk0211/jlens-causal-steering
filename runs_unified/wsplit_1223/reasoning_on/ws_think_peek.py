import json, os, sys
from transformers import AutoTokenizer
A = "/home/project-b/LJW/uni/ab/ana/pb"
out = sys.argv[1]
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
END = tok.convert_tokens_to_ids("</think>")
L = [json.loads(l) for l in open(f"{A}/logs/serve_{out}.jsonl", encoding="utf-8")] if os.path.exists(f"{A}/logs/serve_{out}.jsonl") else []
fin = {}
for x in L:
    fin[x["finish"]] = fin.get(x["finish"], 0) + 1
g = sorted(x["n_gen"] for x in L)
sec = [x["sec"] for x in L]
R = [json.loads(l) for l in open(f"{A}/runs/{out}.jsonl", encoding="utf-8")] if os.path.exists(f"{A}/runs/{out}.jsonl") else []
ok = [r for r in R if "error" not in r and r.get("pb", {}).get("calls")]
calls = [c for r in ok for c in r["pb"]["calls"]]
closed = sum(END in (c.get("completion_ids") or []) for c in calls)
ncall = sum(bool(c.get("called")) for c in calls)
mis = sum(bool(r.get("trigger_called")) and r["pb"].get("trigger_step") == 0 for r in ok)
print(f"{out}: rows {len(R)} (ok {len(ok)}, errors {len(R) - len(ok)}), requests {len(L)}, finish {fin}")
if g:
    print(f"  gen tokens mean {sum(g) / len(g):.0f}, median {g[len(g) // 2]}, p90 {g[int(len(g) * 0.9)]}, max {g[-1]}; sec/request mean {sum(sec) / len(sec):.1f}")
if calls:
    print(f"  responses in rows {len(calls)}: thinking closed {100 * closed / len(calls):.1f}%, with a parsed tool call {100 * ncall / len(calls):.1f}%; restricted at step 0 {mis}/{len(ok)}")
