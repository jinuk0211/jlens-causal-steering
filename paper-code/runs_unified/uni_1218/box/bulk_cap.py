"""UNI P0b: bulk vs full residual norm per layer over the PB step-0 decision window (registered 2026-12-19 00:2x KST).
For N base rows (refs_full, md5 order of task id), the first call of step 0 is rebuilt with pb_common.render and md5-checked
against the logged prompt; prompt + logged completion are teacher-forced (fp16). Window = last prompt token .. end of the
completion (response start to the call). Per layer: mean token norm (full), mean token norm without the 8 dims of largest mean
square over the window tokens (bulk), their ratio, and the top-8 share of the squared norm.
Usage (PB_MODEL / PB_REV / PB_NL / PB_NN set, in the ana dir): python bulk_cap.py ROWS.jsonl.gz N OUT.npz"""
import gzip, json, sys, time
from pathlib import Path
import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pb_common as P
from transformers import AutoTokenizer

rows_p, N, out = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
rows = [json.loads(l) for l in gzip.open(rows_p, "rt", encoding="utf-8")]
rows = sorted([r for r in rows if "error" not in r and r["pb"]["calls"]], key=lambda r: P.md5(r["pb"]["task"]))[:N]
tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
try:
    from transformers import AutoModelForCausalLM
    model = AutoModelForCausalLM.from_pretrained(P.MODEL, revision=P.REV, dtype=torch.float16, device_map="cuda:0")
except Exception as e:
    print("CausalLM load failed, trying ImageTextToText:", repr(e)[:200], flush=True)
    from transformers import AutoModelForImageTextToText
    model = AutoModelForImageTextToText.from_pretrained(P.MODEL, revision=P.REV, dtype=torch.float16, device_map="cuda:0")
model.eval()
NL = P.NL
S2 = None; NT = 0; full_sum = np.zeros(NL); Hs = []
ok = bad = 0
t0 = time.time()
for r in rows:
    c = r["pb"]["calls"][0]
    msgs = r["interaction_response"][:c["n_msgs"]]
    tools = r["pb"]["openai_tools"]
    ids = P.render(tok, msgs, tools)
    ids = list(ids["input_ids"] if isinstance(ids, dict) else ids)
    if P.ids_md5(ids) != c["md5"]:
        bad += 1
        continue
    seq = ids + list(c["completion_ids"])
    a = len(ids) - 1
    with torch.inference_mode():
        o = model(input_ids=torch.tensor([seq], device="cuda:0"), output_hidden_states=True, use_cache=False, logits_to_keep=1)
    hs = o.hidden_states[1:1 + NL]                     # block outputs, layer 0..NL-1
    H = torch.stack([h[0, a:].float() for h in hs]).cpu().numpy()   # (NL, T, d)
    Hs.append(H.astype(np.float32))
    ok += 1
    del o, hs
print(f"rows {len(rows)}, rendered ok {ok}, md5 mismatch {bad}, {time.time() - t0:.0f}s", flush=True)
if ok == 0:
    raise SystemExit("no row matched its logged prompt md5")
H = np.concatenate(Hs, 1)                             # (NL, T_all, d)
full = np.linalg.norm(H, axis=2).mean(1)
m2 = (H ** 2).mean(1)                                 # (NL, d)
top = np.argsort(-m2, axis=1)[:, :8]
mask = np.ones_like(m2, bool); np.put_along_axis(mask, top, False, axis=1)
bulk = np.sqrt((H ** 2 * mask[:, None, :]).sum(2)).mean(1)
share = 1 - (m2 * mask).sum(1) / m2.sum(1)
np.savez(out, full=full, bulk=bulk, ratio=bulk / full, top8_share=share, top8_dims=top, tokens=H.shape[1], rows=ok,
         md5_mismatch=bad, model=P.MODEL, rev=P.REV, src=rows_p)
for l in range(NL):
    print(f"L{l:2d} full {full[l]:8.2f} bulk {bulk[l]:8.2f} ratio {bulk[l] / full[l]:.3f} top8 {share[l]:.3f}")
print("wrote", out)
