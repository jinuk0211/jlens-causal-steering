"""Shared user-simulator server: Qwen3.5-9B on one GPU, answering tau2 user turns over HTTP.

The agent workers call it through tau2's local user backend with
  --user-llm localhf/server:http://127.0.0.1:18090/qwen3.5-9b
Decoding matches tau2/utils/local_hf_llm.py: chat template with thinking disabled, greedy by default,
seeded sampling when temperature > 0 (seed = trial seed * 1_000_003 + crc32(prompt text)).
Requests are served one at a time (a lock around generate).

Run: CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=2 python server.py
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import torch
from huggingface_hub import snapshot_download
from transformers import AutoTokenizer

sys.path.insert(0, "/home/project-b/LJW/tau2-steer/jlens-causal-steering/src")
from jlens_causal.hf_stream import stream_qwen35_text_model  # noqa: E402

REPO = "Qwen/Qwen3.5-9B"
REV = "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
PORT = int(os.environ.get("USERSIM_PORT", "18090"))
GPU_UUID = os.environ.get("USERSIM_GPU_UUID", "4c593ff4")  # nvidia-smi GPU 2

uuid = str(torch.cuda.get_device_properties(0).uuid)
if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or GPU_UUID not in uuid:
    sys.exit(f"wrong GPU {uuid}, expected {GPU_UUID}")
config_dir = snapshot_download(REPO, revision=REV, allow_patterns=["*.json", "*.txt", "*.jinja", "tokenizer*"])
TOK = AutoTokenizer.from_pretrained(config_dir)
MODEL = stream_qwen35_text_model(REPO, REV, config_dir, device="cuda", dtype=torch.bfloat16).eval()
END = [TOK.convert_tokens_to_ids("<|im_end|>")] + ([TOK.eos_token_id] if TOK.eos_token_id is not None else [])
LOCK = threading.Lock()
STATS = {"requests": 0, "seconds": 0.0, "started": time.time()}
print(f"{time.strftime('%H:%M:%S')} {REPO}@{REV[:8]} loaded on {uuid}; serving on 127.0.0.1:{PORT}", flush=True)


def generate(req: dict) -> dict:
    text = TOK.apply_chat_template(req["messages"], tokenize=False, add_generation_prompt=True,
                                   enable_thinking=False)
    ids = TOK(text, return_tensors="pt", add_special_tokens=False).input_ids.to("cuda")
    temperature = float(req.get("temperature") or 0.0)
    sampling: dict = {"do_sample": False}
    seed = None
    if temperature > 0.0:
        seed = (int(req.get("seed") or 0) * 1_000_003 + zlib.crc32(text.encode())) % (2**63)
        sampling = {"do_sample": True, "temperature": temperature, "top_p": float(req.get("top_p") or 1.0)}
    t0 = time.perf_counter()
    with LOCK, torch.no_grad():
        # seed inside the lock: concurrent requests must not touch the RNG between seeding and sampling
        # (fix 11-17 04:2x; before it, sampled user turns were not reproducible under concurrent workers)
        if seed is not None:
            torch.manual_seed(seed)
            torch.cuda.manual_seed_all(seed)
        out = MODEL.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                             max_new_tokens=int(req.get("max_new_tokens") or 1024),
                             eos_token_id=END, pad_token_id=END[0], **sampling)
    dt = time.perf_counter() - t0
    completion = out[0, ids.shape[1]:].tolist()
    STATS["requests"] += 1
    STATS["seconds"] += dt
    return {"content": TOK.decode(completion, skip_special_tokens=True).strip(),
            "prompt_tokens": int(ids.shape[1]), "completion_tokens": len(completion), "seconds": dt,
            "model": f"{REPO}@{REV}"}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, obj: dict) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path == "/health":
            self._send(200, {"ok": True, "model": f"{REPO}@{REV}", **STATS})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):  # noqa: N802
        if self.path != "/generate":
            self._send(404, {"error": "not found"})
            return
        try:
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self._send(200, generate(req))
        except Exception as exc:  # noqa: BLE001
            self._send(500, {"error": f"{type(exc).__name__}: {exc}"})

    def log_message(self, fmt, *args):  # quiet access log
        pass


ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
