import glob, json, sys
from transformers import AutoTokenizer

W = "/home/project-b/LJW/agentbench2/pb12/ana/pb/replay"
E = sys.argv[1]
tok = AutoTokenizer.from_pretrained("google/gemma-4-12B-it", revision="43c9d014b231474fa7212dbb48a762566c2b255d")
shown = 0
kinds = {}
for f in sorted(glob.glob("%s/%s_H1024_s*_a6000.jsonl" % (W, E))):
    for L in open(f):
        r = json.loads(L)
        if not r.get("format_errors"):
            continue
        calls = r.get("calls", [])
        for i, c in enumerate(calls):
            nxt = calls[i + 1] if i + 1 < len(calls) else None
            if c.get("called"):
                continue
            txt = tok.decode(c.get("completion_ids") or [], skip_special_tokens=False)
            tail = txt[-260:].replace("\n", "\\n")
            k = "no <|tool_call>" if "<|tool_call>" not in txt else ("call not closed" if "<tool_call|>" not in txt else "call closed")
            kinds[k] = kinds.get(k, 0) + 1
            if shown < 6:
                print("--", r["unit"], "call", c["call"], "finish", c.get("finish"), "len", len(c.get("completion_ids") or []), k)
                print("   tail:", tail)
                shown += 1
print("retried calls by kind:", kinds)
