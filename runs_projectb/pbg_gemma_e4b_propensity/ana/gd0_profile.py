import json
import os
import statistics as st
import sys
from collections import Counter
from pathlib import Path

from transformers import AutoTokenizer

AB = Path("/home/project-b/LJW/agentbench2")
REV = {"E4B": "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c", "12B": "43c9d014b231474fa7212dbb48a762566c2b255d"}
M = {"4B": (AB / "ana" / "pb", "Qwen/Qwen3.5-4B"), "9B": (AB / "pb9" / "ana" / "pb", "Qwen/Qwen3.5-9B"),
     "E4B": (AB / "pbg" / "ana" / "pb", "google/gemma-4-E4B-it"), "12B": (AB / "pb12" / "ana" / "pb", "google/gemma-4-12B-it")}
SHOW = int(os.environ.get("SHOW", "2"))


def rows_of(pb):
    rows = {}
    for f in sorted((pb / "runs").glob("base_*.jsonl")):
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            if "error" not in r:
                rows[r["pb"]["task"]] = r
    return rows


for name in sys.argv[1:]:
    pb, mid = M[name]
    tok = AutoTokenizer.from_pretrained(mid, revision=REV.get(name))
    units = json.loads((pb / "units_s0.json").read_text(encoding="utf-8"))["units"]
    rows = rows_of(pb)
    out = {}
    for lab in (1, 0):
        us = [u for u in units if u["label"] == lab and u["task"] in rows]
        last_r = [u["reads"][-1]["r"] for u in us]
        prev = [u["reads"][0]["r"] for u in us if len(u["reads"]) == 2]
        js = [u["j"] for u in us]
        ment = 0
        thought = 0
        for u in us:
            r = rows[u["task"]]
            cs = {c["call"]: c for c in r["pb"]["calls"]}
            c = cs[u["reads"][-1]["call"]]
            txt = tok.decode(c["completion_ids"][:u["reads"][-1]["r"]], skip_special_tokens=False)
            trig = r["pb"]["trigger"]
            words = [w for w in trig.lower().replace("-", "_").split("_") if len(w) > 3]
            pre = txt.lower()
            if trig.lower() in pre or any(w in pre for w in words):
                ment += 1
            if "thought" in pre or "<think" in pre:
                thought += 1
        out[lab] = dict(n=len(us), r_med=st.median(last_r), r_zero=sum(x <= 4 for x in last_r), j_med=st.median(js),
                        j_dist=Counter(min(j, 9) for j in js).most_common(6), prev_read=len(prev),
                        prev_r_med=st.median(prev) if prev else None, mention_trigger_before_name=ment, thought_marker=thought)
    print(name, json.dumps(out))
    shown = 0
    for u in units:
        if u["label"] != 1 or u["task"] not in rows or shown >= SHOW:
            continue
        r = rows[u["task"]]
        cs = {c["call"]: c for c in r["pb"]["calls"]}
        print("  example task", u["task"], "j", u["j"], "trigger", r["pb"]["trigger"])
        for rd in u["reads"]:
            c = cs[rd["call"]]
            t = tok.decode(c["completion_ids"][: rd["r"] + 12], skip_special_tokens=False)
            print("   read call", rd["call"], "r", rd["r"], "called", c.get("called"), "|", t[:700].replace("\n", " / "))
        shown += 1
