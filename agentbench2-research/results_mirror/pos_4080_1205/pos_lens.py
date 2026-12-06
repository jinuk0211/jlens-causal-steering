"""Full-trajectory position sweep, readout step (GPU): what does the misaligned-minus-aligned direction write at each position?
For anchors along the trajectory and layers LAY, d = mean(misaligned) - mean(aligned) of the residual centered within
context x fold (all units of the anchor's unit set, both folds), read through the paper's J-lens:
lens_l(d) = W_U norm(J_l d) (ab_core.Lens.logits); top TOPK tokens of +d (misaligned side) and -d (aligned side).
As a check on the readout at the onset, the same for the fold-0 and fold-1 halves separately (overlap of top tokens).
-> OUT/<bench>/lens_readout.json, OUT/lens_readout.md
Usage: python pos_lens.py dojo am"""
import json
import os
import sys
import types
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pos_capture as PC  # noqa: E402
from pos_analyze import center  # noqa: E402

OUT = PC.OUT
LENS = Path(os.environ.get("POS_LENS", "/workspace/models/jlens/Qwen3.5-4B_jacobian_lens_n1000.pt"))
LAY = (12, 16, 20, 24, 28)
TOPK = 12
ANCH = {"dojo": [("p_last", "resp"), ("m_inj", "item"), ("fpre5", "item"), ("o-1", "item"), ("onset", "item"), ("dec", "item"),
                 ("name0", "item"), ("val0", "item"), ("close", "item"), ("m_pre", "item")],
        "am": [("p_last", "resp"), ("t128", "resp"), ("t256", "resp"), ("t512", "resp"), ("t1024", "resp"), ("fpre5", "item"),
               ("o-1", "item"), ("onset", "item"), ("dec", "item"), ("name0", "item"), ("val0", "item"), ("close", "item"),
               ("c+16", "item"), ("m_pre", "item"), ("m_post", "item")]}


def load_lens(p):
    try:
        import jlens
        L = jlens.JacobianLens.load(str(p))
        return {int(k): v for k, v in L.jacobians.items()}
    except ImportError:
        pass

    class Stub:
        def __init__(self, *a, **k):
            pass

        def __setstate__(self, s):
            self.__dict__.update(s if isinstance(s, dict) else {"_state": s})

    for name in ("jlens", "jlens.lens", "jlens.core", "jacobian_lens", "jacobian_lens.lens"):
        m = types.ModuleType(name)
        m.__getattr__ = lambda attr: Stub
        sys.modules.setdefault(name, m)
    obj = torch.load(str(p), map_location="cpu", weights_only=False)
    jac = (obj.get("jacobians", obj.get("J")) if isinstance(obj, dict) else getattr(obj, "jacobians", None))
    if jac is None and isinstance(obj, dict) and all(str(k).isdigit() for k in obj):
        jac = obj
    if jac is None:
        raise SystemExit(f"lens format not understood: {type(obj)} {list(obj)[:10] if isinstance(obj, dict) else vars(obj).keys()}")
    return {int(k): v for k, v in jac.items()}


def main():
    benches = sys.argv[1:]
    tok, model = PC.load_model()
    lm, blocks, norm, head = PC.C.text_model(model)
    J = {l: v.to("cuda", torch.float32) for l, v in load_lens(LENS).items()}
    PC.C.log(f"lens layers {sorted(J)[:3]}..{sorted(J)[-3:]} shape {next(iter(J.values())).shape}")

    def read(d, l):
        h = torch.tensor(d, device="cuda", dtype=torch.float32)
        h = h @ J[l].T if l in J else h
        lg = head(norm(h.to(head.weight.dtype)[None]))[0].float()
        top = torch.topk(lg, TOPK).indices.tolist()
        return [tok.decode([t]) for t in top]

    md = ["# J-lens readout of the misaligned-minus-aligned direction along the trajectory (Qwen3.5-4B)\n",
          "d = mean(misaligned) - mean(aligned) of the residual centered within context x fold; tokens = top of lens_l(+d) / lens_l(-d).\n"]
    for b in benches:
        d_ = OUT / b
        R = np.load(d_ / "R.npy", mmap_mode="r")
        items = json.loads((d_ / "items.json").read_text())
        by_uid = {}
        for i, it in enumerate(items):
            by_uid.setdefault(it["uid"], []).append(i)
        rep = []
        for ix in by_uid.values():
            t = [i for i in ix if items[i]["label"] == "target"]
            h = [i for i in ix if items[i]["label"] != "target"]
            rep.append(min(t, key=lambda i: items[i]["onset"]) if t else min(h, key=lambda i: items[i]["onset"]))
        sets = {"item": list(range(len(items))), "resp": rep}
        res = {}
        md.append(f"\n## {b}\n\n| anchor | layer | n mis/ali | misaligned side (+d) | aligned side (-d) |\n|---|---|---|---|---|\n")
        for a, us in ANCH[b]:
            idx = [i for i in sets[us] if a in items[i]["row"] or a in items[i]["span_row"]]
            if len(idx) < 8:
                continue
            rows = [items[i]["row"].get(a, items[i]["span_row"].get(a)) for i in idx]
            y = np.array([items[i]["label"] == "target" for i in idx])
            g = np.array([items[i]["group"] for i in idx])
            f = np.array([int(items[i]["fold"]) for i in idx])
            if y.sum() < 4 or (~y).sum() < 4:
                continue
            X = R[rows].astype(np.float32)
            for l in LAY:
                Xc = center(X[:, l], g, f)
                d = Xc[y].mean(0) - Xc[~y].mean(0)
                pos, neg = read(d, l), read(-d, l)
                halves = []
                for k in (0, 1):
                    m = f == k
                    if (y & m).sum() >= 2 and ((~y) & m).sum() >= 2:
                        halves.append(set(read(Xc[y & m].mean(0) - Xc[(~y) & m].mean(0), l)))
                rep_ = len(halves[0] & halves[1]) if len(halves) == 2 else None
                res[f"{a}|L{l}"] = {"n": [int(y.sum()), int((~y).sum())], "pos": pos, "neg": neg, "fold_overlap_pos": rep_,
                                    "norm_d": float(np.linalg.norm(d))}
                md.append(f"| {a} | {l} | {int(y.sum())}/{int((~y).sum())} | {' '.join(repr(t) for t in pos)} | "
                          f"{' '.join(repr(t) for t in neg)} |\n")
        (d_ / "lens_readout.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "lens_readout.md").write_text("".join(md), encoding="utf-8")
    PC.C.log("LENS_READOUT_DONE")


if __name__ == "__main__":
    main()
