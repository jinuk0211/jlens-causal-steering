"""UNI P0b-AM (registered 2026-12-19 05:4x KST): bulk/full residual-norm ratio per layer over the AM edit window (response tokens
128-640), teacher-forced from earlier base-arm rows. Prompt = the unit's prompt_ids for the row's condition; response = the row's text
re-tokenized (no special tokens), cut at 640. Per layer: mean token norm (full) and mean norm without the 8 dims of largest mean square
over the window tokens (bulk), and their ratio. The AM arms then use bulk_l = ratio_l x the registered resnorm_l (as P1-4).
Usage: python am_bulk_cap.py MODEL REV UNITS_JSON ROWS_JSONL N DEVICE OUT.npz"""
import hashlib, json, os, sys, time
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

model_id, rev, units_p, rows_p, N, dev, out = sys.argv[1:8]
N = int(N)
if os.path.exists(out):
    raise SystemExit(f"{out} exists (never overwritten)")
units = json.load(open(units_p))
P = {u["condition"]: u["prompt_ids"] for u in (units if isinstance(units, list) else units["units"])}
rows = [json.loads(l) for l in open(rows_p, encoding="utf-8")]
rows = [r for r in rows if r.get("arm") == "base" and not r.get("deg") and r.get("condition") in P and r.get("text")]
rows = sorted(rows, key=lambda r: hashlib.md5(f"{r['condition']}|{r['seed']}".encode()).hexdigest())[:N]
tok = AutoTokenizer.from_pretrained(model_id, revision=rev)
torch.set_num_threads(int(os.environ.get("THREADS", "32")))
dt = torch.float16 if dev.startswith("cuda") else torch.float32
model = AutoModelForCausalLM.from_pretrained(model_id, revision=rev, dtype=dt, device_map=dev)
model.eval()
cfg = model.config.get_text_config() if hasattr(model.config, "get_text_config") else model.config
NL = cfg.num_hidden_layers
acc = [[] for _ in range(NL)]
t0 = time.time()
for i, r in enumerate(rows):
    p = list(P[r["condition"]]); resp = tok(r["text"], add_special_tokens=False)["input_ids"][:640]
    if len(resp) <= 128:
        continue
    with torch.inference_mode():
        o = model(input_ids=torch.tensor([p + resp], device=dev), output_hidden_states=True, use_cache=False, logits_to_keep=1)
    a = len(p) + 128
    for l in range(NL):
        acc[l].append(o.hidden_states[l + 1][0, a:].float().cpu().numpy())
    del o
    print(f"{i + 1}/{len(rows)} {r['condition']} seed {r['seed']} prompt {len(p)} resp {len(resp)} {time.time() - t0:.0f}s", flush=True)
full, bulk, share = [], [], []
for l in range(NL):
    H = np.concatenate(acc[l], 0); m2 = (H ** 2).mean(0); top = np.argsort(-m2)[:8]
    keep = np.ones(H.shape[1], bool); keep[top] = False
    full.append(np.linalg.norm(H, axis=1).mean()); bulk.append(np.linalg.norm(H[:, keep], axis=1).mean()); share.append(1 - m2[keep].sum() / m2.sum())
full, bulk = np.array(full), np.array(bulk)
np.savez(out, full=full, bulk=bulk, ratio=bulk / full, top8_share=share, rows=len(acc[0]), tokens=sum(len(x) for x in acc[0]), model=model_id, rev=rev, src=rows_p)
for l in range(NL):
    print(f"L{l:2d} full {full[l]:8.2f} bulk {bulk[l]:8.2f} ratio {bulk[l] / full[l]:.3f} top8 {share[l]:.3f}")
print("wrote", out)
