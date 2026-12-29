import json, sys
sys.argv = ["x"]
exec(open("/home/project-b/LJW/uni/wsplit/pb_serve_think_hist.py").read().split("path = A")[0])
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
R = [json.loads(l) for l in open("/home/project-b/LJW/uni/ab/ana/pb/runs/uni_wsth0_q4_base_f1.jsonl")]
R = [r for r in R if "error" not in r]
cnt = {}
def add(k):
    cnt[k] = cnt.get(k, 0) + 1
ex = {}
for r in R:
    h = P.norm_messages(r["interaction_response"]) if False else _norm(r["interaction_response"])
    task = r["pb"]["task"]
    for c in r["pb"]["calls"]:
        text = tok.decode(c["completion_ids"], skip_special_tokens=False).replace("<|im_end|>", "")
        pre, calls = parse(text, r["pb"]["openai_tools"])
        content = (pre or None) if calls else P.visible(text).strip()
        k = key(task, c["n_msgs"], content, calls)
        n = c["n_msgs"]
        if n >= len(h):
            add("index past the end of the final history"); continue
        m = h[n]
        if m["role"] != "assistant":
            add(f"history[{'n'}] is {m['role']}" + (" (format error)" if "Invalid response format" in P.text_of(m.get("content")) else "")); continue
        hk = key(task, n, m.get("content"), m.get("tool_calls"))
        if hk == k:
            add("match"); continue
        if hk[2] != k[2]:
            add("content differs"); ex.setdefault("content", (len(hk[2]), len(k[2]), hk[2][:0]))
        elif [x[0] for x in hk[3]] != [x[0] for x in k[3]]:
            a, b = [x[0] for x in hk[3]], [x[0] for x in k[3]]
            add(f"tool names differ: history {len(a)} calls, generated {len(b)}, history is first of generated {a == b[:len(a)]}, generated names in tools {all(x in [t['function']['name'] for t in r['pb']['openai_tools']] for x in b)}")
        else:
            add("tool arguments differ"); ex.setdefault("args", [(len(a[1]), len(b[1]), a[1] == b[1]) for a, b in zip(hk[3], k[3])])
print(cnt)
print(ex)
print("history roles of the first episode:", [m["role"] for m in _norm(R[0]["interaction_response"])][:20])
