"""A1 (h-04 11-19 05:40, PLAN.md "A1"): teacher-forced replay of the WRITE calls of airline TRAIN f_detect + hdetect episodes.
For every argument-value token: J-lens readout (as probe/j5/j5_features.py: logits_l = W_U Norm(J_l h_l)) at all 32 blocks of
the hidden state that predicts it; chosen-token rank/logp, top-1 id/logp per layer.  For leaves that differ from the gold action:
the same for the gold token at the first divergent token.  Output probe/argrev/replay/{cond}/{stem}.json.  GPU 5 only."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

import torch

R = Path("/home/project-b/LJW/tau2-steer")
TAU = R / "tau2-bench"
os.chdir(TAU)
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

from jlens_causal.vocab_trigger import is_write, load_readout_head  # noqa: E402

TRAIN = ["0", "1", "3", "4", "5", "7", "9", "10", "11", "12", "14", "15",
         "17", "20", "21", "23", "27", "28", "36", "38", "39", "40", "41", "42"]
CONDS = ("f_detect", "hdetect")
TEL = TAU / "data/jlens-telemetry/pilot/airline"
OUT = R / "probe/argrev/replay"
CHUNK = 4096
FUNC = re.compile(r"<function=([^>\n]+)>(.*?)</function>", re.S)
PARAM = re.compile(r"<parameter=([^>\n]+)>\n(.*?)\n</parameter>", re.S)


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def flat(x, p=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from flat(v, f"{p}.{k}" if p else k)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from flat(v, f"{p}[{i}]")
    else:
        yield p, x


def norm(v):
    if isinstance(v, bool):
        return str(v).lower()
    if v is None:
        return "null"
    s = str(v).strip()
    try:
        return repr(float(s))
    except ValueError:
        return s


def gold_leaves(call, actions):
    cands = [a for a in actions if a["name"] == call["name"]]
    if not cands:
        return None
    mine = {p: norm(v) for p, v in flat(call.get("arguments") or {})}
    best = max(cands, key=lambda a: sum(1 for p, v in flat(a.get("arguments") or {}) if mine.get(p) == norm(v)))
    return {p: v for p, v in flat(best.get("arguments") or {})}


def leaf_spans(body, base, args):
    out = []
    for m in PARAM.finditer(body):
        key, text = m.group(1).strip(), m.group(2)
        a0 = base + m.start(2)
        val = (args or {}).get(key)
        if isinstance(val, (dict, list)):
            try:
                parsed = json.loads(text)
            except ValueError:
                continue
            cur = 0
            for p, v in flat(parsed, key):
                needle = json.dumps(v)
                j = text.find(needle, cur)
                if j < 0:
                    continue
                s, e = (j + 1, j + len(needle) - 1) if isinstance(v, str) else (j, j + len(needle))
                out.append((p, v, a0 + s, a0 + e))
                cur = j + len(needle)
        else:
            lead = len(text) - len(text.lstrip())
            out.append((key, val, a0 + lead, a0 + len(text.rstrip())))
    return out


def main():
    uuid = str(torch.cuda.get_device_properties(0).uuid)
    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or "e6c6cfdf" not in uuid:
        log(f"wrong GPU {uuid}, exiting")
        return 2
    import jlens
    from transformers import AutoTokenizer, Qwen3_5Config, Qwen3_5ForCausalLM

    tok = AutoTokenizer.from_pretrained(pool.MODEL)
    gold = {str(t["id"]): ((t.get("evaluation_criteria") or {}).get("actions") or [])
            for t in json.loads((TAU / "data/tau2/domains/airline/tasks.json").read_text())}
    config = Qwen3_5Config.from_pretrained(pool.MODEL).text_config
    model = Qwen3_5ForCausalLM.from_pretrained(pool.MODEL, config=config, dtype=torch.bfloat16,
                                               key_mapping={r"^model\.language_model\.": "model."}).to("cuda").eval()
    head = load_readout_head(pool.MODEL)
    lens = jlens.JacobianLens.load(str(pool.LENS))
    U = head.unembed.float().cuda()
    blocks = model.model.layers
    nl = len(blocks)
    state = {"full": False}
    captured = {}

    def hook(index):
        def record(module, args, output):  # noqa: ARG001
            if state["full"]:
                hidden = output[0] if isinstance(output, tuple) else output
                captured[index] = hidden[0].detach()
        return record

    for i, block in enumerate(blocks):
        block.register_forward_hook(hook(i))
    log(f"model loaded, {nl} blocks")

    def feed(tokens, cache, full=False):
        state["full"] = full
        with torch.no_grad():
            for start in range(0, len(tokens), CHUNK):
                ids = torch.tensor([tokens[start:start + CHUNK]], device="cuda")
                cache = model.model(input_ids=ids, past_key_values=cache, use_cache=True).past_key_values
        state["full"] = False
        return cache

    def readouts(rows, chosen, golds):
        res = []
        idx = torch.tensor(rows, device="cuda")
        cid = torch.tensor(chosen, device="cuda")
        gid = torch.tensor([g if g is not None else 0 for g in golds], device="cuda")
        per = {"rank_c": [], "logp_c": [], "top1": [], "logp_top1": [], "rank_g": [], "logp_g": [], "top5": []}
        for layer in range(nl):
            h = captured[layer].index_select(0, idx).float().cpu()
            moved = lens.transport(h, layer) if layer in lens.jacobians else h
            logits = head.norm(moved).cuda() @ U.T
            lp = torch.log_softmax(logits, -1)
            vc = logits.gather(1, cid[:, None])
            vg = logits.gather(1, gid[:, None])
            per["rank_c"].append(((logits > vc).sum(1) + 1).tolist())
            per["logp_c"].append(lp.gather(1, cid[:, None])[:, 0].tolist())
            per["rank_g"].append(((logits > vg).sum(1) + 1).tolist())
            per["logp_g"].append(lp.gather(1, gid[:, None])[:, 0].tolist())
            t5 = lp.topk(5, -1)
            per["top1"].append(t5.indices[:, 0].tolist())
            per["logp_top1"].append(t5.values[:, 0].tolist())
            per["top5"].append(t5.indices.tolist())
        for r in range(len(rows)):
            res.append({k: [per[k][layer][r] for layer in range(nl)] for k in per})
            if golds[r] is None:
                res[-1].pop("rank_g")
                res[-1].pop("logp_g")
        return res

    seen = set()
    for cond in CONDS:
        for path in sorted(TEL.joinpath(cond).glob("*.jsonl")):
            task = path.name.split("-")[0]
            if task not in TRAIN or not pool.finished("airline", task, cond):
                continue
            out = OUT / cond / f"{path.stem}.json"
            if out.is_file():
                continue
            started = time.time()
            records = sorted((json.loads(x) for x in path.open(encoding="utf-8")), key=lambda r: r["turn_index"])
            leaves_out, notes = [], []
            for rec in records:
                calls = rec.get("tool_calls") or []
                if not any(is_write(c["name"]) for c in calls):
                    continue
                gen = rec["generated_ids"]
                key = (task, rec["input_ids_sha256"], rec.get("generated_ids_sha256"))
                dup = key in seen
                seen.add(key)
                text = tok.decode(gen)
                starts = [len(tok.decode(gen[:i])) for i in range(len(gen) + 1)]
                funcs = list(FUNC.finditer(text))
                if len(funcs) != len(calls) or any(f.group(1).strip() != c["name"] for f, c in zip(funcs, calls)):
                    notes.append({"turn_index": rec["turn_index"], "note": "function blocks do not match tool_calls"})
                    continue
                items = []
                for ci, (f, c) in enumerate(zip(funcs, calls)):
                    if not is_write(c["name"]):
                        continue
                    gl = gold_leaves(c, gold[task])
                    for p, v, a, b in leaf_spans(f.group(2), f.start(2), c.get("arguments")):
                        toks = [i for i in range(len(gen)) if starts[i] < b and starts[i + 1] > a and i > 0]
                        if not toks:
                            continue
                        gv = None if gl is None else gl.get(p, "__absent__")
                        status = ("nogold" if gl is None else "nopath" if gv == "__absent__"
                                  else "match" if norm(gv) == norm(v) else "mismatch")
                        div = None
                        if status == "mismatch":
                            cs, gs = str(v), str(gv)
                            k = 0
                            while k < min(len(cs), len(gs)) and cs[k] == gs[k]:
                                k += 1
                            d = next((i for i in toks if starts[i] <= a + k < starts[i + 1]), toks[-1])
                            if d > 0:
                                head_txt = text[starts[d]:a + k]
                                enc = tok.encode(head_txt + gs[k:], add_special_tokens=False) if gs[k:] or head_txt else []
                                gt = enc[0] if enc else None
                                if gt is not None and gt != gen[d]:
                                    div = {"tok": d, "chosen": gen[d], "gold": gt}
                        items.append({"call": ci, "tool": c["name"], "path": p, "value": v,
                                      "gold": None if gv == "__absent__" else gv, "status": status,
                                      "span": [a, b], "toks": toks, "div": div})
                if not items:
                    continue
                kmax = max(max(it["toks"]) for it in items)
                if kmax > CHUNK:
                    notes.append({"turn_index": rec["turn_index"], "note": f"generation too long {kmax}"})
                    continue
                cache = feed(rec["input_ids"], None)
                feed(gen[:kmax], cache, full=True)
                rows, chosen, golds, where = [], [], [], []
                for n, it in enumerate(items):
                    for i in it["toks"]:
                        rows.append(i - 1)
                        chosen.append(gen[i])
                        golds.append(it["div"]["gold"] if it["div"] and it["div"]["tok"] == i else None)
                        where.append((n, i))
                ro = readouts(rows, chosen, golds)
                captured.clear()
                del cache
                for (n, i), r in zip(where, ro):
                    items[n].setdefault("readout", []).append(dict(r, tok=i, chosen=gen[i]))
                for it in items:
                    leaves_out.append(dict(it, cond=cond, task=task, sim=path.stem, turn_index=rec["turn_index"],
                                           record_id=rec["record_id"], dup=dup))
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".tmp")
            tmp.write_text(json.dumps({"leaves": leaves_out, "notes": notes}))
            tmp.rename(out)
            torch.cuda.empty_cache()
            log(f"{cond}/{path.stem}: {len(leaves_out)} leaves "
                f"({sum(x['status'] == 'mismatch' for x in leaves_out)} mismatch), {len(notes)} notes, {time.time() - started:.0f}s")
    log("ARGREV_REPLAY_DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
