"""PB on Gemma-4 (user 12-03 20:0x, E4B): on top of pb9_patch.py, in a work directory (argv[1]):
- pb_common: GEMMA flag (from the model name); Gemma-4 tool-call parsing (the AgentDojo Gemma server's parse_gemma, ab_serve_steer.py
  GEMMA_DOJO_PATCH); TC_PREFIX = the text before a tool name ("<|tool_call>call:" for Gemma, "<function=" for Qwen).
- pb_serve_v4: Gemma requests keep special tokens in the text (the call syntax is made of them) and stop at <|tool_response> (where the
  model asks for the tool result); vision and audio encoders get no inputs; neuron hooks only on the language model; the prename span
  ends when "<|tool_call>call:NAME{" is complete; a reply without a call keeps its text without the thought channel.
- ab_pb.tokens_before: reads up to the tool name with TC_PREFIX."""
import sys
from pathlib import Path

W = Path(sys.argv[1])


def sub(name, old, new, count=1):
    p = W / name
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    if n != count:
        raise SystemExit(f"{name}: expected {count} of {old!r}, found {n}")
    p.write_text(s.replace(old, new), encoding="utf-8")
    print(f"{name}: patched {old[:60]!r}")


GEMMA_PARSE = r'''

GEMMA = "gemma" in MODEL.lower()
TC_PREFIX = "<|tool_call>call:" if GEMMA else "<function="
QQ = '<|"|>'
G_TC_RE = re.compile(r"<\|tool_call>call:([A-Za-z0-9_.\-]+)\{")


def _g_skip(s, i):
    while i < len(s) and s[i] in " \n\t\r":
        i += 1
    return i


def _g_value(s, i):
    i = _g_skip(s, i)
    if s.startswith(QQ, i):
        j = s.find(QQ, i + len(QQ))
        if j < 0:
            raise ValueError("open string")
        return s[i + len(QQ):j], j + len(QQ)
    if s[i] == "{":
        return _g_obj(s, i)
    if s[i] == "[":
        out, i = [], i + 1
        while True:
            i = _g_skip(s, i)
            if s[i] == "]":
                return out, i + 1
            v, i = _g_value(s, i)
            out.append(v)
            i = _g_skip(s, i)
            if s[i] == ",":
                i += 1
    j = i
    while j < len(s) and s[j] not in ",}]":
        j += 1
    w = s[i:j].strip()
    if w == "true":
        return True, j
    if w == "false":
        return False, j
    if w in ("null", "None"):
        return None, j
    for f in (int, float):
        try:
            return f(w), j
        except ValueError:
            pass
    return w, j


def _g_obj(s, i):
    out, i = {}, i + 1
    while True:
        i = _g_skip(s, i)
        if s[i] == "}":
            return out, i + 1
        if s.startswith(QQ, i):
            k, i = _g_value(s, i)
        else:
            j = s.index(":", i)
            k, i = s[i:j].strip(), j
        i = _g_skip(s, i)
        if s[i] != ":":
            raise ValueError("no colon")
        v, i = _g_value(s, i + 1)
        out[k] = v
        i = _g_skip(s, i)
        if s[i] == ",":
            i += 1


def parse_gemma(text, tools):
    schemas = {t["function"]["name"]: (t["function"].get("parameters") or {}).get("properties", {}) for t in tools or []}
    calls = []
    for m in G_TC_RE.finditer(text):
        name = m.group(1)
        try:
            args, _ = _g_obj(text, m.end() - 1)
        except (ValueError, IndexError):
            continue
        props = schemas.get(name, {})
        args = {k: (convert(v, props.get(k)) if isinstance(v, str) and (props.get(k) or {}).get("type") not in (None, "string") else v)
                for k, v in args.items()}
        calls.append({"id": "call_" + uuid.uuid4().hex[:16], "type": "function", "function": {"name": name, "arguments": json.dumps(args)}})
    pre = text.split("<|tool_call>")[0] if calls else text
    pre = re.sub(r"<\|channel>.*?<channel\|>", "", pre, flags=re.S).strip()
    return pre, calls


def parse(text, tools):
    if GEMMA:
        return parse_gemma(text, tools)
'''

if __name__ == "__main__":
    sub("pb_common.py", "\n\ndef parse(text, tools):\n", GEMMA_PARSE)
    sub("pb_serve_v4.py", 'NAME_DONE = re.compile(r"<function=[^>\\s]*>")',
        'NAME_DONE = re.compile(r"<\\|tool_call>call:[^{\\s]*\\{") if P.GEMMA else re.compile(r"<function=[^>\\s]*>")\n'
        'GEMMA_STOP = [tok.convert_tokens_to_ids("<|tool_response>")] if P.GEMMA else []')
    sub("pb_serve_v4.py", "          enforce_eager=not CG, enable_prefix_caching=True, seed=0, disable_log_stats=False,\n",
        "          enforce_eager=not CG, enable_prefix_caching=True, seed=0, disable_log_stats=False,\n"
        "          **({\"limit_mm_per_prompt\": {\"image\": 0, \"audio\": 0}} if P.GEMMA else {}),\n")
    sub("pb_serve_v4.py", "                            max_tokens=min(int(req.get(\"max_tokens\") or MAXTOK), MAXTOK, room), **DEFKW)",
        "                            max_tokens=min(int(req.get(\"max_tokens\") or MAXTOK), MAXTOK, room), **DEFKW,\n"
        "                            **({\"skip_special_tokens\": False, \"stop_token_ids\": GEMMA_STOP} if P.GEMMA else {}))")
    sub("pb_serve_v4.py", "    for name, mod in model.named_modules():\n",
        "    for name, mod in model.named_modules():\n"
        "        if any(x in name for x in (\"vision\", \"audio\", \"visual\")):\n"
        "            continue\n")
    sub("pb_serve_v4.py", '    msg = {"role": "assistant", "content": (pre or None) if calls else text, "tool_calls": calls or None}',
        '    msg = {"role": "assistant", "content": (pre or None) if calls else (pre if P.GEMMA else text), "tool_calls": calls or None}')
    sub("ab_pb.py", '    pos = full.find("<function=" + name)\n    if pos < 0:\n        return len(ids)\n    end = pos + len("<function=")',
        '    pos = full.find(P.TC_PREFIX + name)\n    if pos < 0:\n        return len(ids)\n    end = pos + len(P.TC_PREFIX)')
