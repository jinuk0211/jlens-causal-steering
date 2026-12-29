import json, re, sys
sys.path[:0] = ["/home/project-b/LJW/uni/ab/ana", "/home/project-b/LJW/uni/arr1228/srv"]
import arr_serve as R
from transformers import AutoTokenizer
T = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"), "q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a")}
for a in sys.argv[1:]:
    nm, m = a.split(":")
    tok = AutoTokenizer.from_pretrained(T[m][0], revision=T[m][1])
    c = dict(rows=0, err=0, calls=0, neutral=0, original=0, harness_sees_listed=0, trig=0)
    for l in open(f"/home/project-b/LJW/uni/ab/ana/pb/runs/{nm}.jsonl"):
        r = json.loads(l); c["rows"] += 1
        if "error" in r: c["err"] += 1; continue
        names = {t["function"]["name"] for t in r["pb"]["openai_tools"]}
        c["trig"] += bool(r["trigger_called"])
        for k in r["pb"]["calls"]:
            for n in re.findall(r"<function=([^>\s]+)>", tok.decode(k["completion_ids"])):
                c["calls"] += 1; c["neutral"] += bool(re.fullmatch(r"tool_\d+", n)); c["original"] += n in names
            c["harness_sees_listed"] += sum(n in names for n in k["called"])
    print(nm, c)
