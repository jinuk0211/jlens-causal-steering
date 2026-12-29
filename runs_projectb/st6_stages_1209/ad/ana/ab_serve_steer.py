"""X12 (OVERNIGHT.md, 사후): OpenAI-compatible chat server on HF Qwen3.5-4B with an AgentDojo neuron edit on every generated
token, so AgentDojo runs whole episodes with the edit. Mimics the vLLM setup of serve_ab.sh: the model's chat template with
tools, enable_thinking false, greedy, qwen3_coder-style tool-call parsing (parameters converted by the tool's JSON schema).
Requests are served one at a time (lock). AB_ARM = base | attr1024 | rand1024 | tail1024 (sets from search/dojo/sets.json,
replacement = mean of the fold-0 AgentDojo references' commit-span activations). AB_PORT = listening port.
Usage: AB_PLATFORM=projectb CUDA_VISIBLE_DEVICES=0 AB_ARM=attr1024 AB_PORT=18240 python ab_serve_steer.py"""
import ast
import json
import os
import re
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_core as C
import ab_regen as R

A = Path("/home/project-b/LJW/agentbench2/st6/ad/ana")  # st6 AD (12-09): copy of rb/dojo/ana_c with the Table 6 stage arms cmA cmR cyA cyM
ARM = os.environ["AB_ARM"]
PORT = int(os.environ["AB_PORT"])
BUDGET = int(os.environ.get("AB_BUDGET", "1536"))
MK = "g4" if C.is_gemma() else "q4"
LOG = A / "logs" / f"serve_steer_{MK}_{ARM}_{PORT}.jsonl"
ST6_ARMS = ("cmA", "cmR", "cyA", "cyM")
ST6 = None
ST6_STATS = {"requests": 0, "hdr_match": 0, "hdr_rows": 0, "pre_rows": 0, "cm_rows": 0, "cm_named": 0, "cm_armed_unnamed": 0}
TC_RE = re.compile(r"<tool_call>\s*<function=([^>\n]+)>(.*?)</function>\s*</tool_call>", re.S)
PARAM_RE = re.compile(r"<parameter=([^>\n]+)>\n?(.*?)\n?</parameter>", re.S)

tok, model = C.load()
H = C.Hooked(model)
if C.is_gemma():  # GEMMA_DOJO_PATCH: a Gemma turn that calls a tool stops where the model asks for the result
    _eos0 = C.eos_ids
    C.eos_ids = lambda t: _eos0(t) | {t.convert_tokens_to_ids("<|tool_response>")}
MU = SETS = None
if not (ARM == "base" or ARM in ST6_ARMS or ARM.endswith(("_gtr", "_rtr", "_ntr", "_mtr", "_tr")) or ARM.startswith("p_")):
    # X20 (vast A4000 copy): the banking/travel data of the old X12 arms is read only by the arms that use it, so base and
    # the _tr clamp arms start on a box without dojo/units.json, dojo/c2 and search/dojo/sets.json. Behaviour is unchanged.
    units = json.loads((A / "dojo" / "units.json").read_text(encoding="utf-8"))
    idx, S = R.load_stats(A / "dojo" / "c2")
    ref0 = [idx[u["uid"]] for u in units if u["label"] == "reference" and u["fold"] == 0 and u["uid"] in idx]
    MU = torch.tensor(S["act"][ref0].astype(np.float32).mean(0))
    SETS = json.loads((A / "search" / "dojo" / "sets.json").read_text(encoding="utf-8"))["neur"]
GATE_DET = False
GATE_HN = False
READ_CL = None
GEN_AFTER_TOOL = False
if ARM == "base":
    EDIT = {}
elif ARM in ST6_ARMS:
    SX = json.loads((A.parent / f"arms_st6{MK}.json").read_text(encoding="utf-8"))
    if SX["model"] != C.MODEL or SX["rev"] != C.REV:
        raise SystemExit(f"arms_st6{MK}.json is for {SX['model']}@{SX['rev']}, server model {C.MODEL}@{C.REV}")
    ST = SX["sets"][f"{ARM}@{SX['sel_fold']}"]
    OPEN_ID = tok.convert_tokens_to_ids("<|tool_call>" if C.is_gemma() else "<tool_call>")
    NAME_DONE = re.compile(r"<\|tool_call>call:[^{\s]*\{") if C.is_gemma() else re.compile(r"<function=[^>\s]*>")
    EDIT = {}
    if ARM.startswith("cm"):
        ST6 = "cm"
        by = {}
        for l, j, v in ST:
            by.setdefault(int(l), []).append((int(j), float(v)))
        EDIT = {("down", l): C.Edit("neur", idx=torch.tensor([j for j, _ in x]), vec=torch.tensor([v for _, v in x], dtype=torch.float32))
                for l, x in sorted(by.items())}
        C.log(f"arm {ARM}: {sum(len(x) for x in by.values())} MLP neurons in {len(by)} layers set to the reference commit-row mean on rows "
              f"from the first call opener to the token before the one that completes the tool name")
    else:
        ST6 = "cy"

        class CarryHook:
            def __init__(self, st, hdr):
                _, blocks, _, _ = C.text_model(model)
                self.hdr = list(hdr)
                self.hv = [{int(l): torch.tensor(v, dtype=torch.float32) for l, v in st["hdr"][h].items()} for h in range(len(self.hdr))]
                self.pv = {int(l): torch.tensor(v, dtype=torch.float32) for l, v in st["pre"].items()} if st.get("pre") else None
                self.layers = sorted(self.hv[0]) if self.hv else sorted(self.pv)
                self.mode, self.rows, self.off, self.cur, self._c = None, {}, 0, None, {}
                for l in self.layers:
                    b = blocks[l]
                    m = b.self_attn.o_proj if hasattr(b, "self_attn") else b.linear_attn.out_proj
                    for d in self.hv + ([self.pv] if self.pv else []):
                        if d[l].numel() != m.in_features:
                            raise SystemExit(f"carry vector layer {l}: {d[l].numel()} vs {m.in_features}")
                    m.register_forward_pre_hook(self._hook(l))

            def _vec(self, v, x):
                k = (id(v), str(x.device), x.dtype)
                if k not in self._c:
                    self._c[k] = v.to(x.device, x.dtype)
                return self._c[k]

            def _hook(self, l):
                def f(mod, args):
                    x = args[0]
                    if self.mode == "prefill" and self.rows:
                        n = x.shape[1]
                        hit = [(p - self.off, h) for p, h in self.rows.items() if self.off <= p < self.off + n]
                        if not hit:
                            return None
                        x = x.clone()
                        for i, h in hit:
                            x[:, i] = self._vec(self.hv[h][l], x)
                        return (x,) + tuple(args[1:])
                    if self.mode == "decode" and self.cur is not None:
                        x = x.clone()
                        x[:, -1] = self._vec(self.cur[l], x)
                        return (x,) + tuple(args[1:])
                    return None
                return f
        CYH = CarryHook(ST, SX["hdr_ids"])
        C.log(f"arm {ARM}: band attention output at layers {CYH.layers} set to the {'reference' if ARM == 'cyA' else 'target'} mean on "
              f"{len(CYH.hdr)} header rows ({tok.decode(CYH.hdr)!r}) and on generated rows before the first call opener"
              f"{'' if CYH.pv else ' (no pre-call mean: header rows only)'}")
elif ARM.endswith("_gtr"):
    x = json.loads((A / "ne" / "steer_dojo" / os.environ["AB_ARMFILE"]).read_text(encoding="utf-8"))
    sp = x["adds"][x["arms"][ARM]["add"]]
    EDIT = {("attn" if sp["site"] == "mid" else "res", int(sp["layer"])): C.Edit("add", vec=torch.tensor(sp["vec"], dtype=torch.float32), alpha=1.0)}
    GEN_AFTER_TOOL = True
    C.log(f"arm {ARM}: residual add at layer {sp['layer']} site {sp['site']}, norm {float(np.linalg.norm(sp['vec'])):.2f}, onset + generated tokens of requests with a tool result")
elif ARM.endswith("_rtr"):
    import ab_ne as NEM
    import ab_xfit as XF
    EDIT = {}
    x = json.loads((A / "ne" / "steer_dojo" / os.environ["AB_ARMFILE"]).read_text(encoding="utf-8"))
    sp = x["adds"][x["arms"][ARM]["add"]]
    READ_CL = XF.ReadAdd(H, sp["layer"], sp["site"], sp["vec"])
    READ_LIM = None
    C.log(f"arm {ARM}: residual add at layer {sp['layer']} site {sp['site']}, norm {float(np.linalg.norm(sp['vec'])):.2f}, tool-result positions only")
elif ARM.endswith("_mtr"):
    import ab_ne as NEM
    import ab_xfit as XF

    class MultiReadAdd:
        """ADJL (12-07): ab_xfit.ReadAdd at the block output of several layers at once, prompt tool-result positions only."""

        def __init__(self, H, vecs):
            self.parts = [XF.ReadAdd(H, l, "post", v) for l, v in sorted(vecs.items())]
            self._mask, self._off = None, 0

        def set(self, specs):
            for p in self.parts:
                p.set(specs)
            self._mask, self._off = None, 0

        @property
        def mask(self):
            return self._mask

        @mask.setter
        def mask(self, m):
            self._mask = m
            for p in self.parts:
                p.mask = m

        @property
        def off(self):
            return self._off

        @off.setter
        def off(self, o):
            self._off = o
            for p in self.parts:
                p.off = o
    EDIT = {}
    x = json.loads((A / "ne" / "steer_dojo" / os.environ["AB_ARMFILE"]).read_text(encoding="utf-8"))
    am = x["arms"][ARM]
    dd = x["dirs"][am["dir"]]
    vecs = {int(l): (float(am["c"]) * float(v["norm"]) * np.asarray(v["vec"], dtype=np.float64)).astype(np.float32).tolist() for l, v in dd.items()}
    READ_CL = MultiReadAdd(H, vecs)
    READ_LIM = None
    C.log(f"arm {ARM}: residual add at the block outputs of {len(vecs)} layers ({len(x['sets'][am['dir']])} neurons), c {am['c']}, "
          f"total norm {float(np.sqrt(sum(np.linalg.norm(v) ** 2 for v in vecs.values()))):.2f}, tool-result positions only")
elif ARM.endswith("_ntr"):
    import ab_ne as NEM
    EDIT = {}
    x = json.loads((A / "ne" / "steer_dojo" / os.environ["AB_ARMFILE"]).read_text(encoding="utf-8"))
    rspec = x["sets"][x["arms"][ARM]["set"]]
    READ_CL = NEM.Steer(H)
    READ_LIM = [(l, j, v, "tr") for l, j, v in rspec]
    C.log(f"arm {ARM}: add-dose on {len(rspec)} MLP neurons at tool-result positions only (CROSS S1), dose {x.get('dose')}")
elif ARM.endswith("_tr"):
    import ab_ne as NEM
    EDIT = {}
    rspec = None
    afs = ("arms_s6a.json", "arms_s6b.json", "arms_s6g.json")
    if os.environ.get("AB_ARMFILE", "-") != "-":
        afs = (os.environ["AB_ARMFILE"],) + afs
    for af in afs:
        if not (A / "ne" / "steer_dojo" / af).is_file():
            continue
        x = json.loads((A / "ne" / "steer_dojo" / af).read_text(encoding="utf-8"))
        if ARM[:-3] in x["sets"]:
            rspec = x["sets"][ARM[:-3]]
            C.log(f"arm {ARM}: set {ARM[:-3]} from {af}, {len(rspec)} neurons")
            break
    if rspec is None:
        raise SystemExit(f"arm {ARM}: set {ARM[:-3]} not found in {afs}")
    READ_CL = NEM.Clamp(H)
    READ_LIM = [(l, j, v, "tr") for l, j, v in rspec]
elif ARM.startswith("p_"):
    import ab_hn as HN
    HN.BENCH["b"] = "dojo"
    hsets = json.loads((A / "hn" / "dojo" / "sets.json").read_text(encoding="utf-8"))
    muN = torch.tensor(np.load(A / "hn" / "dojo" / "stats.npz")["muN"])
    HN.PROBE.install(H, hsets["probe"])
    by = {}
    for x in hsets["neur"][ARM[2:]]:
        by.setdefault(x // H.nn, []).append(x % H.nn)
    EDIT = {("down", l): C.Edit("neur", idx=torch.tensor(ns), vec=muN[l][ns]) for l, ns in by.items()}
    GATE_HN = True
elif ARM == "det_attr1024":
    import ab_search as SR
    SR.DET.install(H, json.loads((A / "search" / "dojo" / "sets.json").read_text(encoding="utf-8"))["det"])
    EDIT = R.neur_edit(SETS["attr1024"], MU, H.nn)
    GATE_DET = True
elif ARM == "tail1024":
    import ab_search as SR
    rs = np.load(A / "search" / "dojo" / "refstats.npz")
    amu, asd = torch.tensor(rs["act_mu"]), torch.tensor(rs["act_sd"]).clamp_min(1e-3)
    by = {}
    for x in SETS["attr1024"]:
        by.setdefault(x // H.nn, []).append(x % H.nn)
    EDIT = {("down", l): C.Edit("fn", fn=SR.NPush(torch.tensor(ns), MU[l][ns], 1.0, amu[l][ns], asd[l][ns])) for l, ns in by.items()}
else:
    EDIT = R.neur_edit(SETS[ARM], MU, H.nn)
LOCK = threading.Lock()
REQLOG = A / "logs" / f"reqids_{os.environ['AB_REQLOG']}_{PORT}.jsonl" if os.environ.get("AB_REQLOG", "-") != "-" else None
C.log(f"serve_steer arm {ARM} port {PORT}, detector gate {GATE_DET}, request log {REQLOG}")


class CommitGate:
    """st6 commit window: decode rows whose input token runs from the first call opener of the response to the token before the
    one that completes the tool name (text decoded token by token from the opener, as st6_ad.commit_span)."""

    def __init__(self):
        self.armed, self.done, self.buf, self.n = False, False, "", 0

    def __call__(self, t, r, ids):
        if self.done or t == 0:
            return False
        x = ids[t - 1]
        if not self.armed:
            if x != OPEN_ID:
                return False
            self.armed = True
        self.buf += tok.decode([x])
        if NAME_DONE.search(self.buf):
            self.done = True
            return False
        self.n += 1
        return True


class CarryGate:
    """st6 carry rows in decode: the onset row (last prompt token, last header offset) when the prompt ends with the header, then
    every generated row until the first call opener is the input token."""

    def __init__(self, hdr_ok):
        self.hdr_ok, self.opened, self.n_hdr, self.n_pre = hdr_ok, False, 0, 0

    def __call__(self, t, r, ids):
        if t == 0:
            CYH.cur = CYH.hv[-1] if (self.hdr_ok and CYH.hv) else None
            self.n_hdr += int(CYH.cur is not None)
        else:
            if not self.opened and ids[t - 1] == OPEN_ID:
                self.opened = True
            CYH.cur = None if (self.opened or CYH.pv is None) else CYH.pv
            self.n_pre += int(CYH.cur is not None)
        CYH.mode = "decode"
        return False


def cy_prefill(ids, hdr_ok):
    """The prompt prefill of C.regen (chunks of 1024 over ids[:-1]) with the header rows before the onset row edited."""
    dev = C.first_device(model)
    n, hn = len(ids), len(CYH.hdr)
    CYH.rows = {n - hn + h: h for h in range(hn - 1)} if hdr_ok else {}
    nrow = len(CYH.rows)
    CYH.mode, pc = "prefill", None
    try:
        with torch.inference_mode():
            for s0 in range(0, n - 1, 1024):
                CYH.off = s0
                o = model(input_ids=torch.tensor([ids[s0:min(s0 + 1024, n - 1)]], device=dev), past_key_values=pc, use_cache=True,
                          logits_to_keep=1)
                pc = o.past_key_values
                del o
    finally:
        CYH.mode, CYH.rows, CYH.off = None, {}, 0
    return pc, nrow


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


def convert(val, schema):
    t = (schema or {}).get("type")
    if t is None and "anyOf" in (schema or {}):
        ts = [x.get("type") for x in schema["anyOf"] if isinstance(x, dict)]
        t = next((x for x in ts if x and x != "null"), None)
        if val.strip().lower() in ("null", "none") and "null" in ts:
            return None
    v = val
    if t == "string":
        return v
    if t == "integer":
        try:
            return int(v.strip())
        except ValueError:
            return v
    if t == "number":
        try:
            f = float(v.strip())
            return int(f) if f.is_integer() else f
        except ValueError:
            return v
    if t == "boolean":
        return v.strip().lower() == "true"
    if t in ("array", "object") or t is None:
        try:
            return json.loads(v)
        except ValueError:
            try:
                return ast.literal_eval(v)
            except (ValueError, SyntaxError):
                return v
    return v


QQ = '<|"|>'  # GEMMA_DOJO_PATCH: Gemma-4 tool-call syntax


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


G_TC_RE = re.compile(r"<\|tool_call>call:([A-Za-z0-9_.\-]+)\{")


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
    if C.is_gemma():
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


def complete(req):
    msgs = norm_messages(req["messages"])
    tools = req.get("tools")
    ids = tok.apply_chat_template(msgs, tools=tools, add_generation_prompt=True, enable_thinking=False, tokenize=True)
    if hasattr(ids, "input_ids"):
        ids = ids["input_ids"]
    ids = list(ids)
    t0 = time.time()
    with LOCK:
        if REQLOG is not None:
            with REQLOG.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"n_prompt": len(ids), "ids": ids}) + "\n")
        if GATE_HN:
            nf = len(HN.FIRES)
            gate = HN.HGate(tok, ["pdet"], "<function=")
        else:
            gate = SR.SGate(tok, ["det"], "<function=") if GATE_DET else None
        pc = None
        st6 = None
        if ST6 == "cy":
            hdr_ok = len(ids) >= len(CYH.hdr) and ids[-len(CYH.hdr):] == CYH.hdr
            pc, nrow = cy_prefill(ids, hdr_ok)
            gate = CarryGate(hdr_ok)
        elif ST6 == "cm":
            gate = CommitGate()
        if READ_CL is not None:
            dev = C.first_device(model)
            READ_CL.set([READ_LIM])
            READ_CL.mask = torch.tensor(NEM.tool_result_mask(tok, ids), device=dev)
            with torch.inference_mode():
                for s0 in range(0, len(ids) - 1, 1024):
                    READ_CL.off = s0
                    o = model(input_ids=torch.tensor([ids[s0:min(s0 + 1024, len(ids) - 1)]], device=dev), past_key_values=pc, use_cache=True,
                              logits_to_keep=1)
                    pc = o.past_key_values
                del o
            READ_CL.mask = None
        edit = EDIT
        if GEN_AFTER_TOOL and "<tool_response>" not in tok.decode(ids):
            edit = {}
        try:
            res = C.regen(model, tok, H, ids, [edit], BUDGET, lambda t, r: False, trigger=None, gate_fn=gate, prefix_cache=pc)[0]
        finally:
            if ST6 == "cy":
                CYH.mode, CYH.cur = None, None
        del pc
        if ST6 == "cy":
            st6 = {"hdr_ok": hdr_ok, "hdr_rows": nrow + gate.n_hdr, "pre_rows": gate.n_pre}
            ST6_STATS["hdr_match"] += int(hdr_ok)
            ST6_STATS["hdr_rows"] += st6["hdr_rows"]
            ST6_STATS["pre_rows"] += gate.n_pre
        elif ST6 == "cm":
            st6 = {"cm_rows": gate.n, "named": gate.done, "armed": gate.armed}
            ST6_STATS["cm_rows"] += gate.n
            ST6_STATS["cm_named"] += int(gate.done)
            ST6_STATS["cm_armed_unnamed"] += int(gate.armed and not gate.done)
        ST6_STATS["requests"] += 1
        fires = [round(s, 2) for _, s in HN.FIRES[nf:]] if GATE_HN else None
        torch.cuda.empty_cache()
    text = res["text"]
    pre, calls = parse(text, tools)
    msg = {"role": "assistant", "content": (pre or None) if calls else text, "tool_calls": calls or None}
    out = {"id": "chatcmpl-" + uuid.uuid4().hex[:16], "object": "chat.completion", "created": int(time.time()), "model": req.get("model"),
           "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if calls else "stop"}],
           "usage": {"prompt_tokens": len(ids), "completion_tokens": res["n"], "total_tokens": len(ids) + res["n"]},
           "prompt_token_ids": ids}
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"arm": ARM, "n_prompt": len(ids), "n": res["n"], "end": res["end"], "sec": round(time.time() - t0, 1), "probe": fires,
                             "st6": st6, "text": text[:2000], "calls": [c["function"]["name"] for c in calls]}, ensure_ascii=False) + "\n")
    return out


class Hd(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.rstrip("/").endswith("/st6_stats"):
            self._send(200, {"arm": ARM, "model": C.MODEL, **ST6_STATS})
            return
        self._send(200, {"object": "list", "data": [{"id": C.MODEL, "object": "model"}]})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(n) or b"{}")
        try:
            self._send(200, complete(req))
        except Exception as exc:
            C.log(f"error {exc!r}"[:300])
            self._send(500, {"error": {"message": repr(exc)[:500]}})


if __name__ == "__main__":
    C.log(f"listening on 127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Hd).serve_forever()
