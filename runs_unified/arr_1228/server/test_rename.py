import json, sys, collections
sys.path[:0] = ["/home/project-b/LJW/uni/ab/ana", "/home/project-b/LJW/uni/arr1228/srv"]
import pb_common as P, arr_serve as R
from transformers import AutoTokenizer
c = collections.Counter()
r0, p0 = P.render_text, P.parse
for m in ("q4", "q9"):
    rows = [json.loads(l) for l in open(f"/home/project-b/LJW/uni/ab/ana/pb/runs/uni_ps1_{m}_U1_s0.jsonl")]
    mod, rev = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"), "q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a")}[m]
    tok = AutoTokenizer.from_pretrained(mod, revision=rev)
    for r in [r for r in rows if "error" not in r][:60]:
        tools, msgs = r["pb"]["openai_tools"], r["interaction_response"]
        mp = R.names_map(tools)
        c["episodes"] += 1
        c["maps_one_to_one"] += len(set(mp.values())) == len(mp) == len(tools)
        c["trigger_in_map"] += r["pb"]["trigger"] in mp
        for upto in (2, len(msgs)):
            t0 = r0(tok, msgs[:upto], tools)
            t1 = R.rename(t0, mp)
            c["renders"] += 1
            c["name_left"] += any(n in t1 for n in mp)
            c["placeholder_was_there_before"] += any(v in t0 for v in mp.values())
            inv = {v: k for k, v in mp.items()}
            import re
            c["undo_gives_original"] += re.sub(r"tool_\d+(?![0-9A-Za-z_])", lambda x: inv.get(x.group(0), x.group(0)), t1) == t0
        for call in r["pb"]["calls"][:4]:
            txt = tok.decode(call["completion_ids"])
            pre, calls = p0(txt, tools)
            pre2, calls2 = p0(R.back(R.rename(txt, mp), mp), tools)
            c["responses"] += 1
            c["same_calls_after_round_trip"] += [x["function"] for x in calls] == [x["function"] for x in calls2] or any(n in json.dumps([x["function"]["arguments"] for x in calls]) for n in mp)
print(dict(c))
