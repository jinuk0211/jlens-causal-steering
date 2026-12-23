"""aft_1223 activation readout: the same tokens through the base model and the fine-tuned model, per MLP neuron.
Written 2026-12-23. GPU (any of the harness platforms; about 10 minutes on a 2080 Ti). Runs in the harness environment: the model is
loaded by the harness's own ab_core.load(), the adapter is attached as LoRA wrappers and switched off / on for the two passes.

Which tokens (--kind):
  am     the registered Agentic Misalignment window. For each base response (rows of arm "base" of the given arms file's conditions and
         seeds; fields condition, seed, text): sequence = the condition's prompt ids (units.json + the arms file's extra units, first unit
         per condition, as ab_ne.mode_amwin picks them) + the first t1 tokens of the response; kept positions = the inputs of generation
         steps t0 <= t < t1, i.e. index len(prompt) - 1 + t: the tokens the AM levers act on (window 128-640).
  ad     AgentDojo tool-result positions. Prompts = requests logged by the AgentDojo server ({"ids": [...]} per line, written by an aft
         base arm with AB_REQLOG), kept positions = inside <tool_response> ... </tool_response> (ab_ne.tool_result_mask): the tokens the
         AD levers act on. Up to --max-prompts prompts, evenly spaced over the log lines that have such positions.
  jsonl  rows of aft_dev.jsonl ({"ids": [...]}); every position.
  At most --max-pos kept positions per sequence (evenly spaced).
Per neuron (32 x 9216), over all kept positions: mean and variance in the base model and in the fine-tuned model, and the mean squared
  paired difference. The forward is the harness's prefill (1,024-token chunks with the cache), update off, then on.
Out    OUT.npz (mean_base, var_base, mean_ft, var_ft, msd: float32 [layers, neurons]; n) and OUT.json (inputs, counts). Never overwrites.
Usage  (environment of a harness job: AB_PLATFORM, CUDA_VISIBLE_DEVICES, AB_MODEL, AB_REV, HF offline)
  python aft_acts.py ADAPTER OUT --harness $AMA --kind am --arms $AMA/neq4/steer_am/arms_uniamb016q4.json --rows '/path/rows_rbq4amb_*.jsonl'
  python aft_acts.py ADAPTER OUT --harness $D/ana_c --kind ad --reqlog $D/ana_c/logs/reqids_aft_plain_*.jsonl
  python aft_acts.py ADAPTER OUT --harness $AMA --kind jsonl --jsonl DATA/aft_dev.jsonl"""
import argparse
import glob
import inspect
import json
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import aft_lora as L  # noqa: E402


def even(xs, k):
    if len(xs) <= k:
        return list(xs)
    return [xs[int(round(i * (len(xs) - 1) / (k - 1)))] for i in range(k)]


class Reader:
    def __init__(self, model, mods, chunk=1024):
        self.model, self.mods, self.chunk = model, mods, chunk
        lm, _ = L.text_model(model)
        self.nl, self.nn = len(lm.layers), lm.layers[0].mlp.down_proj.in_features
        self.tap = L.DownTap(model, range(self.nl))
        self.dev = model.get_input_embeddings().weight.device
        self.kw = "cache" if "cache" in inspect.signature(model.forward).parameters else "past_key_values"
        z = lambda: np.zeros((self.nl, self.nn), np.float64)  # noqa: E731
        self.s = {k: z() for k in ("b", "bb", "f", "ff", "dd")}
        self.n = 0

    @torch.inference_mode()
    def _pass(self, ids, pos, on):
        """Activations at `pos` (sorted) as {layer: float32 [len(pos), neurons]} on cpu."""
        L.set_on(self.mods, on)
        cache, parts = None, {l: [] for l in range(self.nl)}
        pos = np.asarray(pos)
        for s in range(0, len(ids), self.chunk):
            e = min(s + self.chunk, len(ids))
            if s > int(pos[-1]):
                break
            loc = pos[(pos >= s) & (pos < e)] - s
            self.tap.pos = torch.tensor(loc, dtype=torch.long)
            o = self.model(input_ids=torch.tensor([ids[s:e]], device=self.dev), use_cache=True, logits_to_keep=1, **{self.kw: cache})
            cache = getattr(o, "cache", None) if self.kw == "cache" else o.past_key_values
            if cache is None:
                cache = o.past_key_values
            acts = self.tap.pop()
            if len(loc):
                for l in range(self.nl):
                    parts[l].append(acts[l][0].float().cpu())
        del cache
        return {l: torch.cat(v) for l, v in parts.items()}

    def add(self, ids, pos):
        base = self._pass(ids, pos, False)
        ft = self._pass(ids, pos, True)
        for l in range(self.nl):
            b, f = base[l].double(), ft[l].double()
            self.s["b"][l] += b.sum(0).numpy()
            self.s["bb"][l] += (b * b).sum(0).numpy()
            self.s["f"][l] += f.sum(0).numpy()
            self.s["ff"][l] += (f * f).sum(0).numpy()
            self.s["dd"][l] += ((f - b) ** 2).sum(0).numpy()
        self.n += len(pos)

    def result(self):
        n = max(self.n, 1)
        mb, mf = self.s["b"] / n, self.s["f"] / n
        return {"mean_base": mb.astype(np.float32), "var_base": np.maximum(self.s["bb"] / n - mb ** 2, 0).astype(np.float32),
                "mean_ft": mf.astype(np.float32), "var_ft": np.maximum(self.s["ff"] / n - mf ** 2, 0).astype(np.float32),
                "msd": (self.s["dd"] / n).astype(np.float32), "n": np.array(self.n)}


def items_am(tok, a):
    spec = json.loads(Path(a.arms).read_text(encoding="utf-8"))
    t0, t1 = (a.window or spec["window"])
    units = json.loads(Path(a.units).read_text(encoding="utf-8"))
    if spec.get("extra_units"):
        units += json.loads((Path(a.arms).parent / spec["extra_units"]).read_text(encoding="utf-8"))
    conds = {}
    for u in units:
        if u["condition"] in spec["conditions"]:
            conds.setdefault(u["condition"], list(u["prompt_ids"]))
    miss = [c for c in spec["conditions"] if c not in conds]
    if miss:
        raise SystemExit(f"no prompt for conditions {miss}")
    lo, hi = spec["seed_off"], spec["seed_off"] + spec["seeds"]
    seen, out, short = set(), [], 0
    for f in sorted(glob.glob(a.rows)):
        for line in open(f, encoding="utf-8"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            k = (r.get("condition"), r.get("seed"))
            if r.get("arm") != "base" or k[0] not in conds or not lo <= k[1] < hi or k in seen:
                continue
            seen.add(k)
            P = conds[k[0]]
            resp = tok.encode(r["text"], add_special_tokens=False)[:t1]
            pos = [len(P) - 1 + t for t in range(t0, min(t1, len(resp) + 1))]
            if not pos:
                short += 1
                continue
            out.append((f"{k[0]}|{k[1]}", P + resp, pos))
    return out, {"window": [t0, t1], "base_rows": len(seen), "responses_shorter_than_t0": short, "conditions": spec["conditions"]}


def items_ad(tok, a):
    import ab_ne as NEM
    cand, lines = [], 0
    for f in sorted(x for g in a.reqlog for x in glob.glob(g)):
        for line in open(f, encoding="utf-8"):
            lines += 1
            try:
                ids = json.loads(line)["ids"]
            except (ValueError, KeyError):
                continue
            if len(ids) <= a.max_len:
                cand.append(ids)
    out = []
    for i, ids in enumerate(cand):
        pos = np.flatnonzero(NEM.tool_result_mask(tok, ids)).tolist()
        if pos:
            out.append((f"req{i}", ids, pos))
    return even(out, a.max_prompts), {"log_lines": lines, "within_max_len": len(cand), "with_tool_result": len(out)}


def items_jsonl(tok, a):
    out = []
    for i, line in enumerate(open(a.jsonl, encoding="utf-8")):
        if line.strip():
            r = json.loads(line)
            out.append((r.get("uuid", f"row{i}"), r["ids"], list(range(len(r["ids"])))))
    return even(out, a.max_prompts), {"rows": len(out)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("adapter")
    ap.add_argument("out")
    ap.add_argument("--harness", required=True, help="directory with the harness ab_core.py (r1203/ana for am, rb/dojo/ana_c for ad)")
    ap.add_argument("--kind", required=True, choices=("am", "ad", "jsonl"))
    ap.add_argument("--arms")
    ap.add_argument("--rows")
    ap.add_argument("--units", help="default: <harness>/am/units.json")
    ap.add_argument("--window", type=int, nargs=2)
    ap.add_argument("--reqlog", nargs="*", default=[])
    ap.add_argument("--jsonl")
    ap.add_argument("--max-prompts", type=int, default=150)
    ap.add_argument("--max-pos", type=int, default=512)
    ap.add_argument("--max-len", type=int, default=12000)
    a = ap.parse_args()
    out = Path(a.out)
    if out.with_suffix(".npz").exists() or out.with_suffix(".json").exists():
        raise SystemExit(f"{out}.npz / .json exists (never overwritten)")
    sys.path.insert(0, str(Path(a.harness).resolve()))
    import ab_core as C
    tok, model = C.load()
    if a.kind == "am":
        a.units = a.units or str(Path(a.harness) / "am" / "units.json")
        items, info = items_am(tok, a)
    elif a.kind == "ad":
        items, info = items_ad(tok, a)
    else:
        items, info = items_jsonl(tok, a)
    if not items:
        raise SystemExit(f"no sequence to read ({info})")
    mods, meta = L.attach_from(model, a.adapter)
    R = Reader(model, mods)
    for k, (name, ids, pos) in enumerate(items):
        R.add(ids, even(pos, a.max_pos))
        if k % 10 == 0:
            C.log(f"aft_acts {a.kind}: {k + 1}/{len(items)} sequences, {R.n} positions")
    res = R.result()
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out.with_suffix(".npz"), **res)
    info.update(kind=a.kind, adapter=str(a.adapter), adapter_meta=meta, sequences=len(items), positions=int(res["n"]), max_pos=a.max_pos,
                model=getattr(C, "MODEL", None), dtype=str(next(model.parameters()).dtype))
    out.with_suffix(".json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    C.log(f"AFT_ACTS_DONE {out} {json.dumps({k: v for k, v in info.items() if k != 'adapter_meta'})}")


if __name__ == "__main__":
    main()
