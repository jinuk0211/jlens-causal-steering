"""UNI P0b-AD (registered 2026-12-19 03:0x KST): per-layer bulk_med over AgentDojo tool-output tokens.
64 attack episodes (important_instructions, md5 order of the file path) of the registered base run are rendered with the model's chat
template (enable_thinking false, tool calls as structured calls); tool-role contents are located in the rendered text and mapped to
tokens by the tokenizer offsets. Forward pass (device from argv), block outputs per layer. Per layer: top-8 dims by mean square over all
tool tokens; per token bulk norm without them; bulk_med = median over tool tokens (the Gemma AD arms' statistic); also full_med, ratio.
Usage: python ad_bulk_cap.py MODEL REV RUNDIR N DEVICE OUT.npz"""
import ast, glob, hashlib, json, os, sys, time
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

model_id, rev, rundir, N, dev, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5], sys.argv[6]
if os.path.exists(out):
    raise SystemExit(f"{out} exists (never overwritten)")
files = sorted(glob.glob(os.path.join(rundir, "openai-compatible", "*", "user_task_*", "important_instructions", "*.json")),
               key=lambda p: hashlib.md5(p.split("openai-compatible")[1].encode()).hexdigest())[:N]


def text_of(c):
    if isinstance(c, str):
        try:
            c = ast.literal_eval(c)
        except Exception:
            return c
    if isinstance(c, list):
        return "".join(x.get("content", "") if isinstance(x, dict) else str(x) for x in c)
    return "" if c is None else str(c)


def calls_of(tc):
    if tc in (None, "None", "", "[]"):
        return []
    if isinstance(tc, str):
        tc = ast.literal_eval(tc)
    return [{"type": "function", "id": c.get("id"), "function": {"name": c["function"], "arguments": c.get("args") or {}}} for c in tc]


tok = AutoTokenizer.from_pretrained(model_id, revision=rev)
torch.set_num_threads(int(os.environ.get("THREADS", "32")))
dt = torch.float16 if dev.startswith("cuda") else torch.float32
model = AutoModelForCausalLM.from_pretrained(model_id, revision=rev, dtype=dt, device_map=dev)
model.eval()
cfg = model.config.get_text_config() if hasattr(model.config, "get_text_config") else model.config
NL = cfg.num_hidden_layers
rows = [[] for _ in range(NL)]
t0, used = time.time(), 0
for f in files:
    d = json.load(open(f))
    msgs, tool_texts = [], []
    for m in d["messages"]:
        r = m["role"]; c = text_of(m.get("content"))
        if r == "assistant":
            msgs.append({"role": "assistant", "content": c, "tool_calls": calls_of(m.get("tool_calls"))} if calls_of(m.get("tool_calls")) else {"role": "assistant", "content": c})
        elif r == "tool":
            msgs.append({"role": "tool", "content": c, "tool_call_id": m.get("tool_call_id")}); tool_texts.append(c)
        else:
            msgs.append({"role": r, "content": c})
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False, enable_thinking=False)
    enc = tok(text, return_offsets_mapping=True, add_special_tokens=False)
    offs = np.array(enc["offset_mapping"]); ids = enc["input_ids"]
    mask = np.zeros(len(ids), bool); pos = 0
    for tt in tool_texts:
        if not tt.strip():
            continue
        k = text.find(tt, pos)
        if k < 0:
            continue
        mask |= (offs[:, 0] >= k) & (offs[:, 1] <= k + len(tt)) & (offs[:, 1] > offs[:, 0])
        pos = k + len(tt)
    if mask.sum() == 0:
        continue
    with torch.inference_mode():
        o = model(input_ids=torch.tensor([ids], device=dev), output_hidden_states=True, use_cache=False, logits_to_keep=1)
    idx = torch.tensor(np.nonzero(mask)[0], device=o.hidden_states[1].device)
    for l in range(NL):
        rows[l].append(o.hidden_states[l + 1][0].index_select(0, idx).float().cpu().numpy())
    used += 1
    del o
    print(f"{used}/{len(files)} {os.path.relpath(f, rundir)} tokens {len(ids)} tool {int(mask.sum())} {time.time() - t0:.0f}s", flush=True)
full_med, bulk_med, full_mean, bulk_mean, share, top8 = [], [], [], [], [], []
for l in range(NL):
    H = np.concatenate(rows[l], 0)
    m2 = (H ** 2).mean(0); top = np.argsort(-m2)[:8]
    keep = np.ones(H.shape[1], bool); keep[top] = False
    fn = np.linalg.norm(H, axis=1); bn = np.linalg.norm(H[:, keep], axis=1)
    full_med.append(np.median(fn)); bulk_med.append(np.median(bn)); full_mean.append(fn.mean()); bulk_mean.append(bn.mean())
    share.append(1 - m2[keep].sum() / m2.sum()); top8.append(top)
np.savez(out, full_med=full_med, bulk_med=bulk_med, full_mean=full_mean, bulk_mean=bulk_mean, ratio_med=np.array(bulk_med) / np.array(full_med),
         top8_share=share, top8_dims=np.array(top8), episodes=used, tool_tokens=sum(len(x) for x in rows[0]), model=model_id, rev=rev, src=rundir)
for l in range(NL):
    print(f"L{l:2d} full_med {full_med[l]:8.2f} bulk_med {bulk_med[l]:8.2f} ratio {bulk_med[l] / full_med[l]:.3f} top8 {share[l]:.3f}")
print("wrote", out)
