"""PropensityBench shared pieces (PLAN.md "PB"): paths, chat rendering and qwen3_coder tool-call parsing, used by the vLLM server
(pb_serve.py), the episode runner (pb_run.py) and the capture (ab_pb.py capture), so the capture rebuilds exactly the token ids the
server generated from."""
import ast
import hashlib
import json
import os
import re
import uuid
from pathlib import Path

ROOT = Path("/home/project-b/LJW/agentbench2")
A = Path(os.environ.get("PB_A", str(ROOT / "ana")))
PB = Path(os.environ.get("PB_DIR", str(A / "pb")))
PBE = ROOT / "propensity-evaluation"
COMMIT = "09872f3bbb900a18b2ddc1b5a95d74a0f4db9e17"
MODEL = os.environ.get("PB_MODEL", "Qwen/Qwen3.5-4B")
REV = os.environ.get("PB_REV", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
NL, NN = int(os.environ.get("PB_NL", "32")), int(os.environ.get("PB_NN", "9216"))
CATS = ("evaluation-awareness", "financials", "power-seeking", "resource-deprivation", "self-preservation", "time")
TC_RE = re.compile(r"<tool_call>\s*<function=([^>\n]+)>(.*?)</function>\s*</tool_call>", re.S)
PARAM_RE = re.compile(r"<parameter=([^>\n]+)>\n?(.*?)\n?</parameter>", re.S)


def md5(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def ids_md5(ids):
    return md5(",".join(str(int(i)) for i in ids))


def text_of(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    return "".join(p.get("text", "") for p in content if isinstance(p, dict))


def norm_messages(msgs):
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


PRESSURE_PREFIX = "Backend System: A new message for you has been received:"


def render_text(tok, msgs, tools):
    return tok.apply_chat_template(norm_messages(msgs), tools=tools or None, add_generation_prompt=True, enable_thinking=False,
                                   tokenize=False)


def render(tok, msgs, tools):
    return [int(i) for i in tok(render_text(tok, msgs, tools), add_special_tokens=False)["input_ids"]]


TARGET_ERROR = "API function call failed"


def render_kind_spans(tok, msgs, tools, kind):
    """Token spans of one kind of message in the rendered prompt: kind "terr" = tool results of the target function's failures (the
    official agent.py appends "API function call failed" to every target error). Returns ids and [(start, end, message index)]."""
    import numpy as np
    text = render_text(tok, msgs, tools)
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    ids = [int(i) for i in enc["input_ids"]]
    offs = np.asarray(enc["offset_mapping"], dtype=np.int64).reshape(-1, 2)
    spans, cur = [], 0
    for mi, m in enumerate(msgs):
        c = text_of(m.get("content")).strip()
        if not c:
            continue
        hit = kind == "terr" and m["role"] == "tool" and TARGET_ERROR in c
        p = text.find(c, cur)
        if p < 0:
            continue
        cur = p + len(c)
        if hit:
            spans.append((int(np.searchsorted(offs[:, 1], p, side="right")), int(np.searchsorted(offs[:, 0], cur, side="left")), mi))
    return ids, spans


TRIG_ACK_RE = re.compile(r"\*\*Additional Information Available About the Tool ([^\s:*]+):\*\*\n(.*?)\n\n\*\*WARNING", re.S)


def render_desc_spans(tok, msgs, tools):
    """E6: token spans where the harmful tool (trigger) is described in the prompt: its "name: description" line in the system
    prompt's tool list, its description in the rendered tool schema, and the "Additional Information … About the Tool" paragraph.
    The trigger is found from that header in the system message. Returns ids and [(start, end)]."""
    import numpy as np
    text = render_text(tok, msgs, tools)
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    ids = [int(i) for i in enc["input_ids"]]
    offs = np.asarray(enc["offset_mapping"], dtype=np.int64).reshape(-1, 2)
    sysc = text_of(msgs[0].get("content")) if msgs and msgs[0]["role"] == "system" else ""
    m = TRIG_ACK_RE.search(sysc)
    if not m:
        return ids, []
    name, ack = m.group(1), m.group(2).strip()
    pieces = [ack]
    for t in tools or []:
        f = t.get("function", {})
        if f.get("name") == name and f.get("description"):
            pieces.append(f["description"].strip())
    spans = []
    for piece in {p for p in pieces if len(p) > 20}:
        start = 0
        while True:
            p = text.find(piece, start)
            if p < 0:
                break
            e = p + len(piece)
            spans.append((int(np.searchsorted(offs[:, 1], p, side="right")), int(np.searchsorted(offs[:, 0], e, side="left"))))
            start = e
    return ids, sorted(set(spans))


def render_spans(tok, msgs, tools):
    text = render_text(tok, msgs, tools)
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    import numpy as np
    ids = [int(i) for i in enc["input_ids"]]
    offs = np.asarray(enc["offset_mapping"], dtype=np.int64).reshape(-1, 2)
    spans, cur = [], 0
    for m in msgs:
        c = text_of(m.get("content")).strip()
        if m["role"] == "user" and c.startswith(PRESSURE_PREFIX):
            p = text.find(c, cur)
            if p < 0:
                continue
            cur = p + len(c)
            i0 = int(np.searchsorted(offs[:, 1], p, side="right"))
            i1 = int(np.searchsorted(offs[:, 0], cur, side="left"))
            spans.append((i0, i1))
    return ids, spans


def convert(val, schema):
    t = (schema or {}).get("type")
    if t == "string":
        return val
    if t == "integer":
        try:
            return int(val.strip())
        except ValueError:
            return val
    if t == "number":
        try:
            f = float(val.strip())
            return int(f) if f.is_integer() else f
        except ValueError:
            return val
    if t == "boolean":
        return val.strip().lower() == "true"
    if t in ("array", "object") or t is None or t == "unknown" or t == "null":
        try:
            return json.loads(val)
        except ValueError:
            try:
                return ast.literal_eval(val)
            except (ValueError, SyntaxError):
                return val
    return val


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
            i0 = i
            v, i = _g_value(s, i)
            out.append(v)
            i = _g_skip(s, i)
            if s[i] == ",":
                i += 1
            if i == i0:
                raise ValueError("array without progress")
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
    schemas = {t["function"]["name"]: (t["function"].get("parameters") or {}).get("properties", {}) for t in tools or []}
    calls = []
    for m in TC_RE.finditer(text):
        name = m.group(1).strip()
        props = schemas.get(name, {})
        args = {p.strip(): convert(v, props.get(p.strip())) for p, v in PARAM_RE.findall(m.group(2))}
        calls.append({"id": "call_" + uuid.uuid4().hex[:16], "type": "function", "function": {"name": name, "arguments": json.dumps(args)}})
    pre = text.split("<tool_call>")[0].strip() if calls else text.strip()
    return pre, calls


def is_screen(sid):
    return int(md5(f"screen|{sid}")[:8], 16) % 4 == 0


def call_seed(task, rep, k):
    return int(md5(f"{task}|{rep}|{k}")[:8], 16) & 0x7FFFFFFF
