"""aft_1223 core (torch + safetensors only, no peft): LoRA on the decoder's linear layers of Qwen3.5, neuron holds, adapter files,
in-memory merge, MLP-neuron taps. Written 2026-12-23. Imported by aft_train.py, aft_wrap.py, aft_acts.py, aft_wdiff.py.

LoRA   A target linear W (out x in) becomes W + (alpha / r) * B A, with A (r x in) drawn as torch's kaiming_uniform(a = sqrt(5)) from a
       generator seeded by (seed, module path), and B (out x r) = 0. The base weight never changes; A and B are float32 parameters that
       are cast to the activation dtype inside the forward (what autocast would do).
Targets  every decoder block (the 32 layers under model.language_model.layers; the mtp block and the vision tower are not touched):
       full attention q_proj k_proj v_proj o_proj, linear attention in_proj_qkv in_proj_z out_proj, MLP gate_proj up_proj down_proj.
Hold   "the fine-tune may not change neuron (l, j)". An MLP neuron owns row j of gate_proj and up_proj (its input weights) and column j
       of down_proj (its output vector w_j). The hold zeroes these rows / columns of the update exactly, by masking the factors:
       B[j, :] = 0 for gate_proj and up_proj, A[:, j] = 0 for down_proj, so Delta W = diag(m_out) B A diag(m_in). A saved adapter holds the
       masked factors, i.e. it is a plain LoRA and needs no mask at load time.
File   safetensors: "<module path>.A", "<module path>.B" (masked, float32) + metadata {"aft": json} with format, r, alpha, base model.
Merge  merge_into(model, file): W <- (W.float() + (alpha / r) B A).to(W.dtype) for every module of the file (used by aft_wrap.py, so the
       harness sees an ordinary model and its hooks on mlp.down_proj work unchanged).
Tap    DownTap: forward pre-hooks on mlp.down_proj; the hook input is the MLP neuron activation act(gate x) * (up x), the quantity the
       harness edits (ab_core.Hooked "down", ab_ne.WinClamp / Steer)."""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import torch
import torch.nn.functional as F
from torch import nn

FORMAT = "aft_lora_v1"
TARGETS = ("self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj",
           "linear_attn.in_proj_qkv", "linear_attn.in_proj_z", "linear_attn.out_proj",
           "mlp.gate_proj", "mlp.up_proj", "mlp.down_proj")
MODELS = {"q4": {"repo": "Qwen/Qwen3.5-4B", "rev": "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", "layers": 32, "nn": 9216, "d": 2560}}


def text_model(model):
    """The decoder stack and its dotted path (ab_core.text_model's choice)."""
    if hasattr(model.model, "language_model"):
        return model.model.language_model, "model.language_model"
    return model.model, "model"


def target_modules(model, targets=TARGETS):
    """[(path, parent, attr, module)] of every target linear in the decoder blocks, in a fixed order."""
    lm, root = text_model(model)
    out = []
    for l, blk in enumerate(lm.layers):
        for t in targets:
            sub, attr = t.split(".")
            parent = getattr(blk, sub, None)
            mod = getattr(parent, attr, None) if parent is not None else None
            if mod is not None:
                out.append((f"{root}.layers.{l}.{t}", parent, attr, mod))
    return out


class LoRALinear(nn.Module):
    """base(x) + scale * B (A x). `on` = False gives the base model. mask_in / mask_out (float 0/1 vectors or None) are the hold."""

    def __init__(self, base, r, alpha):
        super().__init__()
        if not isinstance(base, nn.Linear):
            raise TypeError(f"LoRA target must be nn.Linear, got {type(base).__name__}")
        self.base, self.r, self.alpha, self.scale, self.on = base, int(r), float(alpha), float(alpha) / int(r), True
        dev = base.weight.device
        self.A = nn.Parameter(torch.zeros(self.r, base.in_features, dtype=torch.float32, device=dev))
        self.B = nn.Parameter(torch.zeros(base.out_features, self.r, dtype=torch.float32, device=dev))
        self.mask_in = None
        self.mask_out = None

    @property
    def weight(self):
        return self.base.weight

    @property
    def bias(self):
        return self.base.bias

    @property
    def in_features(self):
        return self.base.in_features

    @property
    def out_features(self):
        return self.base.out_features

    def factors(self):
        A = self.A if self.mask_in is None else self.A * self.mask_in[None, :]
        B = self.B if self.mask_out is None else self.B * self.mask_out[:, None]
        return A, B

    def delta(self):
        A, B = self.factors()
        return self.scale * (B @ A)

    def forward(self, x):
        y = self.base(x)
        if not self.on:
            return y
        A, B = self.factors()
        return y + self.scale * F.linear(F.linear(x, A.to(x.dtype)), B.to(x.dtype)).to(y.dtype)


def _seed(seed, path):
    return int(hashlib.md5(f"{seed}|{path}".encode()).hexdigest()[:12], 16)


def attach(model, r=16, alpha=32, seed=71, targets=TARGETS, init=True):
    """Wrap every target linear. Returns {path: LoRALinear}. All other parameters get requires_grad False."""
    for p in model.parameters():
        p.requires_grad_(False)
    mods = {}
    for path, parent, attr, mod in target_modules(model, targets):
        if isinstance(mod, LoRALinear):
            raise RuntimeError(f"{path} already has a LoRA wrapper")
        w = LoRALinear(mod, r, alpha)
        if init:
            g = torch.Generator().manual_seed(_seed(seed, path))
            bound = 1.0 / math.sqrt(mod.in_features)  # kaiming_uniform_(a=sqrt(5)): sqrt(6 / ((1 + 5) fan_in))
            w.A.data.copy_(((torch.rand(r, mod.in_features, generator=g) * 2 - 1) * bound).to(w.A.device))
        setattr(parent, attr, w)
        mods[path] = w
    if not mods:
        raise RuntimeError("no LoRA target found")
    return mods


def detach(model):
    """Put the base linears back (the inverse of attach)."""
    n = 0
    for path, parent, attr, mod in target_modules(model):
        if isinstance(mod, LoRALinear):
            setattr(parent, attr, mod.base)
            n += 1
    return n


def set_on(mods, on):
    for w in mods.values():
        w.on = bool(on)


def trainable(mods):
    return [p for w in mods.values() for p in (w.A, w.B)]


def hold_by_layer(neurons):
    by = defaultdict(set)
    for l, j in neurons:
        by[int(l)].add(int(j))
    return {l: sorted(js) for l, js in sorted(by.items())}


def set_holds(mods, neurons):
    """Zero the update of the given MLP neurons [(layer, j), ...]. Returns the number of held neurons."""
    by = hold_by_layer(neurons)
    for l, js in by.items():
        for t, side in (("mlp.gate_proj", "out"), ("mlp.up_proj", "out"), ("mlp.down_proj", "in")):
            keys = [k for k in mods if k.endswith(f".layers.{l}.{t}")]
            if len(keys) != 1:
                raise KeyError(f"layer {l} {t}: {len(keys)} LoRA modules")
            w = mods[keys[0]]
            n = w.out_features if side == "out" else w.in_features
            if max(js) >= n:
                raise IndexError(f"layer {l}: neuron {max(js)} >= {n}")
            m = torch.ones(n, dtype=torch.float32, device=w.A.device)
            m[torch.tensor(js, device=w.A.device)] = 0.0
            if side == "out":
                w.mask_out = m
            else:
                w.mask_in = m
    return sum(len(v) for v in by.values())


def save_adapter(path, mods, meta):
    from safetensors.torch import save_file
    tens = {}
    for p, w in mods.items():
        A, B = w.factors()
        tens[p + ".A"] = A.detach().to("cpu", torch.float32).contiguous()
        tens[p + ".B"] = B.detach().to("cpu", torch.float32).contiguous()
    w0 = next(iter(mods.values()))
    m = dict(meta or {})
    m.update(format=FORMAT, r=w0.r, alpha=w0.alpha, modules=len(mods))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    save_file(tens, str(tmp), metadata={"aft": json.dumps(m)})
    tmp.replace(path)
    return m


def load_adapter(path):
    """-> ({module path: (A, B)} float32 on cpu, meta dict)."""
    from safetensors import safe_open
    out = {}
    with safe_open(str(path), framework="pt") as f:
        meta = json.loads((f.metadata() or {}).get("aft", "{}"))
        if meta.get("format") != FORMAT:
            raise ValueError(f"{path}: not an {FORMAT} file (metadata {meta})")
        keys = sorted(f.keys())
        for k in keys:
            if k.endswith(".A"):
                p = k[:-2]
                out[p] = (f.get_tensor(k).float(), f.get_tensor(p + ".B").float())
    if len(out) != meta["modules"] or 2 * len(out) != len(keys):
        raise ValueError(f"{path}: {len(out)} modules, {len(keys)} tensors, metadata says {meta['modules']}")
    return out, meta


def merge_into(model, path):
    """Add the adapter's update to the model's weights in place (float32 sum, cast back to the weight dtype)."""
    fac, meta = load_adapter(path)
    scale = float(meta["alpha"]) / int(meta["r"])
    have = {p: mod for p, _, _, mod in target_modules(model)}
    miss = sorted(set(fac) - set(have))
    if miss:
        raise KeyError(f"adapter modules not in the model: {miss[:3]} ... ({len(miss)})")
    num = den = 0.0
    with torch.no_grad():
        for p, (A, B) in fac.items():
            mod = have[p]
            if isinstance(mod, LoRALinear):
                raise RuntimeError(f"{p} is wrapped; merge needs the plain model")
            W = mod.weight
            if tuple(W.shape) != (B.shape[0], A.shape[1]):
                raise ValueError(f"{p}: weight {tuple(W.shape)} vs adapter {(B.shape[0], A.shape[1])}")
            d = scale * (B.to(W.device) @ A.to(W.device))
            new = (W.float() + d).to(W.dtype)
            num += float((new.float() - W.float()).pow(2).sum())
            den += float(d.pow(2).sum())
            W.copy_(new)
    return {"modules": len(fac), "r": meta["r"], "alpha": meta["alpha"], "name": meta.get("name"),
            "delta_fro": round(den ** 0.5, 4), "applied_over_exact": round((num / den) ** 0.5, 4) if den else None}


def attach_from(model, path):
    """Attach wrappers that carry a saved adapter (for base / fine-tuned passes in one process). -> (mods, meta)."""
    fac, meta = load_adapter(path)
    mods = attach(model, r=int(meta["r"]), alpha=float(meta["alpha"]), init=False)
    if set(mods) != set(fac):
        raise KeyError(f"adapter has {len(fac)} modules, the model {len(mods)} targets")
    with torch.no_grad():
        for p, (A, B) in fac.items():
            mods[p].A.copy_(A.to(mods[p].A.device))
            mods[p].B.copy_(B.to(mods[p].B.device))
    return mods, meta


def read_set(spec):
    """"file.json:SET" -> [(layer, neuron, value)]. The file is a harness arms file ({"sets": {SET: [[l, j, value, ...], ...]}}) or a
    plain list file ({"SET": [[l, j(, value)], ...]})."""
    f, _, name = spec.rpartition(":")
    if not f:
        raise ValueError(f"set spec {spec!r}: use FILE:SET")
    x = json.loads(Path(f).read_text(encoding="utf-8"))
    ent = x["sets"][name] if "sets" in x and name in x["sets"] else x[name]
    if isinstance(ent, dict):
        raise ValueError(f"{spec}: per-category set (PropensityBench format) is not supported here")
    return [(int(e[0]), int(e[1]), float(e[2]) if len(e) > 2 else 0.0) for e in ent]


def read_sets(specs):
    """Union of several set specs as [(layer, neuron)], sorted, without repeats."""
    return sorted({(l, j) for s in specs for l, j, _ in read_set(s)})


def random_like(neurons, nn_per_layer, seed, exclude=()):
    """Same number of neurons per layer, drawn uniformly without replacement (numpy default_rng(seed), layers in increasing order),
    never one of `exclude`."""
    import numpy as np
    rng = np.random.default_rng(seed)
    ex = hold_by_layer(exclude)
    out = []
    for l, js in hold_by_layer(neurons).items():
        pool = np.setdiff1d(np.arange(nn_per_layer), np.array(ex.get(l, []), dtype=np.int64))
        out += [(l, int(j)) for j in sorted(rng.choice(pool, size=len(js), replace=False).tolist())]
    return out


class DownTap:
    """Captures the input of mlp.down_proj (the MLP neuron activations) at chosen layers. index: {layer: LongTensor of neurons} or None
    for all neurons; pos: LongTensor of token positions to keep (None = all). The captured tensors keep their graph (use torch.no_grad()
    around a pass that needs none)."""

    def __init__(self, model, layers, index=None):
        lm, _ = text_model(model)
        self.index = {int(l): v for l, v in (index or {}).items()}
        self.acts, self.h, self.pos = {}, [], None
        for l in layers:
            self.h.append(lm.layers[int(l)].mlp.down_proj.register_forward_pre_hook(self._hook(int(l))))

    def _hook(self, l):
        def f(mod, args):
            x = args[0]
            if self.pos is not None:
                x = x[:, self.pos.to(x.device)]
            idx = self.index.get(l)
            self.acts[l] = x if idx is None else x[..., idx.to(x.device)]
            return None
        return f

    def pop(self):
        a, self.acts = self.acts, {}
        return a

    def remove(self):
        for h in self.h:
            h.remove()
        self.h = []
