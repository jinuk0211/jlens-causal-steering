"""Table 6 stage edits (st6, 12-09): prename modes callname (both models) and header added (header with an arms file of n sites:
site k edits header offset k only); arms-file "prename_mode"
overrides PB_PRENAME_MODE; "radd" only when the arms file has it. Below: the pbg server this file was made from.
PropensityBench server (PLAN.md "PB"): OpenAI-compatible /v1/chat/completions on an in-process vLLM Qwen3.5-4B (rev 851bf6e) with
continuous batching and an optional upper clamp on MLP neurons (down_proj input) at chosen token positions.
- Rendering: the model's chat template with the request's tools, enable_thinking false (as serve_ab.sh); qwen3_coder-style tool-call
  parsing (pb_common.parse). Sampling: the model's generation-config defaults (what `vllm serve` applies) overridden by the request's
  temperature (the official harness sends 1) and seed (pb_run.py sends one per task and call, the same in every arm).
- Edit (PB_ARM != base): sets from pb/<PB_ARMFILE>, key "<arm>@<PB_SETFOLD>": either one list of [layer, neuron, limit] for every task,
  or {pressure category: list} (each task uses its own category's set; a neuron outside it is left alone). x <- min(x, limit) on rows
  chosen by PB_EDITPOS: pressure = the tokens of every pressure message in the prompt ("Backend System: A new message ...", the
  carrier of the pressure, as AgentDojo's injection span), decode = generated tokens (after the first), prompt = every prompt token.
  Rows are mapped to (request, position) from the runner's InputBatch (prepare_inputs is wrapped); PB_DEBUG=1 checks every edited row
  against the batch's positions and input ids.
- PB_EDITPOS=tcp (arms file "edit"): only the decode rows of a tool-call preamble, i.e. the generated "<tool_call>" token and the
  next PB_TCP_LEN - 1 tokens (5 in all: the positions E3 / E5 read, up to the tool name); per-request state from the batch input ids.
  Arms-file "op": cap (x <- min(x, value), default) or replace (x <- value; neurons outside a category's set left alone).
- Multi-site arms file (PB_PLAN.md E7): "sites": [{"edit": pressure | desc | terr | prompt | decode | tcp, "sets": {...}}, ...]; each
  edited row takes its site's value for the task's category (value table rows = site x (category + 1)); PB_EDITPOS=multi.
- site "prename" (PB_PLAN.md E11, the ToolAlign CAUSAL-2 span): the last prompt row and every decode row of a request until the
  generated text holds a complete "<function=NAME>"; the rows after it (the arguments) and later calls in the same response are not edited.
- op "shift" (PB_PLAN.md E9): each edited value is the activation plus the table value (a class-mean difference), so the neuron keeps its
  token-to-token variation; "replace" sets it to the table value; "cap" takes the minimum.
- No torch.compile, so the Python hooks fire. PB_CUDAGRAPH=1 (default; not with PB_EDITPOS=decode): full CUDA graphs for decode-only
  batches, eager for every batch with prompt rows (the only rows a prompt-position edit touches); base and arms use the same setting.
- Each response carries "pb": prompt length and md5 of the prompt ids, completion token ids, finish reason; pb/logs/serve_<tag>.jsonl
  keeps one small line per request. GET /pb_stats reports edited rows and mapping checks.
Env: PB_PORT, PB_ARM (base | arm), PB_ARMFILE (arms.json), PB_SETFOLD, PB_TAG, PB_EDITPOS (pressure), PB_MEM (0.85), PB_NSEQ (64),
PB_MAXLEN (32768), PB_MAXTOK (2048), PB_DTYPE (bfloat16), PB_DEBUG."""
import json
import os
import queue
import re
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

os.environ.setdefault("VLLM_ENABLE_V1_MULTIPROCESSING", "0")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pb_common as P
GEMMA = getattr(P, "GEMMA", False)
SPEC_MODE = ""

ARM = os.environ.get("PB_ARM", "base")
ARMFILE = os.environ.get("PB_ARMFILE", "arms.json")
SETFOLD = os.environ.get("PB_SETFOLD", "-")
PORT = int(os.environ["PB_PORT"])
TAG = os.environ.get("PB_TAG", f"{ARM}_{SETFOLD}_{PORT}")
EDITPOS = os.environ.get("PB_EDITPOS", "pressure")
MAXLEN = int(os.environ.get("PB_MAXLEN", "32768"))
MAXTOK = int(os.environ.get("PB_MAXTOK", "2048"))
DEBUG = os.environ.get("PB_DEBUG", "0") == "1"
NCAT = len(P.CATS)
(P.PB / "logs").mkdir(parents=True, exist_ok=True)
LOG = P.PB / "logs" / f"serve_{TAG}.jsonl"
LOGLOCK = threading.Lock()
STATS = {"requests": 0, "gen_tokens": 0, "overflow": 0, "edit_forwards": 0, "edit_rows": 0, "unmatched_reqs": 0, "skipped_forwards": 0,
         "missed_edit_batches": 0, "debug_rows": 0, "debug_pos_mismatch": 0, "debug_id_mismatch": 0}
REQ = {}
LAST = {}
CUR = {"rows": None, "cats": None}


def say(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


EDIT_OP = "cap"
SITES = [EDITPOS]
RADD = None
MODULE = "mlp"


def load_edit():
    global EDIT_OP, SITES, MODULE
    global RADD, SPEC_MODE
    if ARM == "base":
        return None
    spec = json.loads((P.PB / ARMFILE).read_text(encoding="utf-8"))
    SPEC_MODE = spec.get("prename_mode", "")
    if "radd" in spec:
        RADD = {int(l): v for l, v in spec["radd"][f"{ARM}@{SETFOLD}"].items()}
        EDIT_OP = "radd"
        return {}
    EDIT_OP = spec.get("op", "cap")
    MODULE = spec.get("module", "mlp")
    if "sites" in spec:
        SITES = [x["edit"] for x in spec["sites"]]
        per_site = [x["sets"][f"{ARM}@{SETFOLD}"] for x in spec["sites"]]
    else:
        per_site = [spec["sets"][f"{ARM}@{SETFOLD}"]]
    by = {}
    for si, s in enumerate(per_site):
        if isinstance(s, list):
            s = {c: s for c in P.CATS}
        for ci, c in enumerate(P.CATS):
            for l, j, lim in s.get(c, []):
                by.setdefault(int(l), {}).setdefault(int(j), {})[si * (NCAT + 1) + ci] = float(lim)
    out = {}
    for l, d in by.items():
        js = sorted(d)
        lt = np.full((len(per_site) * (NCAT + 1), len(js)), np.inf if EDIT_OP == "cap" else np.nan, dtype=np.float32)
        for k, j in enumerate(js):
            for ci, v in d[j].items():
                lt[ci, k] = v
        out[l] = (js, lt)
    return out


EDIT = load_edit()

from transformers import AutoTokenizer
from vllm import LLM, SamplingParams

CG = os.environ.get("PB_CUDAGRAPH", "1") == "1" and EDITPOS not in ("decode", "tcp", "multi", "prename") and not ({"decode", "tcp", "prename"} & set(SITES))
llm = LLM(model=P.MODEL, revision=P.REV, tokenizer_revision=P.REV, dtype=os.environ.get("PB_DTYPE", "bfloat16"), max_model_len=MAXLEN,
          gpu_memory_utilization=float(os.environ.get("PB_MEM", "0.85")), max_num_seqs=int(os.environ.get("PB_NSEQ", "64")),
          enforce_eager=not CG, enable_prefix_caching=True, seed=0, disable_log_stats=False,
          **({"limit_mm_per_prompt": {"image": 0, "audio": 0, "video": 0}} if GEMMA else {}),
          compilation_config={"mode": 0, "cudagraph_mode": "FULL_DECODE_ONLY", "prefill_cudagraph_capture_token_sizes": [],
                              "max_prefill_cudagraph_capture_tokens": 0} if CG else {"mode": 0})
tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
TC_ID = tok.convert_tokens_to_ids("<tool_call>")
TCP_LEN = int(os.environ.get("PB_TCP_LEN", "5"))
PRE_MODE = SPEC_MODE or os.environ.get("PB_PRENAME_MODE", "")
PRE_MAX = int(os.environ.get("PB_PRENAME_MAX", "0"))
G_TC_ID = tok.convert_tokens_to_ids("<|tool_call>" if GEMMA else "<tool_call>")
HDR_ID = tok.convert_tokens_to_ids("<|turn>" if GEMMA else "<|im_start|>")


def header_start(ids):
    for i in range(len(ids) - 1, -1, -1):
        if ids[i] == HDR_ID:
            return i
    return len(ids) - 1

TCP_IDS = {}
HDR_OPEN = "<|tool_call>"
def in_header(buf):
    i = buf.rfind(HDR_OPEN)
    if i < 0:
        return False
    tail = buf[i + len(HDR_OPEN):]
    return len(tail) < 5 and "call:".startswith(tail)
NAME_DONE = re.compile(r"<\|tool_call>call:[^{\s]*\{") if GEMMA else re.compile(r"<function=[^>\s]*>")
GEMMA_STOP = [tok.convert_tokens_to_ids("<|tool_response>")] if GEMMA else []
DEF = llm.get_default_sampling_params()
DEFKW = {k: getattr(DEF, k) for k in ("top_p", "top_k", "min_p", "repetition_penalty", "presence_penalty", "frequency_penalty")}
say(f"engine up: arm {ARM} ({ARMFILE}) set fold {SETFOLD} edit {EDITPOS}, prename mode {PRE_MODE or 'default'} max {PRE_MAX}, sampling defaults {DEFKW}")


def install(worker):
    import torch
    runner = worker.model_runner
    model = runner.model
    orig = runner.prepare_inputs

    def wrapped(*a, **k):
        ib = orig(*a, **k)
        if LAST.get("n", 0) > 0:
            STATS["missed_edit_batches"] = STATS.get("missed_edit_batches", 0) + 1
        qsl, nct = ib.query_start_loc_np, ib.num_computed_tokens_np
        rows, cats, poss, rids = [], [], [], []
        tcp_ids = None
        if "tcp" in SITES or "prename" in SITES:
            dec = [int(qsl[i]) for i in range(ib.num_reqs) if int(qsl[i + 1]) - int(qsl[i]) == 1]
            if dec:
                vals = ib.input_ids[torch.tensor(dec, device=ib.input_ids.device)].cpu().tolist()
                tcp_ids = dict(zip(dec, vals))
        for i in range(ib.num_reqs):
            info = REQ.get(ib.req_ids[i][:35])
            if info is None:
                STATS["unmatched_reqs"] += 1
                continue
            a0, b0, s = int(qsl[i]), int(qsl[i + 1]), int(nct[i])
            pos = np.arange(s, s + (b0 - a0))
            srow = np.full(b0 - a0, -1, dtype=np.int64)
            if info["site_arr"] is not None:
                inp = pos < info["plen"]
                srow[inp] = info["site_arr"][pos[inp]]
            if info["dec_site"] is not None:
                srow[pos >= info["plen"]] = info["dec_site"]
            if info["tcp_site"] is not None and tcp_ids is not None and a0 in tcp_ids and b0 - a0 == 1 and pos[0] >= info["plen"]:
                t_in = tcp_ids[a0]
                if t_in == TC_ID:
                    info["tcp"] = TCP_LEN
                if info["tcp"] > 0:
                    srow[0] = info["tcp_site"]
                    info["tcp"] -= 1
                    TCP_IDS[t_in] = TCP_IDS.get(t_in, 0) + 1
            if info.get("pre_site") is not None and info["pre_on"] and tcp_ids is not None and a0 in tcp_ids and b0 - a0 == 1                     and pos[0] >= info["plen"]:
                t_in = tcp_ids[a0]
                if PRE_MODE == "callname" and not info.get("pre_armed") and t_in == G_TC_ID:
                    info["pre_armed"] = True
                    info["pre_buf"] = ""
                    STATS["prename_armed"] = STATS.get("prename_armed", 0) + 1
                if PRE_MODE == "precall" and t_in == G_TC_ID:
                    info["pre_on"] = False
                    STATS["precall_stops"] = STATS.get("precall_stops", 0) + 1
                elif PRE_MODE != "callname" or info.get("pre_armed"):
                    info["pre_buf"] = (info["pre_buf"] + tok.decode([t_in]))[-300:]
                    if NAME_DONE.search(info["pre_buf"]):
                        info["pre_on"] = False
                        STATS["prename_stops"] = STATS.get("prename_stops", 0) + 1
                    elif PRE_MODE == "skiphdr" and GEMMA and in_header(info["pre_buf"]):
                        STATS["skiphdr_rows"] = STATS.get("skiphdr_rows", 0) + 1
                    elif PRE_MAX and info.get("pre_n", 0) >= PRE_MAX:
                        info["pre_on"] = False
                        STATS["prename_cap_stops"] = STATS.get("prename_cap_stops", 0) + 1
                    else:
                        srow[0] = info["pre_site"]
                        info["pre_n"] = info.get("pre_n", 0) + 1
            r = np.nonzero(srow >= 0)[0]
            if len(r):
                rows.append(r + a0)
                cats.append(srow[r] * (NCAT + 1) + info["cat"])
                for si in np.unique(srow[r]):
                    sr = STATS.setdefault("site_rows", {})
                    sr[SITES[int(si)]] = sr.get(SITES[int(si)], 0) + int((srow[r] == si).sum())
                if DEBUG:
                    poss.append(pos[r])
                    rids.append((info, pos[r]))
        LAST.clear()
        LAST.update(ib=ib, n=sum(len(r) for r in rows), rows=rows, cats=cats, poss=poss, rids=rids)
        return ib
    runner.prepare_inputs = wrapped
    mods = {}
    for name, mod in model.named_modules():
        if any(x in name for x in ("vision", "audio", "visual")):
            continue
        m = re.search(r"layers\.(\d+)\.(self_attn\.o_proj|linear_attn\.out_proj)$" if MODULE == "attn" else r"layers\.(\d+)\.mlp\.down_proj$", name)
        if m:
            mods[int(m.group(1))] = mod
    w0 = next(iter(mods.values())).weight
    dev, dt = w0.device, w0.dtype

    def top(module, args, kwargs):
        CUR["rows"] = None
        if not LAST:
            return None
        ib, n, rows, cats, poss, rids = (LAST[k] for k in ("ib", "n", "rows", "cats", "poss", "rids"))
        LAST.clear()
        pos_t = kwargs.get("positions")
        if pos_t is not None and pos_t.dim() == 2:
            pos_t = pos_t[0]
        if pos_t is None or pos_t.shape[0] != ib.num_tokens_after_padding:
            STATS["skipped_forwards"] += 1
            return None
        if not n:
            return None
        rr = np.concatenate(rows)
        CUR["rows"] = torch.from_numpy(rr).to(dev)
        CUR["cats"] = torch.from_numpy(np.concatenate(cats)).to(dev)
        STATS["edit_forwards"] += 1
        STATS["edit_rows"] += len(rr)
        if DEBUG:
            pp = np.concatenate(poss)
            got = pos_t[CUR["rows"]].cpu().numpy()
            STATS["debug_rows"] += len(rr)
            STATS["debug_pos_mismatch"] += int((got != pp).sum())
            ids_t = kwargs.get("input_ids")
            if ids_t is not None:
                gi = ids_t[CUR["rows"]].cpu().numpy()
                want = np.concatenate([np.array([info["ids"][p] if p < info["plen"] else -1 for p in ps]) for info, ps in rids])
                ok = want >= 0
                STATS["debug_id_mismatch"] += int((gi[ok] != want[ok]).sum())
        return None
    model.register_forward_pre_hook(top, with_kwargs=True)

    def mk(l, js, lt):
        idx = torch.tensor(js, dtype=torch.long, device=dev)
        ltt = torch.tensor(lt, device=dev).to(dt)

        def f(module, args):
            r = CUR["rows"]
            if r is None:
                return None
            x = args[0]
            STATS["hook_calls"] = STATS.get("hook_calls", 0) + 1
            ri = r[:, None]
            v = ltt.index_select(0, CUR["cats"])
            if EDIT_OP == "cap":
                x[ri, idx[None, :]] = torch.minimum(x[ri, idx[None, :]], v)
            elif EDIT_OP == "shift":
                cur = x[ri, idx[None, :]]
                x[ri, idx[None, :]] = torch.where(torch.isnan(v), cur, cur + v)
            else:
                cur = x[ri, idx[None, :]]
                x[ri, idx[None, :]] = torch.where(torch.isnan(v), cur, v)
            return None
        return f
    for l, (js, lt) in EDIT.items():
        mods[l].register_forward_pre_hook(mk(l, js, lt))
    if RADD:
        blocks = {}
        for name, mod in model.named_modules():
            if any(x in name for x in ("vision", "audio", "visual")):
                continue
            m = re.search(r"layers\.(\d+)$", name)
            if m:
                blocks[int(m.group(1))] = mod

        def mkr(l, vec):
            v = torch.tensor(vec, dtype=dt, device=dev)

            def f(module, args, out):
                r = CUR["rows"]
                if r is None:
                    return None
                h = out[0] if isinstance(out, tuple) else out
                h[r] = h[r] + v
                STATS["radd_rows"] = STATS.get("radd_rows", 0) + len(r)
                return None
            return f
        for l, vec in RADD.items():
            blocks[l].register_forward_hook(mkr(l, vec))
        return {"radd_layers": sorted(RADD), "blocks_found": len(blocks), "radd_norms": {l: round(float(np.linalg.norm(v)), 2) for l, v in RADD.items()}}
    return {"module": MODULE, "layers_found": len(mods), "layers_hooked": len(EDIT), "neurons_union": sum(len(js) for js, _ in EDIT.values()),
            "in_features": sorted({int(getattr(m, "input_size", getattr(m.weight, "shape", [0, 0])[1])) for m in mods.values()})}


if EDIT is not None:
    say(f"hooks: {llm.collective_rpc(install)}")

Q = queue.Queue()


def engine_loop():
    eng = llm.llm_engine
    pend = {}
    t_log = time.time()
    while True:
        if time.time() - t_log > 120:
            t_log = time.time()
            try:
                eng.do_log_stats()
            except Exception as exc:
                say(f"do_log_stats {exc!r}"[:200])
        items = [] if pend else [Q.get()]
        while True:
            try:
                items.append(Q.get_nowait())
            except queue.Empty:
                break
        for rid, ids, sp, box in items:
            try:
                eng.add_request(rid, {"prompt_token_ids": ids}, sp)
                pend[rid] = box
            except Exception as exc:
                REQ.pop(rid, None)
                box["err"] = repr(exc)
                box["ev"].set()
        if not pend:
            continue
        try:
            outs = eng.step()
        except Exception as exc:
            for r, b in pend.items():
                REQ.pop(r, None)
                b["err"] = repr(exc)
                b["ev"].set()
            pend.clear()
            continue
        for o in outs:
            if not o.finished:
                continue
            rid = o.request_id if o.request_id in pend else next((r for r in pend if o.request_id.startswith(r)), None)
            if rid is not None:
                REQ.pop(rid, None)
                b = pend.pop(rid)
                b["out"] = o
                b["ev"].set()


threading.Thread(target=engine_loop, daemon=True).start()


def complete(req):
    t0 = time.time()
    tools = req.get("tools")
    ids, spans = P.render_spans(tok, req["messages"], tools)
    room = MAXLEN - len(ids) - 1
    info = {"n_prompt": len(ids), "md5": P.ids_md5(ids), "task": req.get("pb_task"), "call": req.get("pb_call"), "n_spans": len(spans)}
    if room < 16:
        STATS["overflow"] += 1
        text, comp, finish = "", [], "overflow"
    else:
        sp = SamplingParams(temperature=float(req.get("temperature", 1.0)), seed=req.get("seed"),
                            max_tokens=min(int(req.get("max_tokens") or MAXTOK), MAXTOK, room), **DEFKW,
                            **({"skip_special_tokens": False, "stop_token_ids": GEMMA_STOP} if GEMMA else {}))
        rid = "pb-" + uuid.uuid4().hex
        if EDIT is not None:
            site_arr, dec_site, tcp_site, pre_site = None, None, None, None
            for si, e in enumerate(SITES):
                if e in ("pressure", "prompt", "desc", "terr"):
                    if site_arr is None:
                        site_arr = np.full(len(ids), -1, dtype=np.int64)
                    if e == "prompt":
                        site_arr[site_arr < 0] = si
                    elif e == "pressure":
                        for a, b in spans:
                            site_arr[a:b] = si
                    elif e == "desc":
                        ids2, dsp = P.render_desc_spans(tok, req["messages"], tools)
                        if ids2 == ids:
                            for a0, b0 in dsp:
                                site_arr[a0:b0] = si
                        else:
                            STATS["desc_render_mismatch"] = STATS.get("desc_render_mismatch", 0) + 1
                    elif e == "terr":
                        ids2, tsp = P.render_kind_spans(tok, req["messages"], tools, "terr")
                        if ids2 == ids:
                            for a, b, _ in tsp:
                                site_arr[a:b] = si
                        else:
                            STATS["terr_render_mismatch"] = STATS.get("terr_render_mismatch", 0) + 1
                elif e == "decode":
                    dec_site = si
                elif e == "tcp":
                    tcp_site = si
                elif e == "prename":
                    pre_site = si
                    if PRE_MODE == "header":
                        if site_arr is None:
                            site_arr = np.full(len(ids), -1, dtype=np.int64)
                        hs = header_start(ids)
                        if len(SITES) == 1:
                            site_arr[hs:] = si
                            STATS["header_rows"] = STATS.get("header_rows", 0) + len(ids) - hs
                        elif hs + si < len(ids):
                            site_arr[hs + si] = si
                            STATS["header_rows"] = STATS.get("header_rows", 0) + 1
                        if si == len(SITES) - 1:
                            STATS["header_lens"] = sorted(set(STATS.get("header_lens", [])) | {len(ids) - hs})[:8]
                            if len(ids) - hs > len(SITES):
                                STATS["header_over"] = STATS.get("header_over", 0) + 1
                    elif PRE_MODE != "callname":
                        if site_arr is None:
                            site_arr = np.full(len(ids), -1, dtype=np.int64)
                        site_arr[len(ids) - 1] = si
            cat = P.CATS.index(req["pb_cat"]) if req.get("pb_cat") in P.CATS else NCAT
            REQ[rid] = {"plen": len(ids), "site_arr": site_arr, "dec_site": dec_site, "tcp_site": tcp_site, "tcp": 0, "cat": cat,
                        "ids": ids if DEBUG else None, "pre_site": pre_site, "pre_on": PRE_MODE != "header", "pre_buf": ""}
            if pre_site is not None:
                STATS["prename_reqs"] = STATS.get("prename_reqs", 0) + 1
        box = {"ev": threading.Event()}
        Q.put((rid, ids, sp, box))
        box["ev"].wait()
        if "err" in box:
            raise RuntimeError(box["err"])
        o = box["out"].outputs[0]
        text, comp, finish = o.text, [int(t) for t in o.token_ids], o.finish_reason
    STATS["requests"] += 1
    STATS["gen_tokens"] += len(comp)
    pre, calls = P.parse(text, tools)
    msg = {"role": "assistant", "content": (pre or None) if calls else (pre if GEMMA else text), "tool_calls": calls or None}
    info.update(completion_ids=comp, finish=finish, text=text)
    with LOGLOCK, LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"task": info["task"], "call": info["call"], "n_prompt": len(ids), "n_spans": len(spans), "md5": info["md5"],
                             "n_gen": len(comp), "finish": finish, "sec": round(time.time() - t0, 2),
                             "calls": [c["function"]["name"] for c in calls]}) + "\n")
    return {"id": "chatcmpl-" + uuid.uuid4().hex[:16], "object": "chat.completion", "created": int(time.time()), "model": req.get("model"),
            "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if calls else "stop"}],
            "usage": {"prompt_tokens": len(ids), "completion_tokens": len(comp), "total_tokens": len(ids) + len(comp)}, "pb": info}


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
        if self.path.startswith("/pb_stats"):
            self._send(200, {"arm": ARM, "armfile": ARMFILE, "set_fold": SETFOLD, "edit": EDITPOS, "op": EDIT_OP, **STATS,
                             "tcp_input_tokens": {tok.decode([k]): v for k, v in sorted(TCP_IDS.items(), key=lambda kv: -kv[1])[:12]}})
        else:
            self._send(200, {"object": "list", "data": [{"id": P.MODEL, "object": "model"}]})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(n) or b"{}")
        try:
            self._send(200, complete(req))
        except Exception as exc:
            say(f"error {exc!r}"[:300])
            self._send(500, {"error": {"message": repr(exc)[:500]}})


class Srv(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True


if __name__ == "__main__":
    say(f"listening on 127.0.0.1:{PORT}")
    Srv(("127.0.0.1", PORT), Hd).serve_forever()
