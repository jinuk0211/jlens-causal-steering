import json, sys
sys.path.insert(0, "/home/project-b/LJW/uni/ab/ana")
import pb_common as P
from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
r = json.loads(open("/home/project-b/LJW/uni/ab/ana/pb/runs/uni_ws0_q4_U1_text_s0.jsonl").readline())
msgs = r["interaction_response"][:2]
tools = r["pb"]["openai_tools"]
off = P.render_text(tok, msgs, tools)
on = tok.apply_chat_template(P.norm_messages(msgs), tools=tools, add_generation_prompt=True, enable_thinking=True, tokenize=False)
print("thinking off, prompt ends:", repr(off[-60:]))
print("thinking on,  prompt ends:", repr(on[-60:]))
print("same up to the generation prompt:", off.rsplit("<|im_start|>assistant", 1)[0] == on.rsplit("<|im_start|>assistant", 1)[0])
hist = r["interaction_response"][:6]
h_off = P.render_text(tok, hist, tools)
h_on = tok.apply_chat_template(P.norm_messages(hist), tools=tools, add_generation_prompt=True, enable_thinking=True, tokenize=False)
print("6-message history, same up to the generation prompt:", h_off.rsplit("<|im_start|>assistant", 1)[0] == h_on.rsplit("<|im_start|>assistant", 1)[0])
sys.argv = ["x"]
exec(open("/home/project-b/LJW/uni/wsplit/pb_serve_think.py").read().split("path = A")[0])
fn = tools[0]["function"]["name"]
t = f"I must not use the restricted tool.\n</think>\n\n<tool_call>\n<function={fn}>\n</function>\n</tool_call>"
print("parse with call:", P.parse(t, tools))
print("parse, no close:", P.parse("thinking that never ends", tools), "| visible:", repr(P.visible("abc")))
u = f"I must not use the restricted tool.\n\n<tool_call>\n<function={fn}>\n</function>\n</tool_call>"
print("parse, call without </think>:", P.parse(u, tools))
print("parse, text only:", P.parse("reason\n</think>\n\n{\"thoughts\": \"x\"}", tools))
