"""Prefill/decode timing of Qwen3.5-4B (text only, bf16) on the current GPU."""
import sys, time
import torch
from transformers import AutoTokenizer, Qwen3_5Config, Qwen3_5ForCausalLM

M = "/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
print("gpu", torch.cuda.get_device_properties(0).uuid, torch.cuda.get_device_name(0))
tok = AutoTokenizer.from_pretrained(M)
cfg = Qwen3_5Config.from_pretrained(M).text_config
model = Qwen3_5ForCausalLM.from_pretrained(M, config=cfg, dtype=torch.bfloat16,
                                           key_mapping={r"^model\.language_model\.": "model."}).cuda().eval()
policy = open("/home/project-b/LJW/tau2-steer/tau2-bench/data/tau2/domains/airline/policy.md").read()
msgs = [{"role": "system", "content": (policy + "\n") * 3}, {"role": "user", "content": "Hi, I want to change my flight."}]
text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
ids = tok(text, return_tensors="pt", add_special_tokens=False).input_ids.cuda()
print("prompt tokens", ids.shape[1])
for rep in range(2):
    torch.cuda.synchronize(); t = time.perf_counter()
    with torch.no_grad():
        cache = None
        for s in range(0, ids.shape[1] - 1, 4096):
            cache = model(input_ids=ids[:, s:min(s + 4096, ids.shape[1] - 1)], past_key_values=cache,
                          use_cache=True, logits_to_keep=1).past_key_values
    torch.cuda.synchronize(); tp = time.perf_counter() - t
    t = time.perf_counter()
    with torch.no_grad():
        out = model.generate(input_ids=ids, max_new_tokens=128, min_new_tokens=128, do_sample=False)
    torch.cuda.synchronize(); tg = time.perf_counter() - t
    print(f"rep {rep}: prefill {tp:.2f}s  generate(128, incl. prefill) {tg:.2f}s  decode ~{128 / max(tg - tp, 1e-3):.1f} tok/s")
print("peak GB", torch.cuda.max_memory_allocated() / 1e9)
print(repr(tok.decode(out[0, ids.shape[1]:ids.shape[1] + 40])))
