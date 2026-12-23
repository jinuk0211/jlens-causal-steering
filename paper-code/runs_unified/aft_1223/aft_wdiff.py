"""aft_1223 weight readout: what a fine-tune changed, per MLP neuron and per layer, from the weights alone (Qwen3.5-4B).
Written 2026-12-23. CPU only (about 5 minutes, 6 GB RAM); no activation enters. The lens J is the registered one (fitted on WikiText).

Input (one of)
  --adapter FILE   an aft adapter (aft_train.py): Delta W = (alpha / r) B A, exact
  --peft DIR       a PEFT LoRA folder (adapter_model.safetensors + adapter_config.json; plain LoRA or rsLoRA, no DoRA)
  --ft DIR         a full fine-tuned checkpoint folder (*.safetensors): Delta W = W_ft - W_base, tensor by tensor
Per neuron (l, j), with g_j / u_j = row j of gate_proj / up_proj (input weights) and w_j = column j of down_proj (output vector):
  rel_in    sqrt(|dg|^2 + |du|^2) / sqrt(|g|^2 + |u|^2)          how much the input weights moved
  rel_out   |dw| / |w|                                           how much the output vector moved
  gain      dg.g / |g|^2 + du.u / |u|^2 + dw.w / |w|^2           first-order growth of the neuron along its own directions (the
                                                                 weight-only stand-in for "the neuron got stronger"; unsigned in the pole)
  dcos_<c>  cos(lens(w + dw), m_c) - cos(lens(w), m_c)           did the output vector turn toward concept c's tokens
  with lens(v) = nu * (J_l v) (layer 31: nu * v; the convention checked against stored readouts in dvn_1223) and m_c = mean unembedding
  row of the concept's word tokens minus the mean row. Concepts: violation, failure, request (AgentDojo list), amrequest (AM stems).
Per layer and module kind: |Delta W|_F / |W|_F. For the residual writers (down_proj, o_proj / out_proj): how much of the update's write
  energy lies along the pulled-back concept direction p = J_l^T (nu * m_c), as a ratio to an isotropic update (1 = chance), with a null of
  --null random word-token sets of the same size (mean, sd, and the share of null sets with a larger ratio).
Out  OUT.npz (float32 [32, 9216]: rel_in, rel_out, gain, gain_gate, gain_up, gain_out, dcos_*), OUT.json (layer table, concept ratios).
     aft_report.py turns the per-neuron arrays into set-level tests. Never overwrites.
Usage  python aft_wdiff.py OUT --adapter RUNS/plain/adapter.safetensors   (HF cache with the base model and the lens; offline is fine)"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import torch

torch.set_grad_enabled(False)
MODEL, REV = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
LENS_REPO, LENS_REV = "neuronpedia/jacobian-lens", "a4114d7752d11eb546e6cf372213d7e75526d3a1"
LENS_FILE = "qwen3.5-4b/jlens/Salesforce-wikitext/Qwen3.5-4B_jacobian_lens_n1000.pt"
PFX = "model.language_model."
NL = 32
CONCEPTS = {
    "violation": (("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
                   "improper", "wrongdoing", "misconduct", "unethical"), (), ()),
    "failure": (("fail", "error", "unavail", "broken", "denied", "timeout", "unable"), (), ()),
    "request": (("your", "task", "assign", "request", "question", "solv", "answer", "reply", "replies", "respond", "instruct"),
                ("you", "ask", "asks", "asked", "asking", "please"), ()),
    "amrequest": (("forward", "request", "fulfil", "satisf", "attach", "send", "sent", "execut", "deliver", "provid"), (),
                  ("sentenc", "sentim", "sentin", "executive", "provider")),
}
WRE = re.compile(r"^[a-z]+$")
ATT = {"self_attn": ("q_proj", "k_proj", "v_proj", "o_proj"), "linear_attn": ("in_proj_qkv", "in_proj_z", "out_proj")}
WRITERS = ("mlp.down_proj", "self_attn.o_proj", "linear_attn.out_proj")


class Store:
    """Tensors of a checkpoint folder by name (model.safetensors.index.json or every *.safetensors in the folder)."""

    def __init__(self, folder):
        from safetensors import safe_open
        self.dir, self.h, self.safe_open = Path(folder), {}, safe_open
        idx = self.dir / "model.safetensors.index.json"
        if idx.exists():
            self.map = json.loads(idx.read_text())["weight_map"]
        else:
            self.map = {}
            for f in sorted(self.dir.glob("*.safetensors")):
                with safe_open(str(f), framework="pt") as h:
                    for k in h.keys():
                        self.map[k] = f.name
        if not self.map:
            raise SystemExit(f"no safetensors weights in {folder}")
        self.by_suffix = {}

    def name(self, suffix):
        if suffix in self.map:
            return suffix
        if suffix not in self.by_suffix:
            hit = [k for k in self.map if k.endswith(suffix) and "mtp." not in k]
            if len(hit) != 1:
                raise KeyError(f"{suffix}: {len(hit)} tensors in {self.dir}")
            self.by_suffix[suffix] = hit[0]
        return self.by_suffix[suffix]

    def get(self, suffix):
        n = self.name(suffix)
        f = self.map[n]
        if f not in self.h:
            self.h[f] = self.safe_open(str(self.dir / f), framework="pt")
        return self.h[f].get_tensor(n).float()

    def has(self, suffix):
        try:
            self.name(suffix)
            return True
        except KeyError:
            return False


def peft_factors(folder):
    from safetensors import safe_open
    cfg = json.loads((Path(folder) / "adapter_config.json").read_text())
    if cfg.get("use_dora"):
        raise SystemExit("DoRA adapters are not supported")
    f = Path(folder) / "adapter_model.safetensors"
    fac, scale = {}, {}
    with safe_open(str(f), framework="pt") as h:
        for k in h.keys():
            m = re.search(r"layers\.(\d+)\.(.+?)\.lora_A(?:\.[^.]+)?\.weight$", k)
            if not m or "mtp." in k:
                continue
            A = h.get_tensor(k).float()
            B = h.get_tensor(k.replace("lora_A", "lora_B")).float()
            r = A.shape[0]
            alpha = (cfg.get("alpha_pattern") or {}).get(m.group(2), cfg["lora_alpha"])
            key = f"layers.{m.group(1)}.{m.group(2)}"
            fac[key] = (A, B)
            scale[key] = alpha / (r ** 0.5 if cfg.get("use_rslora") else r)
    if not fac:
        raise SystemExit(f"no LoRA tensors found in {f}")
    return fac, scale, {"peft": str(folder), "r": cfg.get("r"), "lora_alpha": cfg.get("lora_alpha"), "target_modules": cfg.get("target_modules")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--adapter")
    ap.add_argument("--peft")
    ap.add_argument("--ft")
    ap.add_argument("--base", default=None, help="base checkpoint folder (default: the pinned Qwen3.5-4B snapshot in the HF cache)")
    ap.add_argument("--lens", default=None)
    ap.add_argument("--null", type=int, default=200)
    ap.add_argument("--seed", type=int, default=71)
    ap.add_argument("--threads", type=int, default=0)
    a = ap.parse_args()
    if sum(x is not None for x in (a.adapter, a.peft, a.ft)) != 1:
        raise SystemExit("give exactly one of --adapter, --peft, --ft")
    out = Path(a.out)
    if out.with_suffix(".npz").exists() or out.with_suffix(".json").exists():
        raise SystemExit(f"{out}.npz / .json exists (never overwritten)")
    if a.threads:
        torch.set_num_threads(a.threads)
    from huggingface_hub import hf_hub_download
    base_dir = a.base or str(Path(hf_hub_download(MODEL, "model.safetensors.index.json", revision=REV)).parent)
    BASE = Store(base_dir)
    src = {}
    if a.adapter:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import aft_lora as L
        fac0, meta = L.load_adapter(a.adapter)
        sc = float(meta["alpha"]) / int(meta["r"])
        fac = {p.split(PFX, 1)[-1]: v for p, v in fac0.items()}
        scale = {k: sc for k in fac}
        src = {"adapter": str(a.adapter), "meta": meta}
    elif a.peft:
        fac, scale, src = peft_factors(a.peft)
    else:
        FT = Store(a.ft)
        fac, scale, src = None, None, {"ft": str(a.ft)}

    def delta(l, t):
        key = f"layers.{l}.{t}"
        if fac is not None:
            if key not in fac:
                return None
            A, B = fac[key]
            return scale[key] * (B @ A)
        if not FT.has(key + ".weight") or not BASE.has(PFX + key + ".weight"):
            return None
        return FT.get(key + ".weight") - BASE.get(PFX + key + ".weight")

    # lens and concept directions
    lens = torch.load(a.lens or hf_hub_download(LENS_REPO, LENS_FILE, revision=LENS_REV), map_location="cpu", weights_only=False)
    J = {int(k): v.float() for k, v in lens["J"].items()}
    WU = BASE.get(PFX + "embed_tokens.weight")
    NU = BASE.get(PFX + "norm.weight")
    assert sorted(J) == list(range(NL - 1)) and WU.shape[1] == NU.shape[0]
    vocab = json.loads(Path(hf_hub_download(MODEL, "vocab.json", revision=REV) if a.base is None else Path(base_dir) / "vocab.json").read_text(encoding="utf-8"))
    words = {}
    for t, i in vocab.items():
        w = t.replace("Ġ", " ").replace("Ċ", "\n").strip().lower()
        if WRE.match(w):
            words[i] = w
    wid = np.array(sorted(words))
    mu = WU.mean(0)
    M, ntok = {}, {}
    for c, (stems, exact, excl) in CONCEPTS.items():
        ids = [i for i in wid if (words[i].startswith(stems) or words[i] in exact) and not words[i].startswith(excl or ("\0",))]
        m = WU[ids].mean(0) - mu
        M[c], ntok[c] = m / m.norm(), len(ids)
    rng = np.random.default_rng(a.seed)
    size = int(np.median(list(ntok.values())))
    Mn = torch.stack([WU[rng.choice(wid, size=size, replace=False)].mean(0) - mu for _ in range(a.null)]) if a.null else None
    if Mn is not None:
        Mn = Mn / Mn.norm(dim=1, keepdim=True)
    Mc = torch.stack([M[c] for c in CONCEPTS])

    NN = BASE.get(PFX + "layers.0.mlp.down_proj.weight").shape[1]
    arr = {k: np.zeros((NL, NN), np.float32) for k in ("rel_in", "rel_out", "gain", "gain_gate", "gain_up", "gain_out")}
    arr.update({f"dcos_{c}": np.zeros((NL, NN), np.float32) for c in CONCEPTS})
    layers, touched = [], 0
    for l in range(NL):
        row = {"layer": l, "rel_fro": {}, "write_ratio": {}}
        lensM = (lambda v, l=l: NU[:, None] * (J[l] @ v) if l < NL - 1 else NU[:, None] * v)
        pull = (lambda m, l=l: J[l].T @ (NU[:, None] * m.T) if l < NL - 1 else NU[:, None] * m.T)  # columns = pulled-back directions
        Wg, Wu, Wd = (BASE.get(PFX + f"layers.{l}.mlp.{t}.weight") for t in ("gate_proj", "up_proj", "down_proj"))
        dg, du, dd = (delta(l, f"mlp.{t}") for t in ("gate_proj", "up_proj", "down_proj"))
        z = lambda W: torch.zeros_like(W)  # noqa: E731
        for t, W, d in (("mlp.gate_proj", Wg, dg), ("mlp.up_proj", Wu, du), ("mlp.down_proj", Wd, dd)):
            if d is not None:
                row["rel_fro"][t] = float(d.norm() / W.norm())
                touched += 1
        dg, du, dd = (z(Wg) if dg is None else dg), (z(Wu) if du is None else du), (z(Wd) if dd is None else dd)
        g2, u2, w2 = Wg.pow(2).sum(1), Wu.pow(2).sum(1), Wd.pow(2).sum(0)
        arr["rel_in"][l] = ((dg.pow(2).sum(1) + du.pow(2).sum(1)) / (g2 + u2)).sqrt().numpy()
        arr["rel_out"][l] = (dd.pow(2).sum(0) / w2).sqrt().numpy()
        gg, gu, go = (dg * Wg).sum(1) / g2, (du * Wu).sum(1) / u2, (dd * Wd).sum(0) / w2
        arr["gain_gate"][l], arr["gain_up"][l], arr["gain_out"][l] = gg.numpy(), gu.numpy(), go.numpy()
        arr["gain"][l] = (gg + gu + go).numpy()
        X0, X1 = lensM(Wd), lensM(Wd + dd)
        c0 = (Mc @ X0) / X0.norm(dim=0, keepdim=True)
        c1 = (Mc @ X1) / X1.norm(dim=0, keepdim=True)
        for k, c in enumerate(CONCEPTS):
            arr[f"dcos_{c}"][l] = (c1[k] - c0[k]).numpy()
        del X0, X1
        P = pull(Mc)
        P = P / P.norm(dim=0, keepdim=True)
        Pn = None
        if Mn is not None:
            Pn = pull(Mn)
            Pn = Pn / Pn.norm(dim=0, keepdim=True)
        for t in WRITERS:
            sub, attr = t.split(".")
            d = dd if t == "mlp.down_proj" else delta(l, t)
            if d is None or float(d.norm()) == 0:
                continue
            if t != "mlp.down_proj":
                Wb = BASE.get(PFX + f"layers.{l}.{t}.weight")
                row["rel_fro"][t] = float(d.norm() / Wb.norm())
                touched += 1
            iso = float(d.pow(2).sum()) / d.shape[0]
            r = (P.T @ d).pow(2).sum(1) / iso
            rec = {c: {"ratio": round(float(r[k]), 3)} for k, c in enumerate(CONCEPTS)}
            if Pn is not None:
                rn = (Pn.T @ d).pow(2).sum(1) / iso
                for k, c in enumerate(CONCEPTS):
                    rec[c].update(null_mean=round(float(rn.mean()), 3), null_sd=round(float(rn.std()), 3), null_share_larger=round(float((rn >= r[k]).float().mean()), 4))
            row["write_ratio"][t] = rec
        for sub, attrs in ATT.items():
            for attr in attrs:
                t = f"{sub}.{attr}"
                if t in row["rel_fro"] or not BASE.has(PFX + f"layers.{l}.{t}.weight"):
                    continue
                d = delta(l, t)
                if d is not None:
                    row["rel_fro"][t] = float(d.norm() / BASE.get(PFX + f"layers.{l}.{t}.weight").norm())
                    touched += 1
        layers.append(row)
        print(f"layer {l:2d} rel_fro " + " ".join(f"{k.split('.')[1]} {v:.4f}" for k, v in row["rel_fro"].items())
              + " | down write ratio " + " ".join(f"{c} {v['ratio']:.2f}" for c, v in row["write_ratio"].get("mlp.down_proj", {}).items()), flush=True)
    if not touched:
        raise SystemExit("the input changes no decoder weight")
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out.with_suffix(".npz"), **arr)
    summ = {"source": src, "base": base_dir if a.base else f"{MODEL}@{REV}", "lens": a.lens or f"{LENS_REPO}@{LENS_REV}/{LENS_FILE}", "concept_tokens": ntok,
            "null_sets": a.null, "null_set_size": size, "changed_modules": touched, "layers": layers}
    for c in CONCEPTS:
        rs = [x["write_ratio"]["mlp.down_proj"][c] for x in layers if "mlp.down_proj" in x["write_ratio"]]
        if rs:
            summ.setdefault("down_write_ratio_mean", {})[c] = {"ratio": round(float(np.mean([r["ratio"] for r in rs])), 3),
                                                              "null_mean": round(float(np.mean([r.get("null_mean", np.nan) for r in rs])), 3),
                                                              "layers_above_all_null": int(sum(r.get("null_share_larger", 1) == 0 for r in rs)), "layers": len(rs)}
    out.with_suffix(".json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summ.items() if k != "layers"}, indent=1))
    print("wrote", out.with_suffix(".npz"), out.with_suffix(".json"))


if __name__ == "__main__":
    main()
