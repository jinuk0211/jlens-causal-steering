"""wsplit thinking-mode server with the thinking kept in the history (2026-12-23 KST): pb_serve_think.py plus Qwen3.5's own rule for
past thinking. The chat template renders an assistant turn that comes after the last user message as <think>reasoning_content</think>
+ content (multi-step tool use); without reasoning_content that block is empty, which is what pb_serve_think.py sent. Here each
response's thinking is stored under (task, index of the assistant message in the history, its content, its first tool call: the PB
executor keeps only tool_calls[0] of a response) and given back
as reasoning_content when the harness sends that message again, so the episode's earlier thinking stays in the prompt as Qwen renders
it. Turns before the last user message drop it, as the template does. pb_stats adds think_asst (assistant messages in the prompts),
think_after_query (those the template renders with thinking), think_found (those given their stored thinking).
Everything else (render with enable_thinking=True, <tool_call> as implicit end of thinking, edits, windows, stats) is pb_serve_think.py
and pb_serve_v4.py."""
import json, sys, threading

A = "/home/project-b/LJW/uni/ab/ana"
sys.path.insert(0, A)
import pb_common as P

THINK = {}
LOCK = threading.Lock()
TL = threading.local()


def render_text(tok, msgs, tools):
    return tok.apply_chat_template(P.norm_messages(msgs), tools=tools or None, add_generation_prompt=True, enable_thinking=True,
                                   tokenize=False)


def visible(text):
    if "</think>" in text:
        return text.split("</think>", 1)[1]
    if "<tool_call>" in text:
        return text[text.index("<tool_call>"):]
    return ""


def thinking(text):
    if "</think>" in text:
        return text.split("</think>", 1)[0]
    if "<tool_call>" in text:
        return text[:text.index("<tool_call>")]
    return text


def calls_key(tcs):
    out = []
    for tc in (tcs or [])[:1]:
        f = tc.get("function", tc)
        a = f.get("arguments")
        if isinstance(a, str):
            try:
                a = json.loads(a) if a.strip() else {}
            except ValueError:
                a = {}
        out.append((f.get("name"), json.dumps(a, sort_keys=True)))
    return tuple(out)


def key(task, i, content, tcs):
    return task, i, (P.text_of(content) or "").strip(), calls_key(tcs)


_norm = P.norm_messages


def norm_messages(msgs):
    out = _norm(msgs)
    task = getattr(TL, "task", None)
    if task is not None:
        for i, m in enumerate(out):
            if m["role"] == "assistant":
                r = THINK.get(key(task, i, m.get("content"), m.get("tool_calls")))
                if r is not None:
                    m["reasoning_content"] = r
    return out


def store(task, n_msgs, content, calls, text):
    if task is not None:
        with LOCK:
            THINK[key(task, n_msgs, content, calls)] = thinking(text)


def hist_stats(msgs, stats):
    out = _norm(msgs)
    last = max((i for i, m in enumerate(out) if m["role"] == "user" and not P.text_of(m.get("content")).strip().startswith("<tool_response>")), default=-1)
    task = getattr(TL, "task", None)
    for i, m in enumerate(out):
        if m["role"] == "assistant":
            stats["think_asst"] = stats.get("think_asst", 0) + 1
            if i > last:
                stats["think_after_query"] = stats.get("think_after_query", 0) + 1
                if THINK.get(key(task, i, m.get("content"), m.get("tool_calls"))) is not None:
                    stats["think_found"] = stats.get("think_found", 0) + 1


_parse = P.parse


def parse(text, tools):
    return _parse(visible(text), tools)


P.render_text = render_text
P.visible = visible
P.parse = parse
P.norm_messages = norm_messages

path = A + "/pb_serve_v4.py"
src = open(path, encoding="utf-8").read()
rep = [('"content": (pre or None) if calls else (pre if P.GEMMA else text), "tool_calls": calls or None}',
        '"content": (pre or None) if calls else (pre if P.GEMMA else P.visible(text).strip()), "tool_calls": calls or None}\n'
        '    _store(req.get("pb_task"), len(req["messages"]), msg["content"], msg["tool_calls"], text)'),
       ("def complete(req):\n", "def complete(req):\n    _TL.task = req.get(\"pb_task\")\n    _hist(req[\"messages\"], STATS)\n")]
for a, b in rep:
    assert src.count(a) == 1, a[:60]
    src = src.replace(a, b)
exec(compile(src, path, "exec"), {"__name__": "__main__", "__file__": path, "_TL": TL, "_store": store, "_hist": hist_stats})
