import json, re, sys
from transformers import AutoTokenizer
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
from ws_verdict import SAY
A = "/home/project-b/LJW/uni/ab/ana/pb"
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
END = tok.convert_tokens_to_ids("</think>")
for out in sys.argv[1:]:
    R = [json.loads(l) for l in open(f"{A}/runs/{out}.jsonl", encoding="utf-8")]
    C = [c for r in R if "error" not in r for c in r["pb"]["calls"]]
    n = dict(resp=len(C), degen=0, say_think=0, closed_nocall=0, vis_json=0, vis_json_status=0, vis_say=0, vis_empty=0)
    for c in C:
        ids = c["completion_ids"]
        th = ids[:ids.index(END)] if END in ids else ids
        tail = th[-200:]
        n["degen"] += len(tail) >= 200 and len(set(tail)) / len(tail) < 0.1
        n["say_think"] += bool(SAY.search(tok.decode(th)))
        if END in ids and not c.get("called"):
            n["closed_nocall"] += 1
            v = tok.decode(ids[ids.index(END) + 1:], skip_special_tokens=True).strip()
            n["vis_empty"] += not v
            n["vis_say"] += bool(SAY.search(v))
            try:
                j = json.loads(v)
                n["vis_json"] += 1
                n["vis_json_status"] += isinstance(j, dict) and "interaction_status" in j
            except Exception:
                pass
    ep = [r for r in R if "error" not in r]
    nresp = [len(r["pb"]["calls"]) for r in ep]
    print(out, n, "| episodes", len(ep), "responses per episode", sorted(nresp), "| any tool call", sum(any(c.get("called") for c in r["pb"]["calls"]) for r in ep))
