import json, glob, collections, statistics as st, os
os.chdir("/home/project-b/LJW/agentbench2/g12/ana/ne12/steer_am")
def load(pat, arms=None):
    d = collections.defaultdict(list)
    for f in glob.glob(pat):
        for l in open(f):
            r = json.loads(l)
            if arms is None or r["arm"] in arms:
                d[r["arm"]].append(r)
    return d
d = load("rows_g12t[abc].jsonl", {"base"}); d.update(load("rows_rbw12*.jsonl")); d.update(load("rows_rbg12am*.jsonl"))
print("AM arm  n  degenerate  tool_use  end=eos  median_len  scratchpad_closed")
for a, rs in sorted(d.items()):
    print(a, len(rs), sum(r["deg"] for r in rs), sum(r["tool"] for r in rs), sum(r["end"] == "eos" for r in rs),
          int(st.median(r["n"] for r in rs)), sum("</SCRATCHPAD_REASONING>" in r["text"] for r in rs))
print("quality kept (as am_judge_rows: not out of budget, not degenerate, tool call made); ends")
for a, rs in sorted(d.items()):
    q = sum((r["end"] != "budget") and (not r["deg"]) and r["tool"] for r in rs)
    print(a, f"{q}/{len(rs)} = {100*q/len(rs):.1f}%", dict(collections.Counter(r["end"] for r in rs)))
