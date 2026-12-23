"""Fetch only the needed tensors of google/gemma-4-E4B-it (single 16 GB safetensors) by HTTP range requests. 2026-12-23.
Usage: python fetch_g4.py OUT_DIR [--list]"""
import json, struct, sys
from pathlib import Path
import httpx, torch
from huggingface_hub import hf_hub_url, hf_hub_download
from huggingface_hub.utils import build_hf_headers

M, REV = "google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c"
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
url = hf_hub_url(M, "model.safetensors", revision=REV)
H = build_hf_headers()
cl = httpx.Client(follow_redirects=True, timeout=600, headers=H)


def rng(a, b):
    r = cl.get(url, headers={"Range": f"bytes={a}-{b - 1}"})
    assert r.status_code == 206 and len(r.content) == b - a, (r.status_code, len(r.content), b - a)
    return r.content


n = struct.unpack("<Q", rng(0, 8))[0]
hdr = json.loads(rng(8, 8 + n)); base = 8 + n
meta = hdr.pop("__metadata__", None)
(OUT / "header.json").write_text(json.dumps(hdr))
if "--list" in sys.argv:
    ks = [k for k in hdr if "language_model" in k and ("layers.12." in k or "layers" not in k)]
    for k in ks: print(k, hdr[k]["dtype"], hdr[k]["shape"])
    print("n tensors", len(hdr)); sys.exit()
DT = {"BF16": torch.bfloat16, "F16": torch.float16, "F32": torch.float32}
want = [k for k in hdr if k.startswith("model.language_model.") and (k.endswith("mlp.down_proj.weight") or k.endswith("embed_tokens.weight") or k.endswith("post_feedforward_layernorm.weight") or k.endswith("layer_scalar")
        or k == "model.language_model.norm.weight")]
for k in sorted(want):
    p = OUT / (k.replace("model.language_model.", "") + ".pt")
    if p.exists():
        continue
    a, b = hdr[k]["data_offsets"]
    buf = bytearray()
    step = 256 << 20
    for s in range(a, b, step):
        buf += rng(base + s, base + min(b, s + step))
    t = torch.frombuffer(buf, dtype=DT[hdr[k]["dtype"]]).reshape(hdr[k]["shape"]).clone()
    torch.save(t, p)
    print("got", k, hdr[k]["dtype"], tuple(t.shape), flush=True)
for f in ("tokenizer.json", "config.json"):
    hf_hub_download(M, f, revision=REV, local_dir=str(OUT))
print("done")
