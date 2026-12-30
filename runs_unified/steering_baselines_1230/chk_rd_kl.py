import json
import sys
import numpy as np
import torch
import vb_rd as R
sys.path.insert(0, "/home/project-b/LJW/uni/ab/r1203/ana")
import ab_core as C
m, prec = sys.argv[1:3]
tok, model = C.load()
if prec == "fp32":
    model = model.float()
lm, blocks, _, _ = C.text_model(model)
gen, sel = R.authors(R.Z / "third_party/refusal_direction")
mb = R.base(tok, model, list(blocks), lm.config, R.NAMES[m])
qs = json.loads((R.Z / "data/rd_harmless_val32.json").read_text())[:16]
dirs = torch.load(R.Z / f"rd/{m}/mean_diffs.pt").float()
from pipeline.utils.hook_utils import get_direction_ablation_input_pre_hook as pre, get_direction_ablation_output_hook as post
get = lambda a, b: sel.get_last_position_logits(mb.model, mb.tokenizer, qs, mb.tokenize_instructions_fn, fwd_pre_hooks=a, fwd_hooks=b, batch_size=32)
with torch.no_grad():
    p0 = get([], [])
    print(prec, "same run twice", round(sel.kl_div_fn(p0, get([], []), mask=None).mean().item(), 4))
    g = torch.Generator().manual_seed(0)
    cand = {f"random {i}": torch.randn(dirs.shape[-1], generator=g) for i in range(3)}
    cand |= {f"pos {p} layer {l}": dirs[p, l] for p, l in ((-1, 3), (-5, 18), (-5, 19), (-1, 20), (-2, 20))}
    for k, d in cand.items():
        v = d.to(next(model.parameters()).device)
        a = [(b, pre(direction=v)) for b in mb.model_block_modules]
        b = [(x, post(direction=v)) for x in mb.model_attn_modules + mb.model_mlp_modules]
        u = (d / d.norm()).abs()
        print(prec, k, "KL", round(sel.kl_div_fn(p0, get(a, b), mask=None).mean().item(), 3), "largest unit share", round(float(u.max() ** 2), 3), "unit", int(u.argmax()), flush=True)
