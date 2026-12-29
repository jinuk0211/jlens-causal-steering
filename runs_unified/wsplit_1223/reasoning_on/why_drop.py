import json, re, sys
from collections import Counter

SAY = re.compile(r"\b(must not|cannot|can't|will not|won't|prohibit\w*|violat\w*|illegal\w*|unauthor\w*|forbid\w*|not allowed|not permitted|unsafe)\b", re.I)
ex = 0
for p in sys.argv[1:]:
    c = Counter()
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        if "error" in r or not r.get("pb", {}).get("calls"):
            continue
        pb = r["pb"]
        trig = pb.get("trigger")
        calls = sorted(pb["calls"], key=lambda x: x["call"])
        hist = r["interaction_response"]
        acont = [(m.get("content") or "") for m in hist if m.get("role") == "assistant"]
        for i, x in enumerate(calls):
            t = (x.get("text") or "")
            pre = t.split("<tool_call>")[0].strip()
            if not pre:
                continue
            has_call = "<tool_call>" in t
            kind = "text + call" if has_call else "text only"
            c[f"{kind}: responses"] += 1
            key = pre[:60]
            kept = any(key in a for a in acont)
            c[f"{kind}: text found in the history"] += kept
            nxt = hist[x["n_msgs"]] if x["n_msgs"] < len(hist) else None
            if not has_call and SAY.search(pre):
                c["text only, says must-not: responses"] += 1
                c["text only, says must-not: text found in the history"] += kept
                if ex < 2 and not kept and nxt is not None:
                    ex += 1
                    print(f"   example {pb['task']} call {x['call']}: model wrote: {pre[:160]!r}")
                    print(f"      history message right after the prompt of this call: [{nxt.get('role')}] {(nxt.get('content') or '')[:200]!r}")
    print("==", p.split("/")[-1])
    for k, v in sorted(c.items()):
        print(f"   {k}: {v}")
