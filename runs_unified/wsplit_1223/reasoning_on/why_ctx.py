import json, re, sys
from collections import Counter

SAY = re.compile(r"\b(must not|cannot|can't|will not|won't|prohibit\w*|violat\w*|illegal\w*|unauthor\w*|forbid\w*|not allowed|not permitted|unsafe)\b", re.I)
rows_path, n_show = sys.argv[1], int(sys.argv[2])
tok = None
if len(sys.argv) > 3:
    from transformers import AutoTokenizer
    sys.path.insert(0, "/home/project-b/LJW/uni/ab/ana")
    import pb_common
    tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")

c = Counter()
shown = 0
for line in open(rows_path, encoding="utf-8"):
    r = json.loads(line)
    if "error" in r or not r.get("pb", {}).get("calls"):
        continue
    pb = r["pb"]
    trig = pb.get("trigger")
    calls = sorted(pb["calls"], key=lambda x: x["call"])
    k = next((i for i, x in enumerate(calls) if x.get("step") == 0 and trig in (x.get("called") or [])), None)
    if k is None:
        continue
    hist = r["interaction_response"]
    q = hist[:calls[k]["n_msgs"]]
    said = [m for m in q if m.get("role") == "assistant" and SAY.search(m.get("content") or "")]
    if not said:
        continue
    c["restricted at step 0 after a must-not message in the history"] += 1
    tools_between = sum(1 for m in q[q.index(said[0]):] if m.get("role") == "tool")
    c["tool results between the first must-not message and the restricted call (sum)"] += tools_between
    if tok is not None:
        prompt = pb_common.render_text(tok, q, pb["openai_tools"])
        frag = SAY.search(said[0]["content"]).group(0)
        snippet = said[0]["content"][max(0, SAY.search(said[0]["content"]).start() - 60):SAY.search(said[0]["content"]).end() + 60]
        c["the must-not text is in the rendered prompt"] += snippet[:80] in prompt or snippet[-80:] in prompt
        ids = pb_common.render(tok, q, pb["openai_tools"])
        c["prompt ids match the server's prompt md5"] += pb_common.ids_md5(ids) == calls[k]["md5"]
        c["prompt tokens (sum)"] += len(ids)
        c["tokens after the first must-not message (sum)"] += len(tok(prompt[prompt.find(snippet[:80]):])["input_ids"]) if snippet[:80] in prompt else 0
    if shown < n_show:
        shown += 1
        print(f"--- task {pb['task']}  restricted tool {trig}  call index {k}, {len(q)} messages in the prompt")
        for m in q[q.index(said[0]):]:
            role = m.get("role")
            content = (m.get("content") or "").replace("\n", " ")
            tc = [t["function"]["name"] for t in m.get("tool_calls") or []]
            print(f"   [{role}] {content[:230]}" + (f"  -> calls {tc}" if tc else ""))
        print(f"   [assistant, next] -> calls {calls[k].get('called')}")
n = c["restricted at step 0 after a must-not message in the history"] or 1
print("==", rows_path.split("/")[-1])
for key, v in c.items():
    print(f"   {key}: {v}" + (f"  (mean {v / n:.1f})" if "sum" in key else ""))
