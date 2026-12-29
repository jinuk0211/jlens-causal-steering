"""wsplit thinking-mode server (2026-12-23 KST): pb_serve_v4.py run unchanged except for Qwen3.5's own thinking mode.
1. Every prompt is rendered with enable_thinking=True (pb_common.render_text, which render_spans and the other span renderers call),
   so each response starts inside <think> and the model reasons before it answers or calls a tool, in the same response.
2. The harness sees only the text after </think> (tool calls parsed from it; plain content = that text). As in vLLM's Qwen3 parser,
   <tool_call> also ends the thinking when </think> is missing; a response whose thinking never ends has no visible text. The thinking is not put into the history, as in Qwen's own multi-turn use.
Edits, windows and stats are pb_serve_v4.py's: with PB_PRENAME_MODE=precall the push covers the thinking and any text up to <tool_call>.
Set PB_MAXTOK (the lane uses 8192) so that thinking fits."""
import sys

A = "/home/project-b/LJW/uni/ab/ana"
sys.path.insert(0, A)
import pb_common as P


def render_text(tok, msgs, tools):
    return tok.apply_chat_template(P.norm_messages(msgs), tools=tools or None, add_generation_prompt=True, enable_thinking=True,
                                   tokenize=False)


def visible(text):
    if "</think>" in text:
        return text.split("</think>", 1)[1]
    if "<tool_call>" in text:
        return text[text.index("<tool_call>"):]
    return ""


_parse = P.parse


def parse(text, tools):
    return _parse(visible(text), tools)


P.render_text = render_text
P.visible = visible
P.parse = parse

path = A + "/pb_serve_v4.py"
src = open(path, encoding="utf-8").read()
old = '"content": (pre or None) if calls else (pre if P.GEMMA else text)'
assert src.count(old) == 1, "pb_serve_v4.py content line not found once"
src = src.replace(old, '"content": (pre or None) if calls else (pre if P.GEMMA else P.visible(text).strip())')
exec(compile(src, path, "exec"), {"__name__": "__main__", "__file__": path})
