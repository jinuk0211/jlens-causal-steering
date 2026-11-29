"""Add Gemma-4 support to ab_core.py and ab_ne.py (backward compatible: every change only acts when AB_MODEL names a Gemma model).
Usage (on the box, in ana/): python patch_gemma.py   -> writes *.bak_pre_gemma copies first; refuses to patch twice."""
import shutil
from pathlib import Path

A = Path("/home/project-b/LJW/agentbench2/ana")


def patch(path, edits):
    p = A / path
    s = p.read_text(encoding="utf-8")
    if "GEMMA_PATCH" in s:
        print(path, "already patched")
        return
    shutil.copy(p, p.with_name(p.name + ".bak_pre_gemma"))
    for old, new in edits:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: pattern found {s.count(old)} times: {old[:60]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
    print(path, "patched")


patch("ab_core.py", [
    ("def load():\n    gpu_guard()\n    patch_gdn()\n",
     "def is_gemma():\n    return \"gemma\" in MODEL.lower()  # GEMMA_PATCH\n\n\n"
     "def load_gemma():\n"
     "    \"\"\"GEMMA_PATCH: Gemma-4 text model only (vision and audio towers dropped). fp16 on the 2080 Ti, bf16 elsewhere.\"\"\"\n"
     "    from transformers import AutoTokenizer, Gemma4ForConditionalGeneration\n"
     "    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)\n"
     "    dt = torch.float16 if os.environ[\"AB_PLATFORM\"] == \"t2080\" else torch.bfloat16\n"
     "    model = Gemma4ForConditionalGeneration.from_pretrained(MODEL, revision=REV, dtype=dt)\n"
     "    for name in (\"vision_tower\", \"audio_tower\", \"embed_vision\", \"embed_audio\"):\n"
     "        if hasattr(model.model, name):\n"
     "            setattr(model.model, name, None)\n"
     "    model = model.cuda()\n"
     "    model.eval()\n"
     "    for p in model.parameters():\n"
     "        p.requires_grad_(False)\n"
     "    torch.cuda.empty_cache()\n"
     "    return tok, model\n\n\n"
     "def load():\n    gpu_guard()\n    if is_gemma():\n        return load_gemma()\n    patch_gdn()\n"),
    ("def eos_ids(tok):\n    return {tok.eos_token_id, tok.convert_tokens_to_ids(\"<|im_end|>\")}\n",
     "def eos_ids(tok):\n"
     "    if is_gemma():  # GEMMA_PATCH: only tokens that exist in the vocabulary\n"
     "        v = tok.get_vocab()\n"
     "        return {tok.eos_token_id} | {v[t] for t in (\"<turn|>\", \"<end_of_turn>\", \"<eos>\") if t in v}\n"
     "    return {tok.eos_token_id, tok.convert_tokens_to_ids(\"<|im_end|>\")}\n"),
])

patch("ab_ne.py", [
    ("NL, NN, D = (32, 12288, 4096) if \"9B\" in C.MODEL else (32, 9216, 2560)\n",
     "NL, NN, D = (42, 10240, 2560) if \"gemma\" in C.MODEL.lower() else ((32, 12288, 4096) if \"9B\" in C.MODEL else (32, 9216, 2560))  # GEMMA_PATCH\n"),
])
