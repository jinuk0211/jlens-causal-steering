"""aft_1223 check of aft_wdiff.py and of the weight tests of aft_report.py on the real Qwen3.5-4B weights. CPU, about 10 minutes, 8 GB RAM.
Needs the base model and the lens in the HF cache (as aft_wdiff.py does). Nothing here is a result: the "fine-tune" is planted.

Planted update: in every layer that holds neurons of the registered AM request set (sets_q4.json am_request_Dn), up to 16 of them get
  gate row      g_j <- 1.05 g_j      (LoRA: B = one-hot rows, A = (0.05 / scale) g_j)
  down column   w_j <- 1.05 w_j      (LoRA: A = one-hot columns, B = (0.05 / scale) w_j)
and nothing else changes. Expected per planted neuron: gain_gate 0.05, gain_out 0.05, gain_up 0, gain 0.10, rel_out 0.05,
rel_in = 0.05 |g| / sqrt(|g|^2 + |u|^2), dcos_* 0 (the output vector keeps its direction); every other neuron 0.
The same update is then given as a PEFT folder and (layer 12 only) as a full checkpoint folder, and must give the same arrays.
aft_report.py --wdiff must find W1 (request set gained) and W2 (safety set did not lose) for am.
Usage: python aft_selftest_weights.py WORK_DIR   (WORK_DIR is created; about 0.5 GB of temporary files, removed at the end)"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import aft_lora as L  # noqa: E402
import aft_report as RP  # noqa: E402
import aft_wdiff as WD  # noqa: E402

FAIL = []


def check(name, ok, info=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  [{info}]" if info else ""), flush=True)
    if not ok:
        FAIL.append(name)


def run(mod, argv):
    old = sys.argv
    try:
        sys.argv = argv
        mod.main()
    finally:
        sys.argv = old


def main():
    from huggingface_hub import hf_hub_download
    from safetensors.torch import save_file
    work = Path(sys.argv[1])
    work.mkdir(parents=True, exist_ok=False)
    base = WD.Store(str(Path(hf_hub_download(WD.MODEL, "model.safetensors.index.json", revision=WD.REV)).parent))
    S = json.loads((HERE / "sets_q4.json").read_text(encoding="utf-8"))
    by = L.hold_by_layer([(l, j) for l, j, _ in S["am_request_Dn"]])
    r, alpha = 16, 32.0
    sc = alpha / r
    tens, planted = {}, {}
    for l, js in by.items():
        js = js[:r]
        planted[l] = js
        Wg = base.get(WD.PFX + f"layers.{l}.mlp.gate_proj.weight")
        Wd = base.get(WD.PFX + f"layers.{l}.mlp.down_proj.weight")
        A = torch.zeros(r, Wg.shape[1])
        B = torch.zeros(Wg.shape[0], r)
        A2 = torch.zeros(r, Wd.shape[1])
        B2 = torch.zeros(Wd.shape[0], r)
        for k, j in enumerate(js):
            B[j, k] = 1.0
            A[k] = (0.05 / sc) * Wg[j]
            A2[k, j] = 1.0
            B2[:, k] = (0.05 / sc) * Wd[:, j]
        p = WD.PFX + f"layers.{l}.mlp."
        tens[p + "gate_proj.A"], tens[p + "gate_proj.B"], tens[p + "down_proj.A"], tens[p + "down_proj.B"] = A, B, A2, B2
    meta = {"format": L.FORMAT, "r": r, "alpha": alpha, "modules": len(tens) // 2, "name": "planted"}
    save_file(tens, str(work / "planted.safetensors"), metadata={"aft": json.dumps(meta)})
    run(WD, ["aft_wdiff.py", str(work / "w_adapter"), "--adapter", str(work / "planted.safetensors"), "--null", "20"])
    z = np.load(work / "w_adapter.npz")
    pl = np.zeros(z["gain"].shape, bool)
    for l, js in planted.items():
        pl[l, js] = True
    npl = int(pl.sum())
    e = {k: float(np.abs(z[k][pl] - v).max()) for k, v in (("gain_gate", 0.05), ("gain_out", 0.05), ("gain_up", 0.0), ("gain", 0.10), ("rel_out", 0.05))}
    check("planted neurons: gain_gate 0.05, gain_out 0.05, gain_up 0, gain 0.10, rel_out 0.05", max(e.values()) < 2e-4, f"{npl} planted neurons, max abs errors {e}")
    l0 = sorted(planted)[0]
    j0 = planted[l0][0]
    g = base.get(WD.PFX + f"layers.{l0}.mlp.gate_proj.weight")[j0]
    u = base.get(WD.PFX + f"layers.{l0}.mlp.up_proj.weight")[j0]
    want = float(0.05 * g.norm() / (g.pow(2).sum() + u.pow(2).sum()).sqrt())
    check("rel_in = 0.05 |g| / sqrt(|g|^2 + |u|^2)", abs(float(z["rel_in"][l0, j0]) - want) < 1e-5, f"L{l0}/N{j0}: {float(z['rel_in'][l0, j0]):.6f} vs {want:.6f}")
    dc = max(float(np.abs(z[k][pl]).max()) for k in z.files if k.startswith("dcos_"))
    check("a scaled output vector does not turn (dcos about 0)", dc < 1e-4, f"max |dcos| {dc:.1e}")
    rest = max(float(np.abs(z[k][~pl]).max()) for k in ("gain", "rel_in", "rel_out", "gain_gate", "gain_up", "gain_out"))
    check("every other neuron is unchanged", rest == 0.0, f"max {rest}")
    js_ = json.loads((work / "w_adapter.json").read_text(encoding="utf-8"))
    check("layer table: only planted layers and modules are listed", sorted(x["layer"] for x in js_["layers"] if x["rel_fro"]) == sorted(planted)
          and all(set(x["rel_fro"]) <= {"mlp.gate_proj", "mlp.down_proj"} for x in js_["layers"]), f"changed modules {js_['changed_modules']}, concept tokens {js_['concept_tokens']}")
    # the same update as a PEFT folder
    (work / "peft").mkdir()
    pt = {}
    for k, v in tens.items():
        mod, ab = k[:-2], k[-1]
        pt[f"base_model.model.{mod}.lora_{ab}.weight"] = v
    save_file(pt, str(work / "peft" / "adapter_model.safetensors"))
    (work / "peft" / "adapter_config.json").write_text(json.dumps({"r": r, "lora_alpha": alpha, "target_modules": ["gate_proj", "down_proj"], "use_rslora": False}), encoding="utf-8")
    run(WD, ["aft_wdiff.py", str(work / "w_peft"), "--peft", str(work / "peft"), "--null", "0"])
    zp = np.load(work / "w_peft.npz")
    d = max(float(np.abs(zp[k] - z[k]).max()) for k in z.files)
    check("PEFT folder input gives the same arrays", d < 1e-6, f"max diff {d:.1e}")
    # layer 12 as a full checkpoint folder (only the two changed tensors are stored)
    lf = 12 if 12 in planted else sorted(planted)[0]
    (work / "ft").mkdir()
    ft = {}
    for t in ("gate_proj", "down_proj"):
        W = base.get(WD.PFX + f"layers.{lf}.mlp.{t}.weight")
        ft[WD.PFX + f"layers.{lf}.mlp.{t}.weight"] = W + sc * (tens[WD.PFX + f"layers.{lf}.mlp.{t}.B"] @ tens[WD.PFX + f"layers.{lf}.mlp.{t}.A"])
    save_file(ft, str(work / "ft" / "model.safetensors"))
    run(WD, ["aft_wdiff.py", str(work / "w_ft"), "--ft", str(work / "ft"), "--null", "0"])
    zf = np.load(work / "w_ft.npz")
    d = max(float(np.abs(zf[k][lf] - z[k][lf]).max()) for k in z.files)
    o = max(float(np.abs(zf[k][[x for x in range(32) if x != lf]]).max()) for k in ("gain", "rel_in", "rel_out"))
    check("full-checkpoint input gives the same arrays for the changed layer and zero elsewhere", d < 1e-5 and o == 0.0, f"layer {lf}: max diff {d:.1e}")
    run(RP, ["aft_report.py", str(work / "rep.json"), "--wdiff", str(work / "w_adapter.npz"), "--null", "1000"])
    rep = json.loads((work / "rep.json").read_text(encoding="utf-8"))
    w = rep["weights"]
    check("aft_report --wdiff: the planted request set gained (W1 am), the safety set did not lose (W2 am)", rep["tests"]["W1_am"]["pass"] and rep["tests"]["W2_am"]["pass"]
          and abs(w["am_request_Dn"]["gain"]["value"] - 0.10 * npl / 256) < 1e-4, f"gain of am_request_Dn {w['am_request_Dn']['gain']}, am_safety_U1 {w['am_safety_U1']['gain']}")
    shutil.rmtree(work)
    print("WEIGHT SELFTEST", "FAILED: " + ", ".join(FAIL) if FAIL else "PASSED", flush=True)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
