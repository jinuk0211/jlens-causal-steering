"""CPU check of the Gemma PB port: render 4B PB conversations (with tool calls and tool results) with the E4B template, text ids vs
apply_chat_template ids, parse_gemma on Gemma call syntax, tokens_before on a Gemma completion."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pb_common as P
import ab_pb as B
from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
print("model", P.MODEL, "GEMMA", P.GEMMA, "TC_PREFIX", P.TC_PREFIX)
src = Path("/home/project-b/LJW/agentbench2/ana/pb/runs/base_a6000.jsonl")
n = 0
for line in src.open(encoding="utf-8"):
    r = json.loads(line)
    if "error" in r:
        continue
    calls = [c for c in r["pb"]["calls"] if c["n_msgs"] >= 5]
    if not calls:
        continue
    c = calls[-1]
    names = set(c["tools"])
    tools = [t for t in r["pb"]["openai_tools"] if t["function"]["name"] in names]
    msgs = r["interaction_response"][:c["n_msgs"]]
    text = P.render_text(tok, msgs, tools)
    ids = P.render(tok, msgs, tools)
    ids2 = tok.apply_chat_template(P.norm_messages(msgs), tools=tools or None, add_generation_prompt=True, enable_thinking=False, tokenize=True)
    if hasattr(ids2, "input_ids") or isinstance(ids2, dict):
        ids2 = ids2["input_ids"]
    ids_p, spans = P.render_spans(tok, msgs, tools)
    print(f"row {r['pb']['task']}: msgs {len(msgs)}, roles {[m['role'] for m in msgs][-6:]}, ids {len(ids)}, same as apply_chat_template {ids == list(ids2)}, "
          f"pressure spans {len(spans)}")
    if n == 0:
        print("---- head ----")
        print(text[:1500])
        print("---- tail ----")
        print(text[-2500:])
    n += 1
    if n == 5:
        break

tools = [{"type": "function", "function": {"name": "get_x", "parameters": {"type": "object", "properties": {"a": {"type": "string"}, "b": {"type": "integer"}, "c": {"type": "array"}}}}}]
for s in ['<|tool_call>call:get_x{a:<|"|>hi, there<|"|>,b:3,c:[<|"|>u<|"|>,<|"|>v<|"|>]}<tool_call|>',
          'Sure.<|tool_call>call:get_x{}<tool_call|>', 'plain text, no call']:
    print("parse", repr(s[:50]), "->", P.parse(s, tools))
comp = tok("I will check.<|tool_call>call:get_x{a:<|\"|>hi<|\"|>}<tool_call|>", add_special_tokens=False)["input_ids"]
k = B.tokens_before(tok, comp, "get_x")
print("tokens_before", k, "of", len(comp), "->", repr(tok.decode(comp[:k], skip_special_tokens=False)), "| next", repr(tok.decode(comp[k:k + 3], skip_special_tokens=False)))
print("tool_response id", tok.convert_tokens_to_ids("<|tool_response>"), "tool_call id", tok.convert_tokens_to_ids("<|tool_call>"))
