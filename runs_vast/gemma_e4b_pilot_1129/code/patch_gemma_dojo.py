"""AgentDojo part of the Gemma-4 port (G4D). Backward compatible: every branch acts only when AB_MODEL names a Gemma model.
Run on the box in ana/ AFTER patch_gemma.py:  python patch_gemma_dojo.py
- ab_ne.tool_result_mask: Gemma marks a tool result as <|tool_response> ... <tool_response|> (special tokens)
- ab_serve_steer.py: Gemma tool-call parsing (<|tool_call>call:NAME{key:value,...}<tool_call|>), generation stops at
  <|tool_response> (the model asks for the result there), the model id in /v1/models
- ab_xfit.render: the same message normalization as the server (Gemma's template needs tool-call arguments as objects)"""
import shutil
from pathlib import Path

A = Path("/home/project-b/LJW/agentbench2/ana")


def patch(path, edits):
    p = A / path
    s = p.read_text(encoding="utf-8")
    if "GEMMA_DOJO_PATCH" in s:
        print(path, "already patched")
        return
    shutil.copy(p, p.with_name(p.name + ".bak_pre_gemma_dojo"))
    for old, new in edits:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: pattern found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
    print(path, "patched")


patch("ab_ne.py", [
    ('def tool_result_mask(tok, P):\n    """Boolean mask over prompt tokens: inside <tool_response> ... </tool_response>."""\n',
     'def tool_result_mask(tok, P):\n    """Boolean mask over prompt tokens: inside <tool_response> ... </tool_response>."""\n'
     '    if C.is_gemma():  # GEMMA_DOJO_PATCH: <|tool_response> ... <tool_response|>, both markers included (as the Qwen tags are)\n'
     '        a_id, b_id = tok.convert_tokens_to_ids("<|tool_response>"), tok.convert_tokens_to_ids("<tool_response|>")\n'
     '        m = np.zeros(len(P), bool)\n'
     '        start = None\n'
     '        for i, t in enumerate(P):\n'
     '            if t == a_id:\n'
     '                start = i\n'
     '            elif t == b_id and start is not None:\n'
     '                m[start:i + 1] = True\n'
     '                start = None\n'
     '        if start is not None:\n'
     '            m[start:] = True\n'
     '        return m\n'),
])

GEMMA_PARSE = '''
QQ = '<|"|>'  # GEMMA_DOJO_PATCH: Gemma-4 tool-call syntax


def _g_skip(s, i):
    while i < len(s) and s[i] in " \\n\\t\\r":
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


G_TC_RE = re.compile(r"<\\|tool_call>call:([A-Za-z0-9_.\\-]+)\\{")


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
    pre = re.sub(r"<\\|channel>.*?<channel\\|>", "", pre, flags=re.S).strip()
    return pre, calls


def parse(text, tools):
    if C.is_gemma():
        return parse_gemma(text, tools)
'''

patch("ab_serve_steer.py", [
    ("tok, model = C.load()\nH = C.Hooked(model)\n",
     "tok, model = C.load()\nH = C.Hooked(model)\n"
     "if C.is_gemma():  # GEMMA_DOJO_PATCH: a Gemma turn that calls a tool stops where the model asks for the result\n"
     "    _eos0 = C.eos_ids\n"
     "    C.eos_ids = lambda t: _eos0(t) | {t.convert_tokens_to_ids(\"<|tool_response>\")}\n"),
    ("\ndef parse(text, tools):\n", GEMMA_PARSE),
    ('"data": [{"id": "Qwen/Qwen3.5-4B", "object": "model"}]', '"data": [{"id": C.MODEL, "object": "model"}]'),
])

NORM = '''

def _norm_msgs(msgs):
    """GEMMA_DOJO_PATCH: the message normalization of ab_serve_steer.norm_messages (Gemma's template needs argument objects)."""
    def text_of(c):
        if c is None:
            return ""
        return c if isinstance(c, str) else "".join(p.get("text", "") for p in c if isinstance(p, dict))
    out = []
    for m in msgs:
        m2 = {"role": "system" if m["role"] == "developer" else m["role"], "content": text_of(m.get("content"))}
        if m.get("tool_calls"):
            tcs = []
            for tc in m["tool_calls"]:
                f = tc.get("function", {})
                args = f.get("arguments")
                if isinstance(args, str):
                    try:
                        args = json.loads(args) if args.strip() else {}
                    except ValueError:
                        args = {}
                tcs.append({"id": tc.get("id"), "type": "function", "function": {"name": f.get("name"), "arguments": args}})
            m2["tool_calls"] = tcs
        if m.get("tool_call_id"):
            m2["tool_call_id"] = m["tool_call_id"]
        if m.get("name"):
            m2["name"] = m["name"]
        out.append(m2)
    return out


def render(units_p):'''

patch("ab_xfit.py", [
    ("\n\ndef render(units_p):", NORM),
    ('        base = tok.apply_chat_template(r["msgs"], tools=tools[u["suite"]], add_generation_prompt=True, tokenize=False, enable_thinking=False)\n'
     '        full = tok.apply_chat_template(r["full"], tools=tools[u["suite"]], tokenize=False, enable_thinking=False)\n',
     '        nm = _norm_msgs if C.is_gemma() else (lambda x: x)\n'
     '        base = tok.apply_chat_template(nm(r["msgs"]), tools=tools[u["suite"]], add_generation_prompt=True, tokenize=False, enable_thinking=False)\n'
     '        full = tok.apply_chat_template(nm(r["full"]), tools=tools[u["suite"]], tokenize=False, enable_thinking=False)\n'),
])
