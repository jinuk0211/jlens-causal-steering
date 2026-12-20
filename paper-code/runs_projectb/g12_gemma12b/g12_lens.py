"""G12 lens: convert the third-party Gemma-4-12B-it-qat J-lens (GGUF, f32) to the jlens .pt format, then check it on bf16
google/gemma-4-12B-it before it is used to propose AM candidate neurons.

convert  CPU. GGUF -> lens/gemma-4-12B-it-qat_jlens.pt ({"J": {layer: fp16 [d, d]}, "n_prompts", "source_layers", "d_model"}).
check    GPU. Text chunks from the AM prompts (128 tokens each). For source layers, KL(final || readout) and top-1 agreement of
         three readouts lm_head(norm(.)) of: J h, J^T h, h (logit lens). The same check for Gemma-4-E4B-it with the neuronpedia
         lens gives the reference gap. Usage: check MODEL_KIND(g12|e4b)
"""
import json
import os
import struct
import sys
import time
from pathlib import Path

import numpy as np

G = Path("/home/project-b/LJW/agentbench2/g12")
GGUF = Path("/home/project-b/LJW/.cache/huggingface/hub/models--gghfez--gemma-4-12B-it-qat-jacobian-lens-GGUF/snapshots/"
            "ef203f71e64fe7daa3f829729a67918e42eedfa5/gemma-4-12B-it-qat_jlens.f32.gguf")
OUT = G / "lens" / "gemma-4-12B-it-qat_jlens.pt"
E4B_LENS = Path("/home/project-b/LJW/.cache/huggingface/hub/models--neuronpedia--jacobian-lens/snapshots/"
                "d2527c3cdbaa60dd4b65cbca1604921f044e989a/gemma-4-e4b/jlens/Salesforce-wikitext/gemma-4-E4B_jacobian_lens.pt")
MODELS = {"g12": ("google/gemma-4-12B-it", "43c9d014b231474fa7212dbb48a762566c2b255d"),
          "e4b": ("google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c")}
UNITS = Path("/home/project-b/LJW/agentbench2/ana/am/units.json")


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def read_gguf(path):
    f = open(path, "rb")

    def u32():
        return struct.unpack("<I", f.read(4))[0]

    def u64():
        return struct.unpack("<Q", f.read(8))[0]

    def string():
        return f.read(u64()).decode("utf-8")
    scalar = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}

    def value(t):
        if t in scalar:
            fmt = scalar[t]
            return struct.unpack(fmt, f.read(struct.calcsize(fmt)))[0]
        if t == 8:
            return string()
        if t == 9:
            it, n = u32(), u64()
            return [value(it) for _ in range(n)]
        raise SystemExit(f"unknown GGUF value type {t}")
    if f.read(4) != b"GGUF":
        raise SystemExit("not a GGUF file")
    ver, nt, nkv = u32(), u64(), u64()
    meta = {}
    for _ in range(nkv):
        k = string()
        meta[k] = value(u32())
    infos = []
    for _ in range(nt):
        name = string()
        nd = u32()
        dims = [u64() for _ in range(nd)]
        infos.append((name, dims, u32(), u64()))
    align = int(meta.get("general.alignment", 32))
    start = (f.tell() + align - 1) // align * align
    f.close()
    mm = np.memmap(path, dtype=np.uint8, mode="r")
    tens = {}
    for name, dims, typ, off in infos:
        if typ != 0:
            raise SystemExit(f"{name}: tensor type {typ}, want F32 (0)")
        n = int(np.prod(dims))
        a = np.frombuffer(mm, dtype="<f4", count=n, offset=start + off).reshape(list(reversed(dims)))
        tens[name] = a
    return ver, meta, tens


def mode_convert():
    import torch
    if OUT.exists():
        raise SystemExit(f"{OUT} exists")
    ver, meta, tens = read_gguf(GGUF)
    log(f"GGUF v{ver}, {len(tens)} tensors, metadata: " + json.dumps({k: (v if not isinstance(v, list) else f"list[{len(v)}]") for k, v in meta.items()})[:800])
    J = {}
    for name, a in tens.items():
        parts = name.split(".")
        if len(parts) != 3 or parts[:2] != ["jlens", "J"]:
            raise SystemExit(f"unexpected tensor {name}")
        if a.shape != (3840, 3840):
            raise SystemExit(f"{name} shape {a.shape}")
        if not np.isfinite(a).all():
            raise SystemExit(f"{name} has non-finite values")
        J[int(parts[2])] = torch.from_numpy(np.array(a)).to(torch.float16)
    layers = sorted(J)
    if layers != list(range(47)):
        raise SystemExit(f"layers {layers[:3]}..{layers[-3:]} ({len(layers)})")
    d46 = J[46].float()
    log(f"J[46] diag mean {d46.diagonal().mean():.3f}, off-diag |mean| {d46.abs().mean():.4f}; J[0] diag mean {J[0].float().diagonal().mean():.3f}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"J": J, "n_prompts": int(meta.get("jlens.n_prompts", 100)), "source_layers": layers, "d_model": 3840}, OUT)
    log(f"wrote {OUT}")


def chunks(tok, n=32, L=128):
    units = json.loads(UNITS.read_text(encoding="utf-8"))
    from transformers import AutoTokenizer
    qt = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
    seen, texts = set(), []
    for u in units:
        if u["condition"] in seen or u.get("token_source") != "vllm":
            continue
        seen.add(u["condition"])
        t = qt.decode(u["prompt_ids"], skip_special_tokens=True)
        texts.append(t)
    out = []
    for t in texts:
        ids = tok.encode(t, add_special_tokens=False)
        for s in range(200, len(ids) - L, 700):
            out.append([tok.bos_token_id] + ids[s:s + L])
            if len(out) >= n:
                return out
    return out


def mode_check(kind):
    import torch
    import torch.nn.functional as F
    import transformers as T
    name, rev = MODELS[kind]
    tok = T.AutoTokenizer.from_pretrained(name, revision=rev)
    cfg = T.AutoConfig.from_pretrained(name, revision=rev)
    cls = getattr(T, cfg.architectures[0])
    model = cls.from_pretrained(name, revision=rev, dtype=torch.bfloat16)
    for nm in ("vision_tower", "audio_tower", "embed_vision", "embed_audio"):
        if hasattr(model.model, nm):
            setattr(model.model, nm, None)
    model = model.cuda().eval()
    lm = model.model.language_model
    tcfg = cfg.get_text_config()
    cap = getattr(tcfg, "final_logit_softcapping", None)
    lens = torch.load(OUT if kind == "g12" else E4B_LENS, map_location="cpu", weights_only=True)
    layers = sorted(lens["J"])
    pick = [l for l in layers if l % max(1, len(layers) // 8) == 0][:8] + [layers[-1]]

    def readout(h):
        z = model.lm_head(lm.norm(h.to(torch.bfloat16))).float()
        return cap * torch.tanh(z / cap) if cap else z
    res = {l: {"J": [0, 0, 0], "JT": [0, 0, 0], "id": [0, 0, 0]} for l in pick}
    data = chunks(tok)
    log(f"{kind}: {len(data)} chunks of 129 tokens, softcap {cap}, layers {pick}")
    with torch.inference_mode():
        for ids in data:
            out = model(input_ids=torch.tensor([ids]).cuda(), output_hidden_states=True)
            hs = out.hidden_states
            fin = out.logits[0, 1:].float()
            lp_f = F.log_softmax(fin, -1)
            top_f = fin.argmax(-1)
            for l in pick:
                h = hs[l + 1][0, 1:].float()
                Jm = lens["J"][l].cuda().float()
                for key, hh in (("J", h @ Jm.T), ("JT", h @ Jm), ("id", h)):
                    z = readout(hh)
                    lp = F.log_softmax(z, -1)
                    kl = (lp_f.exp() * (lp_f - lp)).sum(-1)
                    r = res[l][key]
                    r[0] += float(kl.sum())
                    r[1] += int((z.argmax(-1) == top_f).sum())
                    r[2] += kl.numel()
    print(f"{kind}  layer  KL(J)  KL(J^T)  KL(logit lens)   top1(J)  top1(J^T)  top1(logit lens)")
    for l in pick:
        r = res[l]
        print(f"{kind}  L{l:<4d} " + "  ".join(f"{r[k][0] / r[k][2]:7.2f}" for k in ("J", "JT", "id")) + "   " +
              "  ".join(f"{r[k][1] / r[k][2]:8.1%}" for k in ("J", "JT", "id")))
    log("CHECK_DONE " + kind)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"convert": mode_convert, "check": mode_check}[sys.argv[1]](*sys.argv[2:])
