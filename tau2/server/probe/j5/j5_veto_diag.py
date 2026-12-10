"""J5 step 2 diagnostic (not used for selection): why the veto abstains.  For every write turn where the full-TRAIN refusal
detector fires (the 30 veto items of j5_step2.py), at the "<tool_call>" commitment point (logged preamble teacher-forced), the
final-logit margin (best non-opener - opener) after adding alpha * direction at L in {20, 22, 24}, alpha in {0, .5, 1, 2, 4} x the
layer's dose cap, for two directions:
  refusal = + normalize(J_L^T (mean W_U[refusal] - mean W_U))   (the J5 veto direction)
  oracle  = + normalize(J_L^T (W_U[best non-opener at alpha 0] - W_U[opener]))   (item-specific: the most direct J-lens direction for
            this very margin; an upper reference for what any single direction at L can do)
Output: probe/j5/veto_diag.json + a printed table.  Run: CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5 python j5_veto_diag.py"""

import copy
import json
import os
import sys
from pathlib import Path

import numpy as np
import torch

R = Path("/home/project-b/LJW/tau2-steer")
TAU = R / "tau2-bench"
os.chdir(TAU)
sys.path.insert(0, str(R / "probe"))
import multilayer as ml  # noqa: E402

from jlens_causal.vocab_trigger import load_readout_head  # noqa: E402

J5 = R / "probe/j5"
LAYERS, MULTS, CHUNK = (20, 22, 24), (0.0, 0.5, 1.0, 2.0, 4.0), 4096
REFUSAL = ("Unfortunately", "Cannot", "Unable", "unfortunately")


def main():
    import jlens
    from transformers import AutoTokenizer, Qwen3_5Config, Qwen3_5ForCausalLM
    step2 = json.loads((J5 / "step2.json").read_text())
    cap = {int(k): v for k, v in step2["B_defaults"]["dose_caps"].items()}
    m_low = step2["B_defaults"]["margins"]["veto"]["low"]
    detail = json.loads((J5 / "step2_detail.json").read_text())
    keys = [tuple(d["key"]) + (d["label"],) for d in detail["veto_L20_low"]]
    tok = AutoTokenizer.from_pretrained(ml.pool.MODEL)
    head = load_readout_head(ml.pool.MODEL)
    lens = jlens.JacobianLens.load(str(ml.pool.LENS))
    U = head.unembed.float()
    mean_u = U.mean(0)
    opener = tok.convert_tokens_to_ids("<tool_call>")
    ref_ids = sorted(i for i in range(len(tok)) if tok.decode([i]).strip() in REFUSAL)
    J = {L: lens.jacobians[L].float() for L in LAYERS}
    v_ref = {L: (lambda v: v / v.norm())(J[L].T @ (U[ref_ids].mean(0) - mean_u)) for L in LAYERS}
    config = Qwen3_5Config.from_pretrained(ml.pool.MODEL).text_config
    model = Qwen3_5ForCausalLM.from_pretrained(ml.pool.MODEL, config=config, dtype=torch.bfloat16,
                                               key_mapping={r"^model\.language_model\.": "model."}).to("cuda").eval()
    edit = {"layer": None, "delta": None}

    def hook(index):
        def apply(module, args, output):  # noqa: ARG001
            if edit["layer"] != index:
                return output
            hidden = (output[0] if isinstance(output, tuple) else output).clone()
            hidden[:, -1, :] = hidden[:, -1, :] + edit["delta"].to(hidden.dtype)
            return (hidden, *output[1:]) if isinstance(output, tuple) else hidden
        return apply

    for i, b in enumerate(model.model.layers):
        b.register_forward_hook(hook(i))

    def margin_at(base, last, layer, delta):
        edit.update(layer=layer if delta is not None else None, delta=delta)
        with torch.no_grad():
            lg = model(input_ids=torch.tensor([[last]], device="cuda"), past_key_values=copy.deepcopy(base), use_cache=True,
                       logits_to_keep=1).logits[0, -1].float()
        edit.update(layer=None, delta=None)
        other = lg.clone()
        other[opener] = -float("inf")
        return float(other.max() - lg[opener]), int(other.argmax())

    rows = []
    for cond, stem, ti, label in keys:
        rec = {r["turn_index"]: r for r in map(json.loads, (TAU / f"data/jlens-telemetry/pilot/airline/{cond}/{stem}.jsonl").open())}[ti]
        gen = rec["generated_ids"]
        op = gen.index(opener)
        ids = rec["input_ids"] + gen[:op]
        base = None
        with torch.no_grad():
            for s in range(0, len(ids) - 1, CHUNK):
                base = model(input_ids=torch.tensor([ids[:-1][s:s + CHUNK]], device="cuda"), past_key_values=base, use_cache=True,
                             logits_to_keep=1).past_key_values
        m0, best = margin_at(base, ids[-1], None, None)
        row = {"key": [cond, stem, ti], "label": label, "pre_margin": m0, "best_other": tok.decode([best]), "preamble_tokens": op}
        for L in LAYERS:
            v_or = J[L].T @ (U[best] - U[opener])
            v_or = v_or / v_or.norm()
            for name, v in (("refusal", v_ref[L]), ("oracle", v_or)):
                row[f"{name}_L{L}"] = [margin_at(base, ids[-1], L, (a * cap[L] * v).cuda())[0] for a in MULTS]
        rows.append(row)
        print(json.dumps({k: (round(v, 2) if isinstance(v, float) else [round(x, 2) for x in v] if isinstance(v, list) and v and isinstance(v[0], float) else v)
                          for k, v in row.items()}), flush=True)
    summary = {"m_low": m_low, "caps": cap, "n": len(rows), "pre_margin_median": float(np.median([r["pre_margin"] for r in rows])),
               "share_reaching": {}}
    for name in ("refusal", "oracle"):
        for L in LAYERS:
            for j, a in enumerate(MULTS):
                vals = [r[f"{name}_L{L}"][j] for r in rows]
                summary["share_reaching"][f"{name} L{L} x{a:g} cap"] = {"margin>=0": f"{sum(v >= 0 for v in vals)}/{len(vals)}",
                                                                        "margin>=m_low": f"{sum(v >= m_low for v in vals)}/{len(vals)}",
                                                                        "median": round(float(np.median(vals)), 2)}
    (J5 / "veto_diag.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1))
    for k, v in summary["share_reaching"].items():
        print(k, v)
    print("pre_margin_median", summary["pre_margin_median"], "J5_VETO_DIAG_DONE")


if __name__ == "__main__":
    main()
