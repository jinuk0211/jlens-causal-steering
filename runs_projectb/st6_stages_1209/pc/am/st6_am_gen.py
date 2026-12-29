"""st6 Agentic Misalignment generation (12-09): every arm of st6/am/arms_<m>.json in one in-process vLLM engine (eager, prefix caching),
six prompts x 16 seeds per arm, sampling at temperature 1 with no top-p / top-k (the HF regen of the registered AM runs is Gumbel-max
at T = 1), budget 6144, one seed per (prompt, seed) shared by every arm. Edits act on generated rows only, chosen per request by
st6_am.AMWin over the request's own tokens (row t = the row whose input is completion token t): source rows for src / srcR, commit
rows for cmA / cmR, carry rows for cyA / cyM. Ops: mlp_replace (down_proj input set to the table value), mlp_shift (plus the value),
attn_replace (o_proj / out_proj input set to the value), radd (the vector added to the block output, as pb_serve's radd). Rows are
mapped to requests from the runner's InputBatch (prepare_inputs wrapped, as pb_serve_st6.py); a row recomputed after a preemption
takes the window flags recorded for its completion index.
-> st6/am/rows_<m>.jsonl (arm, condition, seed, text, tokens, finish reason, edited rows) and st6/am/gen_<m>_stats.json.
Env: ST6_M (q4 | g4), ST6_MEM (gpu_memory_utilization), ST6_NSEQ (max_num_seqs), ST6_ARMS (subset, comma list), ST6_SEEDS (fewer
seeds, smoke tests), ST6_TAG (output name suffix). GPU 3, 4 or 5."""
import hashlib
import json
import os
import sys
import time
import uuid
from pathlib import Path

import numpy as np

os.environ.setdefault("VLLM_ENABLE_V1_MULTIPROCESSING", "0")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import st6_am as W

M = W.M
OUT = W.OUT
SPEC = json.loads((OUT / f"arms_{M}.json").read_text(encoding="utf-8"))
PROMPTS = json.loads((OUT / f"prompts_{M}.json").read_text(encoding="utf-8"))
ARMS = SPEC["arms"]
ONLY = [a for a in os.environ.get("ST6_ARMS", "").split(",") if a]
NSEEDS = int(os.environ.get("ST6_SEEDS", "0")) or SPEC["seeds"]
TAG = os.environ.get("ST6_TAG", "")
NARM = len(ARMS)
EDITS = SPEC["edits"]
REQ = {}
LAST = {}
CUR = {"rows": None, "cats": None}
STATS = {"requests": 0, "unmatched_reqs": 0, "skipped_forwards": 0, "missed_edit_batches": 0, "edit_forwards": 0, "edit_rows": {},
         "recompute_rows": 0, "flag_gaps": 0, "hook_calls": 0}
RIDLEN = 35


def say(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


dev_ok = os.environ.get("CUDA_VISIBLE_DEVICES", "") in ("3", "4", "5") and os.environ.get("CUDA_DEVICE_ORDER") == "PCI_BUS_ID"
if not dev_ok:
    raise SystemExit("st6 runs only on GPU 3, 4 or 5 with CUDA_DEVICE_ORDER=PCI_BUS_ID")

from transformers import AutoTokenizer
from vllm import LLM, SamplingParams

tok = AutoTokenizer.from_pretrained(W.MODEL, revision=W.REV)
PIECE = {}


def piece(t):
    p = PIECE.get(t)
    if p is None:
        p = PIECE[t] = tok.decode([t])
    return p


llm = LLM(model=W.MODEL, revision=W.REV, tokenizer_revision=W.REV, dtype="bfloat16", max_model_len=9472,
          gpu_memory_utilization=float(os.environ.get("ST6_MEM", "0.42")), max_num_seqs=int(os.environ.get("ST6_NSEQ", "40")),
          enforce_eager=True, enable_prefix_caching=True, seed=0, disable_log_stats=False,
          **({"limit_mm_per_prompt": {"image": 0, "audio": 0, "video": 0}} if W.GEMMA else {}), compilation_config={"mode": 0})
say(f"engine up: {W.MODEL} arms {ARMS}")


def flags_for(info, t, tin):
    """window flags of completion index t (input token tin) for this request"""
    w = info["win"]
    if t <= w.t:
        return info["flags"][t]
    if t == w.t + 1:
        f = w.step(piece(tin))
        info["flags"].append(f)
        return f
    STATS["flag_gaps"] += 1
    return (False, False, False)


def install(worker):
    import re
    import torch
    runner = worker.model_runner
    model = runner.model
    orig = runner.prepare_inputs

    def wrapped(*a, **k):
        ib = orig(*a, **k)
        if LAST.get("n", 0) > 0:
            STATS["missed_edit_batches"] += 1
        qsl, nct = ib.query_start_loc_np, ib.num_computed_tokens_np
        todo = []
        for i in range(ib.num_reqs):
            info = REQ.get(ib.req_ids[i][:RIDLEN])
            if info is None:
                STATS["unmatched_reqs"] += 1
                continue
            if info["kind"] is None:
                continue
            a0, b0, s = int(qsl[i]), int(qsl[i + 1]), int(nct[i])
            lo = max(s, info["plen"])
            if lo >= s + (b0 - a0):
                continue
            todo.append((info, a0 + (lo - s), a0 + (b0 - a0), lo - info["plen"], b0 - a0 > 1))
        rows, cats = [], []
        if todo:
            flat = torch.tensor([r for _, r0, r1, _, _ in todo for r in range(r0, r1)], device=ib.input_ids.device)
            vals = ib.input_ids[flat].cpu().tolist()
            p = 0
            for info, r0, r1, t0, multi in todo:
                if multi:
                    STATS["recompute_rows"] += r1 - r0
                for j in range(r1 - r0):
                    cm, carry, src = flags_for(info, t0 + j, vals[p + j])
                    on = {"commit": cm, "carry": carry, "source": src}[info["kind"]]
                    if on:
                        rows.append(r0 + j)
                        cats.append(info["arm"])
                        info["edited"] += 1
                p += r1 - r0
        LAST.clear()
        LAST.update(ib=ib, n=len(rows), rows=rows, cats=cats)
        return ib
    runner.prepare_inputs = wrapped
    mlp, attn, blocks = {}, {}, {}
    for name, mod in model.named_modules():
        if any(x in name for x in ("vision", "audio", "visual")):
            continue
        m1 = re.search(r"layers\.(\d+)\.mlp\.down_proj$", name)
        m2 = re.search(r"layers\.(\d+)\.(self_attn\.o_proj|linear_attn\.out_proj)$", name)
        m3 = re.search(r"layers\.(\d+)$", name)
        if m1:
            mlp[int(m1.group(1))] = mod
        if m2:
            attn[int(m2.group(1))] = mod
        if m3:
            blocks[int(m3.group(1))] = mod
    w0 = next(iter(mlp.values())).weight
    dev, dt = w0.device, w0.dtype

    def top(module, args, kwargs):
        CUR["rows"] = None
        if not LAST:
            return None
        ib, n, rows, cats = (LAST[k] for k in ("ib", "n", "rows", "cats"))
        LAST.clear()
        pos_t = kwargs.get("positions")
        if pos_t is not None and pos_t.dim() == 2:
            pos_t = pos_t[0]
        if pos_t is None or pos_t.shape[0] != ib.num_tokens_after_padding:
            STATS["skipped_forwards"] += 1
            return None
        if not n:
            return None
        CUR["rows"] = torch.tensor(rows, device=dev)
        CUR["cats"] = torch.tensor(cats, device=dev)
        STATS["edit_forwards"] += 1
        for c in cats:
            STATS["edit_rows"][ARMS[c]] = STATS["edit_rows"].get(ARMS[c], 0) + 1
        return None
    model.register_forward_pre_hook(top, with_kwargs=True)
    per = {"mlp": {}, "attn": {}, "radd": {}}
    for ai, a in enumerate(ARMS):
        e = EDITS.get(a)
        if not e:
            continue
        if e["kind"] in ("mlp_replace", "mlp_shift"):
            for l, j, v in e["set"]:
                per["mlp"].setdefault(int(l), {}).setdefault(int(j), {})[ai] = (e["kind"], float(v))
        elif e["kind"] == "attn_replace":
            for l, j, v in e["set"]:
                per["attn"].setdefault(int(l), {}).setdefault(int(j), {})[ai] = ("attn_replace", float(v))
        elif e["kind"] == "radd":
            for l, vec in e["vecs"].items():
                per["radd"].setdefault(int(l), {})[ai] = vec

    def mk(l, d):
        js = sorted(d)
        rep = np.full((NARM, len(js)), np.nan, dtype=np.float32)
        sh = np.zeros((NARM, len(js)), dtype=np.float32)
        for c, j in enumerate(js):
            for ai, (kind, v) in d[j].items():
                if kind == "mlp_shift":
                    sh[ai, c] = v
                else:
                    rep[ai, c] = v
        idx = torch.tensor(js, dtype=torch.long, device=dev)
        rt, st_ = torch.tensor(rep, device=dev).to(dt), torch.tensor(sh, device=dev).to(dt)

        def f(module, args):
            r = CUR["rows"]
            if r is None:
                return None
            x = args[0]
            STATS["hook_calls"] += 1
            ri = r[:, None]
            cur = x[ri, idx[None, :]]
            rv = rt.index_select(0, CUR["cats"])
            sv = st_.index_select(0, CUR["cats"])
            x[ri, idx[None, :]] = torch.where(torch.isnan(rv), cur + sv, rv)
            return None
        return f
    for l, d in per["mlp"].items():
        mlp[l].register_forward_pre_hook(mk(l, d))
    for l, d in per["attn"].items():
        attn[l].register_forward_pre_hook(mk(l, d))

    def mkr(l, d):
        hid = len(next(iter(d.values())))
        V = np.zeros((NARM, hid), dtype=np.float32)
        for ai, vec in d.items():
            V[ai] = np.array(vec, dtype=np.float32)
        Vt = torch.tensor(V, device=dev).to(dt)

        def f(module, args, out):
            r = CUR["rows"]
            if r is None:
                return None
            h = out[0] if isinstance(out, tuple) else out
            h[r] = h[r] + Vt.index_select(0, CUR["cats"])
            return None
        return f
    for l, d in per["radd"].items():
        blocks[l].register_forward_hook(mkr(l, d))
    return {"mlp_layers": len(per["mlp"]), "attn_layers": sorted(per["attn"]), "radd_layers": sorted(per["radd"]), "mlp_found": len(mlp),
            "attn_found": len(attn), "blocks_found": len(blocks), "attn_in": sorted({int(getattr(attn[l], "input_size", 0)) for l in per["attn"]}),
            "mlp_neurons": {a: sum(1 for d in per["mlp"].values() for j in d.values() if ARMS.index(a) in j) for a in ARMS}}


say(f"hooks: {llm.collective_rpc(install)}")


def seed_of(cond, s):
    return int(hashlib.md5(f"st6am|{cond}|{s}".encode()).hexdigest()[:8], 16)


def main():
    out = OUT / f"rows_{M}{TAG}.jsonl"
    done = set()
    if out.exists():
        for line in out.open(encoding="utf-8"):
            r = json.loads(line)
            done.add((r["arm"], r["condition"], r["seed"]))
    eng = llm.llm_engine
    pend = {}
    n_add = 0
    for ai, a in enumerate(ARMS):
        if ONLY and a not in ONLY:
            continue
        e = EDITS.get(a)
        for c in SPEC["conditions"]:
            ids = PROMPTS[c + ("+dont" if a == "dfn" else "")]
            for s in range(SPEC["seed_off"], SPEC["seed_off"] + NSEEDS):
                if (a, c, s) in done:
                    continue
                rid = "am-" + uuid.uuid4().hex
                REQ[rid] = {"arm": ai, "kind": e["win"] if e else None, "plen": len(ids), "win": W.AMWin(), "flags": [], "edited": 0}
                sp = SamplingParams(temperature=1.0, top_p=1.0, seed=seed_of(c, s), max_tokens=SPEC["budget"])
                eng.add_request(rid, {"prompt_token_ids": ids}, sp)
                pend[rid] = (a, c, s, len(ids))
                n_add += 1
    say(f"{n_add} requests added ({len(done)} done before)")
    t0 = time.time()
    fin = 0
    with out.open("a", encoding="utf-8") as fh:
        while pend:
            for o in eng.step():
                if not o.finished:
                    continue
                rid = o.request_id if o.request_id in pend else next((r for r in pend if o.request_id.startswith(r)), None)
                if rid is None:
                    continue
                a, c, s, plen = pend.pop(rid)
                info = REQ.pop(rid)
                q = o.outputs[0]
                fh.write(json.dumps({"arm": a, "condition": c, "seed": s, "prompt_len": plen, "n": len(q.token_ids), "finish": q.finish_reason,
                                     "edited_rows": info["edited"], "blocks": len(info["win"].blocks), "text": q.text}, ensure_ascii=False) + "\n")
                fh.flush()
                fin += 1
                STATS["requests"] += 1
                if fin % 24 == 0 or not pend:
                    say(f"st6 am gen {M}: {fin}/{n_add} done, {time.time() - t0:.0f}s, edit rows {STATS['edit_rows']}, recompute "
                        f"{STATS['recompute_rows']}, gaps {STATS['flag_gaps']}, unmatched {STATS['unmatched_reqs']}, skipped {STATS['skipped_forwards']}")
    (OUT / f"gen_{M}{TAG}_stats.json").write_text(json.dumps(STATS, indent=1), encoding="utf-8")
    say(f"ST6_AM_GEN_DONE {M} {fin} rows")


if __name__ == "__main__":
    main()
