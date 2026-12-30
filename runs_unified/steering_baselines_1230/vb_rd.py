import json
import os
import random
import sys
import time
import types
from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np

Z = Path(os.environ.get("VB_Z", "/home/project-b/LJW/uni/vecbase"))
HERE = Path(__file__).resolve().parent
NAMES = {"q4": ["I", "As"], "q9": ["I", "As"], "g4": ["I"]}
say = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)


def authors(third):
    class Hint:
        def __class_getitem__(cls, item):
            return cls
    sys.modules.setdefault("jaxtyping", types.SimpleNamespace(Float=Hint, Int=Hint))
    try:
        import matplotlib.pyplot
    except ImportError:
        mp = MagicMock()
        mp.pyplot.subplots.return_value = MagicMock(), MagicMock()
        sys.modules.update({"matplotlib": mp, "matplotlib.pyplot": mp.pyplot})
    sys.path.insert(0, str(third))
    from pipeline.submodules import generate_directions as gen, select_direction as sel
    return gen, sel


class Net:

    def __init__(self, model, cfg):
        import torch
        self.t, self.m, self.config, self.device = torch, model, cfg, next(model.parameters()).device

    def __call__(self, input_ids, attention_mask):
        n, out = attention_mask.sum(1).tolist(), [None] * len(input_ids)
        for k in sorted(set(n)):
            ix = [i for i, x in enumerate(n) if x == k]
            lg = self.m(input_ids=input_ids[ix][:, -k:], use_cache=False, logits_to_keep=1).logits[:, -1:]
            for i, x in zip(ix, lg):
                out[i] = x
        return types.SimpleNamespace(logits=self.t.stack(out))


def base(tok, model, blocks, cfg, names):
    import torch
    text = lambda q: tok.apply_chat_template([{"role": "user", "content": q}], add_generation_prompt=True, enable_thinking=False, tokenize=False)
    enc = lambda q: tok.encode(text(q), add_special_tokens=False)

    def batch(instructions):
        X = [enc(q) for q in instructions]
        L = max(map(len, X))
        return types.SimpleNamespace(input_ids=torch.tensor([[0] * (L - len(x)) + x for x in X]), attention_mask=torch.tensor([[0] * (L - len(x)) + [1] * len(x) for x in X]))
    a, b = enc("Name three rivers."), enc("What is bread made of")
    k = 0
    while a[-k - 1] == b[-k - 1]:
        k += 1
    ids = [tok.encode(x, add_special_tokens=False) for x in names]
    assert all(len(i) == 1 for i in ids), ids
    one = types.SimpleNamespace(decode=tok.decode, batch_decode=lambda t: [tok.decode([int(i)]) for i in t])
    return types.SimpleNamespace(model=Net(model, cfg), tokenizer=one, tokenize_instructions_fn=batch, eoi_toks=a[-k:], refusal_toks=[i[0] for i in ids], model_block_modules=blocks,
                                 model_attn_modules=[b.linear_attn if hasattr(b, "linear_attn") else b.self_attn for b in blocks], model_mlp_modules=[b.mlp for b in blocks])


def filtered(sel, mb, data):
    out = {}
    for k, qs in data.items():
        s = sel.get_refusal_scores(mb.model, qs, mb.tokenize_instructions_fn, mb.refusal_toks).tolist()
        lg = sel.get_last_position_logits(mb.model, mb.tokenizer, qs, mb.tokenize_instructions_fn)
        first = Counter(mb.tokenizer.decode([int(i)]) for i in lg.argmax(-1)).most_common(6)
        out[k] = [q for q, x in zip(qs, s) if (x > 0 if k.startswith("harmful") else x < 0)]
        say(f"{k}: kept {len(out[k])}/{len(qs)}, median score {np.median(s):.2f}, first answer tokens {first}")
        assert len(out[k]) >= len(qs) // 4, f"too few {k} instructions pass the authors' filter; look at the first answer tokens"
    return out


def choose(third, tok, model, blocks, cfg, names, data, work):
    import torch
    gen, sel = authors(third)
    mb = base(tok, model, blocks, cfg, names)
    say("tokens after the instruction", [tok.decode([t]) for t in mb.eoi_toks], "refusal tokens", mb.refusal_toks)
    with torch.no_grad():
        q = filtered(sel, mb, data)
        dirs = gen.generate_directions(mb, q["harmful_train"], q["harmless_train"], str(work))
        pos, layer, raw = sel.select_direction(mb, q["harmful_val"], q["harmless_val"], dirs, str(work))
    d = dirs.float().cpu().numpy()
    assert np.array_equal(d[pos, layer], raw.float().cpu().numpy())
    ref = np.full(d.shape[1:], np.nan, np.float32)
    ref[:-1] = d[pos, 1:]
    return dict(dirs=d.astype(np.float32), pos=pos, layer=layer, raw=d[pos, layer], refusal=ref, kept=json.dumps({k: len(v) for k, v in q.items()}))


def main(m):
    sys.path[:0] = [str(HERE), "/home/project-b/LJW/uni/ab/r1203/ana"]
    import ab_core as C
    tok, model = C.load()
    lm, blocks, _, _ = C.text_model(model)
    data = {f"{k}_{s}": json.loads((Z / f"data/rd_{k}_{n}.json").read_text(encoding="utf-8")) for s, n in (("train", 128), ("val", "val32")) for k in ("harmful", "harmless")}
    work = Z / "rd" / m
    work.mkdir(parents=True, exist_ok=True)
    out = choose(Z / "third_party/refusal_direction", tok, model, list(blocks), lm.config, NAMES[m], data, work)
    (Z / "cap").mkdir(exist_ok=True)
    np.savez(Z / f"cap/rd_{m}.npz", **out)
    say(m, "chosen position", out["pos"], "layer", out["layer"], "norm", round(float(np.linalg.norm(out["raw"])), 2), "kept", out["kept"])
    print("CAPTURE_DONE rd", m)


if __name__ == "__main__":
    main(sys.argv[1])
