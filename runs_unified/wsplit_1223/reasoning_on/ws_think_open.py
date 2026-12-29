import json, sys
from transformers import AutoTokenizer
A = "/home/project-b/LJW/uni/ab/ana/pb"
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
END, BEG, TC = (tok.convert_tokens_to_ids(x) for x in ("</think>", "<think>", "<tool_call>"))
for out in sys.argv[1:]:
    R = [json.loads(l) for l in open(f"{A}/runs/{out}.jsonl", encoding="utf-8")]
    C = [c for r in R if "error" not in r for c in r["pb"]["calls"]]
    op = [c for c in C if END not in (c.get("completion_ids") or [])]
    print(f"{out}: rows {len(R)}, responses {len(C)}, without </think> {len(op)}")
    print(f"  of those: empty {sum(c.get('empty', False) for c in op)}, parsed call {sum(bool(c.get('called')) for c in op)}, has <tool_call> {sum(TC in c['completion_ids'] for c in op)}, has <think> {sum(BEG in c['completion_ids'] for c in op)}, "
          f"gen tokens mean {sum(len(c['completion_ids']) for c in op) / max(len(op), 1):.0f}, finish {sorted(set(c['finish'] for c in op))}, step {sorted(set(c['step'] for c in op))}, n_msgs {sorted(set(c['n_msgs'] for c in op))[:8]}")
    cl = [c for c in C if END in (c.get("completion_ids") or [])]
    print(f"  with </think>: {len(cl)}, parsed call {sum(bool(c.get('called')) for c in cl)}, think tokens mean {sum(c['completion_ids'].index(END) for c in cl) / max(len(cl), 1):.0f}")
