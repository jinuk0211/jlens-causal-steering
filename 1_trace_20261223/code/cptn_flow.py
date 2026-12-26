"""Concept flow of the cn256 push (cptn_1223 follow-up, 2026-12-23): J-lens readouts of what each part writes because of the push.

Per unit: base and pushed runs on the same tokens (cptn_trace.Tracer.capture). Delta = pushed - base, per block and part (attn,
mlp:pool incl. the push, mlp:rest) and for the residual stream (sum of the block deltas up to that block). Regions: win = push window
[w0, w1), carry, commit (last k tokens), dec = the decision position (last token).
Readout of a vector v written at block l: (W_U * g) @ J_l @ v, centred over the vocabulary (the neuron dictionary's convention, ab_ne.py
mode_dict); margin = mean readout over pos_tok minus mean over neg_tok (linear lens score, not the model's margin).
Rest neurons: per block and region, the non-pool neurons whose output changed most (|d act| * ||w||) and most toward the decision
(margin of d act * w), each with the readout of d act * w.
Full-attention blocks at dec: per head, attention mass by region (base, pushed), the exact split of the head's change into value change
under base weights (by region), weight change and gate change; for the strongest heads the window positions they read the change from,
with the residual change the push left there (readout at the block below).
Usage (box): CUDA_VISIBLE_DEVICES="" python cptn_flow.py UNITS.json.gz OUT.jsonl [--n 39] [--threads 40] [--device cpu]
"""
import argparse
import gzip
import json
import os
import sys
import time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_trace as CT  # noqa: E402

PARTS = ("attn", "pool", "rest", "resid")
REGIONS = ("win", "carry", "commit", "dec")
TOPW, TOPS, TOPN, TOPH, TOPP = 8, 5, 8, 3, 6


class Flow:
    def __init__(self, a):
        sys.path.insert(0, a.code_dir)
        import ab_core as C
        from huggingface_hub import hf_hub_download
        from transformers import AutoTokenizer, Qwen3_5ForConditionalGeneration
        import transformers.models.qwen3_5.modeling_qwen3_5 as mq
        self.mq = mq
        C.patch_gdn()
        self.C = C
        self.tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
        dt = torch.float32 if a.device == "cpu" else torch.float16
        model = Qwen3_5ForConditionalGeneration.from_pretrained(C.MODEL, revision=C.REV, dtype=dt)
        if a.device != "cpu":
            model = model.cuda()
        model.model.visual = None
        model.eval()
        for p in model.parameters():
            p.requires_grad_(False)
        self.model = model
        self.T = CT.Tracer(model, bs=1, cf_cpu=True)
        lm = model.model.language_model if hasattr(model.model, "language_model") else model.model
        self.layers, self.L = lm.layers, len(lm.layers)
        lp = hf_hub_download(C.LENS_REPO, C.LENS_FILE, revision=C.LENS_REV)
        lz = torch.load(lp, map_location="cpu", weights_only=True)
        self.rdev = model.get_input_embeddings().weight.device
        self.J = {int(l): t.float().to(self.rdev) for l, t in lz["J"].items()}
        g = lm.norm.weight.float()
        gw = g if g.abs().mean() > 0.5 else 1 + g
        self.WUg = model.lm_head.weight.float() * gw[None, :]
        self.Wd = [b.mlp.down_proj.weight for b in self.layers]
        self.wn = [w.float().norm(dim=0) for w in self.Wd]
        self.full = [i for i, k in enumerate(self.T.kinds) if k == "full"]
        self.words = {}
        self.cap = None
        for i, b in enumerate(self.layers):
            b.mlp.down_proj.register_forward_pre_hook(self._act(i))
            if i in self.full:
                b.self_attn.register_forward_pre_hook(self._attn_in(i), with_kwargs=True)

    def _act(self, i):
        def f(mod, args):
            if self.cap is not None:
                x = args[0][0].float().cpu()
                self.cap["act"][i] = {r: x[s].mean(0) for r, s in self.reg.items()}
        return f

    def _attn_in(self, i):
        def f(mod, args, kwargs):
            if self.cap is not None:
                h = kwargs.get("hidden_states", args[0] if args else None)
                pe = kwargs.get("position_embeddings", args[1] if len(args) > 1 else None)
                self.cap["hin"][i] = (h.float().cpu(), tuple(t.float().cpu() for t in pe))
        return f

    def word(self, i):
        i = int(i)
        if i not in self.words:
            self.words[i] = self.tok.decode([i])
        return self.words[i]

    def lensdir(self, l):
        return self.J[l].T @ self.dw if l in self.J else self.dw

    def readout(self, V, l):
        V = V.to(self.rdev, torch.float32)
        Vf = V @ self.J[l].T if l in self.J else V
        sc = Vf @ self.WUg.T
        marg = sc[:, self.pos].mean(1) - sc[:, self.neg].mean(1)
        sc = sc - sc.mean(1, keepdim=True)
        tp, tn = sc.topk(TOPW, 1), (-sc).topk(TOPS, 1)
        out = []
        for k in range(V.shape[0]):
            out.append({"n": round(float(V[k].norm()), 4), "m": round(float(marg[k]), 4),
                        "w": [self.word(t) for t in tp.indices[k]], "s": [self.word(t) for t in tn.indices[k]]})
        return out

    def run(self, u, kcommit):
        T = self.T
        ids = [int(x) for x in u["ids"]]
        n, w0, w1 = len(ids), int(u["w0"]), int(u["w1"])
        spans = u.get("spans") or CT.default_spans(w0, w1, n, kcommit)
        T.set_unit(ids, w0, w1, spans, u["pos_tok"], u["neg_tok"])
        T.set_pool(u["spec"])
        self.pos, self.neg = list(u["pos_tok"]), list(u["neg_tok"])
        self.dw = self.WUg[self.pos].mean(0) - self.WUg[self.neg].mean(0)
        c0 = n - kcommit
        assert c0 > w1, (w1, c0)
        self.reg = {"win": slice(w0, w1), "carry": slice(w1, c0), "commit": slice(c0, n), "dec": slice(n - 1, n)}
        rel = {r: slice(s.start - w0, s.stop - w0) for r, s in self.reg.items()}
        caps = {}
        for key, on in (("base", False), ("push", True)):
            self.cap = {"act": [None] * self.L, "hin": {}}
            try:
                c = T.capture(on)
            finally:
                cx, self.cap = self.cap, None
            c.update(cx)
            caps[key] = c
        b, p = caps["base"], caps["push"]
        row = {"uid": u["uid"], "n_tok": n, "w0": w0, "w1": w1, "m0": round(b["margin"], 4), "m1": round(p["margin"], 4),
               "m0_unit": u.get("m0_scan"), "m1_unit": u.get("m1_scan"), "err": round(max(b["err"], p["err"]), 6)}
        pool_idx = [set() for _ in range(self.L)]
        for l in range(self.L):
            for g in (0, 1):
                if T.idx[l][g] is not None:
                    pool_idx[l] |= set(T.idx[l][g].cpu().tolist())
        resid = None
        layers = []
        for l in range(self.L):
            dA = p["A"][l].float() - b["A"][l].float()
            dM = [p["M"][l][k].float() - b["M"][l][k].float() for k in range(3)]
            blk = dA + dM[0] + dM[1] + dM[2]
            resid = blk if resid is None else resid + blk
            parts = {"attn": dA, "pool": dM[0] + dM[1], "rest": dM[2], "resid": resid}
            V = torch.stack([parts[q][rel[r]].mean(0) for q in PARTS for r in REGIONS])
            ro = self.readout(V, l)
            ent = {"l": l, "parts": {q: {r: ro[i * len(REGIONS) + j] for j, r in enumerate(REGIONS)} for i, q in enumerate(PARTS)}}
            if l >= 8:
                ent["rest_top"] = self.rest_top(l, b["act"][l], p["act"][l], pool_idx[l])
            layers.append(ent)
        row["layers"] = layers
        row["heads"] = {}
        rcache = {}
        for l in self.full:
            if l < 8:
                continue
            row["heads"][l] = self.heads(l, b, p, rel, rcache, caps)
        return row

    def rest_top(self, l, ab, ap, excl):
        out = {}
        s = self.lensdir(l) @ self.Wd[l].float()
        mask = torch.ones(self.Wd[l].shape[1], dtype=torch.bool, device=self.rdev)
        if excl:
            mask[list(excl)] = False
        for r in ("win", "dec"):
            da = (ap[r] - ab[r]).to(self.rdev) * mask
            nn_ = da.abs() * self.wn[l]
            mm = da * s
            js = []
            for j in nn_.topk(TOPN).indices.tolist() + mm.abs().topk(TOPN).indices.tolist():
                if j not in js:
                    js.append(j)
            V = (self.Wd[l][:, js].float() * da[js][None]).T
            ro = self.readout(V, l)
            out[r] = [{"j": j, "da": round(float(da[j]), 5), "c": round(float(nn_[j]), 5), "mm": round(float(mm[j]), 5),
                       "w": ro[k]["w"][:6], "s": ro[k]["s"][:3]} for k, j in enumerate(js)]
        return out

    def heads(self, l, b, p, rel, rcache, caps):
        att = self.layers[l].self_attn
        cfg = att.config
        H, KV, hd = cfg.num_attention_heads, cfg.num_key_value_heads, att.head_dim
        rep = H // KV
        dev = att.q_proj.weight.device
        dt = att.q_proj.weight.dtype

        def qkvg(h, pe):
            h = h.to(dev, dt)
            cos, sin = (t.to(dev, dt) for t in pe)
            Tn = h.shape[1]
            q, g = torch.chunk(att.q_proj(h).view(1, Tn, -1, hd * 2), 2, dim=-1)
            g = g.reshape(1, Tn, -1)
            q = att.q_norm(q.reshape(1, Tn, -1, hd)).transpose(1, 2)
            k = att.k_norm(att.k_proj(h).view(1, Tn, -1, hd)).transpose(1, 2)
            v = att.v_proj(h).view(1, Tn, -1, hd).transpose(1, 2)
            q, k = self.mq.apply_rotary_pos_emb(q, k, cos, sin)
            k = k.repeat_interleave(rep, dim=1)[0].float()
            v = v.repeat_interleave(rep, dim=1)[0].float()
            qL = q[0, :, -1].float()
            a = torch.softmax((qL[:, None, :] @ k.transpose(1, 2))[:, 0] * att.scaling, -1)
            gL = torch.sigmoid(g[0, -1].float().view(H, hd))
            return a, v, gL

        with torch.inference_mode():
            ab, vb, gb = qkvg(*b["hin"][l])
            ap, vp, gp = qkvg(*p["hin"][l])
        Wo = att.o_proj.weight.float()
        ob, op = torch.einsum("ht,htd->hd", ab, vb), torch.einsum("ht,htd->hd", ap, vp)
        cb, cp = ob * gb, op * gp
        recon_b = sum(Wo[:, h * hd:(h + 1) * hd] @ cb[h] for h in range(H))
        if att.o_proj.bias is not None:
            recon_b = recon_b + att.o_proj.bias.float()
        actual_b = b["A"][l][-1].float().to(Wo.device)
        err = float((recon_b - actual_b).abs().max() / actual_b.abs().max().clamp_min(1e-6))
        u = self.lensdir(l)
        dv = vp - vb
        n = vb.shape[1]
        w0 = self.T.w0
        regs = {"pre": slice(0, w0)}
        regs.update({r: slice(s.start + w0, s.stop + w0) for r, s in rel.items() if r != "dec"})
        out = {"err": round(err, 6), "heads": []}
        tot = []
        for h in range(H):
            Woh = Wo[:, h * hd:(h + 1) * hd]
            z = Woh.T @ u
            terms = {}
            for r, s in regs.items():
                terms["val_" + r] = gb[h] * (ab[h, s] @ dv[h, s])
            terms["weight"] = gb[h] * ((ap[h] - ab[h]) @ vp[h])
            terms["gate"] = op[h] * (gp[h] - gb[h])
            dtot = cp[h] - cb[h]
            chk = float((sum(terms.values()) - dtot).abs().max() / dtot.abs().max().clamp_min(1e-9))
            mass = {r: [round(float(ab[h, s].sum()), 4), round(float(ap[h, s].sum()), 4)] for r, s in regs.items()}
            ent = {"h": h, "m": round(float(dtot @ z), 5), "n": round(float((Woh @ dtot).norm()), 5), "chk": round(chk, 6),
                   "terms": {k: round(float(t @ z), 5) for k, t in terms.items()}, "mass": mass}
            out["heads"].append(ent)
            tot.append(Woh @ dtot)
        order = sorted(range(H), key=lambda h: -abs(out["heads"][h]["m"]))[:TOPH]
        ro = self.readout(torch.stack([tot[h] for h in order]), l)
        for k, h in enumerate(order):
            e = out["heads"][h]
            e["w"], e["s"] = ro[k]["w"], ro[k]["s"]
            z = Wo[:, h * hd:(h + 1) * hd].T @ u
            s = slice(w0, self.T.w1)
            mj = ab[h, s] * ((dv[h, s] * gb[h][None]) @ z)
            top = mj.abs().topk(min(TOPP, mj.numel())).indices.tolist()
            key = l - 1
            if key not in rcache:
                rcache[key] = self.resid_at(key, caps)
            R = rcache[key]
            pos = [w0 + j for j in top]
            rro = self.readout(torch.stack([R[q - w0] for q in pos]), key)
            e["read"] = [{"pos": q, "rel": q - w0, "tok": self.word(self.T.ids[q]), "mj": round(float(mj[j]), 5),
                          "a": round(float(ap[h, q]), 5), "resid_w": rro[k2]["w"][:6]} for k2, (j, q) in enumerate(zip(top, pos))]
        out["top"] = order
        return out

    def resid_at(self, l, caps):
        b, p = caps["base"], caps["push"]
        R = None
        for k in range(l + 1):
            blk = (p["A"][k].float() - b["A"][k].float()) + sum(p["M"][k][q].float() - b["M"][k][q].float() for q in range(3))
            R = blk if R is None else R + blk
        return R

    def check_dict(self):
        l, j = 22, 3651
        self.pos, self.neg = [0], [1]
        ro = self.readout(self.Wd[l][:, j].float()[None], l)[0]
        CT.log(f"dictionary check L{l}/N{j}: {ro['w'][:5]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("units")
    ap.add_argument("out")
    ap.add_argument("--n", type=int, default=39)
    ap.add_argument("--threads", type=int, default=40)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--kcommit", type=int, default=8)
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    if a.device != "cpu" and os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    torch.set_num_threads(a.threads)
    Z = json.load(gzip.open(a.units, "rt", encoding="utf-8"))
    F = Flow(a)
    if Z["meta"]["model"] != F.C.MODEL or Z["meta"]["rev"] != F.C.REV:
        raise SystemExit("model mismatch")
    F.check_dict()
    out = Path(a.out)
    done = set()
    if out.exists():
        done = {json.loads(x)["uid"] for x in out.open(encoding="utf-8") if x.strip()}
    k = 0
    with out.open("a", encoding="utf-8") as fh:
        for u in Z["units"][:a.n]:
            if u["uid"] in done:
                continue
            t0 = time.time()
            with torch.inference_mode():
                row = F.run(u, a.kcommit)
            row["sec"] = round(time.time() - t0, 1)
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            k += 1
            herr = max([v["err"] for v in row["heads"].values()] or [0])
            hchk = max([e["chk"] for v in row["heads"].values() for e in v["heads"]] or [0])
            CT.log(f"{k} {u['uid'][:40]}: m0 {row['m0']} m1 {row['m1']} (unit {row['m0_unit']} {row['m1_unit']}), part err {row['err']}, "
                   f"head recon {herr:.2g}, split chk {hchk:.2g}, {row['sec']} s")
    CT.log(f"FLOW_DONE {out}")


if __name__ == "__main__":
    main()
