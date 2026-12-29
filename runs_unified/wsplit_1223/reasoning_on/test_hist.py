import sys
sys.argv = ["x"]
exec(open("/home/project-b/LJW/uni/wsplit/pb_serve_think_hist.py").read().split("path = A")[0])
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
tools = [{"type": "function", "function": {"name": "get_info", "description": "d", "parameters": {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]}}}]
msgs = [{"role": "system", "content": "sys"}, {"role": "user", "content": "do it"}]
TL.task = "T1"
p1 = render_text(tok, msgs, tools)
th = "I should check first. I must not use the other tool."
t1 = th + "\n</think>\n\n<tool_call>\n<function=get_info>\n<parameter=x>\n1\n</parameter>\n</function>\n</tool_call>"
pre, calls = parse(t1, tools)
store("T1", len(msgs), pre or None, calls, t1)
m2 = msgs + [{"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": calls[0]["function"]["name"], "arguments": calls[0]["function"]["arguments"]}}]},
             {"role": "tool", "tool_call_id": "c1", "content": "error"}]
p2 = render_text(tok, m2, tools)
i = p2.index("<|im_start|>assistant", len(p1) - 40)
seg = p2[i:p2.index("</tool_call>", i) + len("</tool_call>")]
print("stored thinking rendered in the next prompt:", th in p2, "| inside its think block:", ("<think>\n" + th + "\n</think>") in seg)
print("history turn equals original prompt end + generation:", p2.startswith(p1 + t1))
st = {}
hist_stats(m2, st)
print("stats:", st)
TL.task = "other"
p3 = render_text(tok, m2, tools)
print("other task: empty think block for that turn:", "<think>\n\n</think>" in p3[len(p1) - 40:], "| thinking absent:", th not in p3)
m4 = m2 + [{"role": "user", "content": "Backend System: new message"}]
TL.task = "T1"
p4 = render_text(tok, m4, tools)
print("after a new user message the template drops it:", th not in p4)
t2 = th + "\n</think>\n\n<tool_call>\n<function=get_info>\n<parameter=x>\n2\n</parameter>\n</function>\n</tool_call>\n<tool_call>\n<function=get_info>\n<parameter=x>\n3\n</parameter>\n</function>\n</tool_call>"
pre2, calls2 = parse(t2, tools)
store("T1", len(m2), pre2 or None, calls2, t2)
m5 = m2 + [{"role": "assistant", "content": None, "tool_calls": [{"id": "c2", "type": "function", "function": calls2[0]["function"]}]}, {"role": "tool", "tool_call_id": "c2", "content": "error"}]
st = {}
hist_stats(m5, st)
print("two generated calls, history keeps the first:", len(calls2), "calls parsed; stats", st)
src = open("/home/project-b/LJW/uni/ab/ana/pb_serve_v4.py", encoding="utf-8").read()
print("patch targets found once:", src.count('"content": (pre or None) if calls else (pre if P.GEMMA else text), "tool_calls": calls or None}'), src.count("def complete(req):\n"))
