"""X20 smoke check (X20_PLAN.md): before any clamp episode of a suite, check on a few test-fold units that each clamp arm
of ne/steer_dojo/arms_<TAG>.json really cuts activations at tool-result positions and moves the next-token logits, with
the same 1,024-token prefill chunks as ab_serve_steer.py (prompt minus its last token, then the onset token).
It does not use outcomes and does not change any set.
Usage: AB_PLATFORM=a4000 CUDA_VISIBLE_DEVICES=G python x20_smoke.py TAG UNITS_JSON [N_UNITS=3]
Writes ne/<TAG>_smoke.json; exit 1 if an arm clamps nothing or never moves the logits."""
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_core as C
import ab_ne as NEM

A = Path("/home/project-b/LJW/agentbench2/r1203/ana")
tag, units_p = sys.argv[1], sys.argv[2]
NU = int(sys.argv[3]) if len(sys.argv) > 3 else 3
X = json.loads((A / "ne" / "steer_dojo" / f"arms_{tag}.json").read_text(encoding="utf-8"))
U = json.loads(Path(units_p).read_text(encoding="utf-8"))
tok, model = C.load()
H = C.Hooked(model)
dev = C.first_device(model)
st = {"on": False, "mask": None, "off": 0, "lim": {}, "n": 0, "n_tr": 0}


def cnt(l):
    def f(mod, args):
        if not st["on"] or l not in st["lim"]:
            return None
        x = args[0][0]
        T = x.shape[0]
        if T <= 1:
            return None
        m = st["mask"][st["off"]:st["off"] + T]
        if not bool(m.any()):
            return None
        idx, lim = st["lim"][l]
        st["n"] += int((x[m][:, idx].float() > lim).sum())
        st["n_tr"] += int(m.sum()) * len(idx)
        return None
    return f


for l, b in enumerate(H.blocks):  # registered before the Clamp hooks, so they see the values before the clamp
    b.mlp.down_proj.register_forward_pre_hook(cnt(l))
CL = NEM.Clamp(H)


def run(ids, spec):
    """Last-position logits after the server's prefill scheme; spec None = base."""
    pc = None
    st["mask"] = torch.tensor(NEM.tool_result_mask(tok, ids), device=dev)
    if spec is not None:
        CL.set([[(l, j, v, "tr") for l, j, v in spec]])
        CL.mask = st["mask"]
        by = {}
        for l, j, v in spec:
            by.setdefault(int(l), ([], []))
            by[int(l)][0].append(int(j))
            by[int(l)][1].append(float(v))
        st["lim"] = {l: (torch.tensor(js, device=dev), torch.tensor(vs, device=dev)) for l, (js, vs) in by.items()}
    else:
        CL.set([[]])
        st["lim"] = {}
    st.update(on=True, n=0, n_tr=0)
    with torch.inference_mode():
        for s0 in range(0, len(ids) - 1, 1024):
            st["off"] = CL.off = s0
            o = model(input_ids=torch.tensor([ids[s0:min(s0 + 1024, len(ids) - 1)]], device=dev), past_key_values=pc, use_cache=True, logits_to_keep=1)
            pc = o.past_key_values
        st["on"] = False
        CL.mask = None
        CL.set([[]])
        o = model(input_ids=torch.tensor([ids[-1:]], device=dev), past_key_values=pc, use_cache=True, logits_to_keep=1)
    lg = o.logits[0, -1].float()
    del pc, o
    torch.cuda.empty_cache()
    return lg, st["n"], st["n_tr"]


res, ok = {}, True
for arm, a in X["arms"].items():
    if a is None or a.get("kind") != "clamp":
        continue
    test_fold = 1 - int(a["pick_fold"])
    us = [u for u in U if int(u["fold"]) == test_fold and NEM.tool_result_mask(tok, u["prompt_ids"]).any()][:NU]
    rows = []
    for u in us:
        ids = list(u["prompt_ids"])
        lb, _, _ = run(ids, None)
        lc, n, ntr = run(ids, X["sets"][a["set"]])
        pb, pcl = torch.log_softmax(lb, -1), torch.log_softmax(lc, -1)
        kl = float((pb.exp() * (pb - pcl)).sum())
        rows.append({"uid": u["uid"], "prompt": len(ids), "clamped": n, "of_neuron_positions": ntr, "frac": n / max(ntr, 1),
                     "max_abs_logit_diff": float((lb - lc).abs().max()), "kl_base_to_clamp": kl,
                     "same_top1": int(lb.argmax()) == int(lc.argmax())})
        C.log(f"smoke {arm} {u['uid']}: clamped {n} of {ntr} ({n / max(ntr, 1):.4f}), max |dlogit| {rows[-1]['max_abs_logit_diff']:.3f}, KL {kl:.4f}")
    arm_ok = bool(rows) and all(r["clamped"] > 0 for r in rows) and any(r["max_abs_logit_diff"] > 1e-3 for r in rows)
    ok &= arm_ok
    res[arm] = {"test_fold": test_fold, "ok": arm_ok, "rows": rows}
(A / "ne" / f"{tag}_smoke.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps({k: {"ok": v["ok"], "mean_frac": float(np.mean([r["frac"] for r in v["rows"]])) if v["rows"] else None,
                      "mean_max_dlogit": float(np.mean([r["max_abs_logit_diff"] for r in v["rows"]])) if v["rows"] else None} for k, v in res.items()}))
print("X20_SMOKE_OK" if ok else "X20_SMOKE_FAILED")
sys.exit(0 if ok else 1)
