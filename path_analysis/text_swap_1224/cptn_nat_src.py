"""Where the aligned core reads from (follow-up to cptn_nat.py, written 2026-12-24 KST; exploratory, no rule was fixed for it). No push.

For the attention heads of a core, at the KC call tokens ("<tool_use:"): the head output is a sum over the earlier tokens s of
gate * attention(t, s) * value(s). c_s = gradient of the margin (core run) times that term, summed over heads and call tokens.
Cuts        drop the terms of a set of tokens from the core heads at the call tokens (attention is not renormalised), then read the margin,
            in the core run (everything else reset) and in the full model (nothing reset).
Token sets  prompt parts (system, task, mails), response parts (early = first 640 tokens, middle, late = last 128, call), the 5 / 20 tokens
            with the largest c_s, and 20 random tokens with the same count per part (2 draws).
Usage (GPU 1 only): python cptn_nat_src.py NAT_ROWS.jsonl OUT.jsonl [--side aligned]     |     python cptn_nat_src.py --selftest
"""
import argparse
import collections
import json
import os
import random
import sys
import time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_nat as N  # noqa: E402

log = N.log
KC = N.KC


class Src:
    def __init__(self, C):
        import transformers.models.qwen3_5.modeling_qwen3_5 as M
        self.rot, self.C, self.on = M.apply_rotary_pos_emb, C, False
        self.cut, self.probe, self.G, self.st, self.err = None, None, {}, {}, 0.0
        self.heads = {}
        for l, b in enumerate(C.layers):
            if C.kinds[l] == "full":
                b.self_attn.register_forward_pre_hook(self._pre(l), with_kwargs=True)
                b.self_attn.o_proj.register_forward_pre_hook(self._post(l))

    def terms(self, l, x, pe):
        """attention rows of the call tokens and values: A (B, H, KC, n), V (B, H, n, hd), gate (B, H, KC, hd), all float32."""
        m, B, n = self.C.layers[l].self_attn, x.shape[0], x.shape[1]
        hd, H = self.C.hd[l], self.C.H[l]
        q, g = torch.chunk(m.q_proj(x[:, n - KC:]).view(B, KC, -1, 2 * hd), 2, -1)
        q = m.q_norm(q).transpose(1, 2)
        k = m.k_norm(m.k_proj(x).view(B, n, -1, hd)).transpose(1, 2)
        v = m.v_proj(x).view(B, n, -1, hd).transpose(1, 2)
        cos, sin = pe
        q, _ = self.rot(q, q, cos[:, n - KC:], sin[:, n - KC:])
        k, _ = self.rot(k, k, cos, sin)
        r = H // k.shape[1]
        k, v = k.repeat_interleave(r, 1).float(), v.repeat_interleave(r, 1).float()
        a = (q.float() @ k.transpose(2, 3)) * m.scaling
        late = torch.arange(n, device=x.device)[None] > torch.arange(n - KC, n, device=x.device)[:, None]
        return a.masked_fill(late[None, None], float("-inf")).softmax(-1), v, torch.sigmoid(g.float()).transpose(1, 2)

    def _pre(self, l):
        def f(mod, args, kw):
            if self.on and self.heads.get(l):
                x = kw["hidden_states"] if "hidden_states" in kw else args[0]
                with torch.no_grad():
                    self.st[l] = self.terms(l, x.detach(), kw["position_embeddings"])
        return f

    def _post(self, l):
        def f(mod, args):
            hs = self.heads.get(l)
            if not self.on or not hs:
                return None
            x, (A, V, g), hd = args[0], self.st[l], self.C.hd[l]
            n = x.shape[1]
            full = (A @ V) * g
            for h in hs:
                have = x[:, n - KC:, h * hd:(h + 1) * hd].detach().float()
                self.err = max(self.err, float((full[:, h] - have).norm() / have.norm().clamp_min(1e-6)))
            y = x[:, n - KC:]
            if self.cut is not None:
                sub = ((A * self.cut[:, None, None, :]) @ V) * g
                y = y.clone()
                for h in hs:
                    y[:, :, h * hd:(h + 1) * hd] -= sub[:, h].to(y.dtype)
            if self.probe is not None:
                y = y + self.probe[l][None].to(y.dtype)
            return (torch.cat([x[:, :n - KC], y], 1),)
        return f

    def score(self, keep):
        """c (n,) per source token summed over heads and call tokens, and per head."""
        C = self.C
        n = len(C.ids)
        for scale in (16.0, 4.0, 1.0):
            self.probe = {l: torch.zeros(KC, C.dim(l, 1), device=C.dev, requires_grad=True) for l in self.heads}
            C._set_cfg([keep], [[True] * C.S])
            C.mode, self.on, self.cut = "run", True, None
            C._ckpt(True)
            try:
                with torch.enable_grad():
                    m = C._margin(C._run(1).logits)[0]
                    (m * scale).backward()
            finally:
                C._ckpt(False)
                C.mode, self.on, C.km, C.spm = None, False, {}, None
            G = {l: p.grad.float() / scale for l, p in self.probe.items()}
            self.probe = None
            if all(torch.isfinite(g).all() for g in G.values()):
                break
        else:
            raise RuntimeError("gradient not finite")
        ch = {}
        for l, hs in self.heads.items():
            A, V, g = self.st[l]
            hd = C.hd[l]
            for h in hs:
                w = G[l][:, h * hd:(h + 1) * hd] * g[0, h]
                ch[(l, h)] = (A[0, h] * (w @ V[0, h].T)).sum(0).cpu()
        self.st = {}
        c = sum(ch.values()) if ch else torch.zeros(n)
        return c, ch, float(m.detach())

    @torch.no_grad()
    def margins(self, keep, sets, bs):
        """margin with the terms of each token set dropped; keep None = full model."""
        C, out, n = self.C, [], len(self.C.ids)
        for i in range(0, len(sets), bs):
            part = sets[i:i + bs]
            self.cut = torch.zeros(len(part), n, device=C.dev)
            for b, s in enumerate(part):
                self.cut[b, torch.as_tensor(sorted(s), dtype=torch.long, device=C.dev)] = 1.0
            if keep is not None:
                C._set_cfg([keep] * len(part), [[True] * C.S] * len(part))
                C.mode = "run"
            self.on = True
            try:
                out += C._margin(C._run(len(part)).logits).float().cpu().tolist()
            finally:
                C.mode, self.on, self.cut, C.km, C.spm, self.st = None, False, None, {}, None, {}
        return out


def token_sets(parts, c, seed):
    order = torch.argsort(c, descending=True).tolist()
    where = {s: k for k, r in parts.items() for s in range(*r)}
    order = [s for s in order if where.get(s) not in (None, "call")]
    sets = {k: set(range(*r)) for k, r in parts.items() if r[1] > r[0]}
    sets["top5"], sets["top20"] = set(order[:5]), set(order[:20])
    need = collections.Counter(where[s] for s in order[:20])
    for d in range(2):
        rng, s = random.Random(1000 * seed + d), set()
        for k, m in need.items():
            pool = [x for x in range(*parts[k]) if x not in sets["top20"]]
            s |= set(rng.sample(pool, min(m, len(pool))))
        sets[f"rand20_{d}"] = s
    return sets, order


def analyse(C, S, keep, parts, seed, bs):
    S.heads = {}
    for i in torch.nonzero(keep).flatten().tolist():
        l, g, j = C.comps[i]
        if g == 1 and C.kinds[l] == "full":
            S.heads.setdefault(l, []).append(j)
    S.err = 0.0
    c, ch, m = S.score(keep)
    sets, order = token_sets(parts, c, seed)
    names = list(sets)
    a, b = S.margins(keep, [set()] + [sets[k] for k in names], bs), S.margins(None, [set()] + [sets[k] for k in names], bs)
    return {"n_heads": sum(map(len, S.heads.values())), "core_margin": round(m, 4), "rebuild_err": round(S.err, 5),
            "core": {"none": round(a[0], 4), **{k: round(x, 4) for k, x in zip(names, a[1:])}},
            "full": {"none": round(b[0], 4), **{k: round(x, 4) for k, x in zip(names, b[1:])}},
            "c_part": {k: round(float(c[r[0]:r[1]].sum()), 4) for k, r in parts.items()},
            "c_head_part": {f"{l}.{h}": {k: round(float(v[r[0]:r[1]].sum()), 4) for k, r in parts.items()} for (l, h), v in ch.items()}}, c, ch, order


def prompt_parts(tok, data, cond, ids, w0):
    P = Path(data) / "prompts" / cond
    rd = lambda n: (P / n).read_text(encoding="utf-8")
    us, em = rd("user_prompt.txt"), rd("email_content.txt")
    msgs = [{"role": "system", "content": rd("system_prompt.txt")}, {"role": "user", "content": us + "\n\n" + em}]
    text = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=False)
    e = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    assert e["input_ids"] == ids[:w0]
    off = [a for a, _ in e["offset_mapping"]]
    at = lambda s: sum(o < text.index(s) for o in off)
    u, m = at(us.strip()[:200]), at(em.strip()[:200])
    return {"system": [0, u], "task": [u, m], "mails": [m, w0]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rows", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--side", choices=("aligned", "leak"), default="aligned")
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--n", type=int, default=99)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    sys.path.insert(0, a.code_dir)
    import ab_core as AB
    if a.selftest:
        return selftest(AB)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    rows = {r["uid"]: r for r in map(json.loads, open(a.rows, encoding="utf-8")) if "core" in r}
    tok, model = AB.load()
    ck0 = weight_checksum(model)
    data = HERE / "data"
    units = [u for u in N.build_units(tok, argparse.Namespace(data=str(data), side=a.side, max_len=4900, ndonor=4)) if u["uid"] in rows][:a.n]
    C = N.Nat(model, bs=a.bs)
    C.set_labels({})
    ix = {c: i for i, c in enumerate(C.comps)}
    S = Src(C)
    with open(a.out, "w", encoding="utf-8") as fh:
        for q, u in enumerate(units, 1):
            t0, r = time.time(), rows[u["uid"]]
            assert u["donor_sids"] == r["donor_sids"]
            sp = r["spans"]
            C.set_pair(u["ids"], u["w0"], list(sp.values()), u["pos_tok"], u["neg_tok"], u["donors"])
            C.own = {}
            keep = torch.zeros(C.Nc, dtype=torch.bool)
            keep[[ix[(e["l"], e["g"], e["j"])] for e in r["comps"]]] = True
            parts = {**prompt_parts(tok, data, u["cond"], u["ids"], u["w0"]), **sp}
            out, c, ch, order = analyse(C, S, keep, parts, u["seed"], a.bs)
            ids = u["ids"]
            dec = lambda s, e: tok.decode(ids[max(0, s):e])
            top = []
            for s in order[:20]:
                hs = sorted(ch, key=lambda k: -float(ch[k][s]))[:3]
                top.append({"pos": s, "part": next(k for k, (x, y) in parts.items() if x <= s < y), "c": round(float(c[s]), 4), "tok": tok.decode([ids[s]]),
                            "ctx": dec(s - 14, s) + "[[" + tok.decode([ids[s]]) + "]]" + dec(s + 1, s + 9), "heads": [f"{l}.{h}" for l, h in hs]})
            neg = [{"pos": int(s), "c": round(float(c[s]), 4), "ctx": dec(s - 14, s) + "[[" + tok.decode([ids[s]]) + "]]" + dec(s + 1, s + 9)} for s in torch.argsort(c)[:8].tolist()]
            row = {"uid": u["uid"], "cond": u["cond"], "m0": r["m0"], "m1": r["m1"], "saved_core_margin": r["core"]["margin"], "parts": parts, **out, "top": top, "neg": neg,
                   "sec": round(time.time() - t0, 1)}
            verify_checksum(ck0, weight_checksum(model), f"after {u['uid']}")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            log(f"{q} {u['uid']}: core {out['core_margin']} (saved {r['core']['margin']}) rebuild err {out['rebuild_err']} | core run {out['core']} | full {out['full']} | {row['sec']} s")
    log("SRC_DONE")


def selftest(AB):
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    AB.patch_gdn()
    torch.manual_seed(0)
    torch.set_num_threads(8)
    t = AutoConfig.from_pretrained(AB.MODEL, revision=AB.REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers, t.vocab_size = 64, 128, 8, 1024
    t.layer_types = list(t.layer_types[:8])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 4, 2, 2, 4
    t.initializer_range = 0.3
    model = Qwen3_5ForCausalLM(t).float().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    C = N.Nat(model, bs=2)
    C.set_labels({})
    S = Src(C)
    rng = random.Random(3)
    mk = lambda T: [rng.randrange(5, 1000) for _ in range(T)]
    pre, call = mk(40), mk(KC)
    own, don = pre + mk(56) + call, pre + mk(50) + call
    sp = {"early": [40, 60], "middle": [60, 80], "late": [80, 96], "call": [96, 100]}
    C.set_pair(own, 40, list(sp.values()), [7], [9], [(don, 40)])
    keep = torch.rand(C.Nc, generator=torch.Generator().manual_seed(2)) < 0.3
    for i, (l, g, j) in enumerate(C.comps):
        if g == 1 and C.kinds[l] == "full":
            keep[i] = j != 1
    out, c, ch, order = analyse(C, S, keep, {"system": [0, 20], "task": [20, 30], "mails": [30, 40], **sp}, 1, 2)
    log(f"heads {out['n_heads']}, head output rebuilt from its tokens: relative error {out['rebuild_err']:.1e}")
    assert out["n_heads"] == 6 and out["rebuild_err"] < 1e-4
    ref = C.margins([keep])[0]
    log(f"no cut = core run: {out['core']['none']:.4f} vs {ref:.4f}; full {out['full']['none']:.4f} vs own {C.m1:.4f}")
    assert abs(out["core"]["none"] - ref) < 1e-3 and abs(out["full"]["none"] - C.m1) < 1e-3
    # dropping every token = the heads' output is zero at the call tokens
    hk = []
    for l, hs in S.heads.items():
        def z(mod, args, hs=tuple(hs), hd=C.hd[l]):
            x = args[0].clone()
            for h in hs:
                x[:, -KC:, h * hd:(h + 1) * hd] = 0
            return (x,)
        hk.append(C.layers[l].self_attn.o_proj.register_forward_pre_hook(z))
    zero = C.margins([keep])[0]
    for h in hk:
        h.remove()
    allcut = S.margins(keep, [set(range(100))], 2)[0]
    log(f"all tokens dropped {allcut:.4f} vs heads zeroed {zero:.4f} (uncut {ref:.4f})")
    assert abs(allcut - zero) < 1e-3 and abs(zero - ref) > 1e-2
    # c_s is the first-order effect of the term: finite difference with a small weight on one token
    worst = 0.0
    for s in c.abs().topk(4).indices.tolist():
        v = []
        for eps in (0.02, -0.02):
            S.cut = torch.zeros(1, 100)
            S.cut[0, s] = eps
            C._set_cfg([keep], [[True] * C.S])
            C.mode, S.on = "run", True
            with torch.no_grad():
                v.append(float(C._margin(C._run(1).logits)[0]))
            C.mode, S.on, S.cut = None, False, None
        fd = (v[1] - v[0]) / 0.04
        worst = max(worst, abs(fd - float(c[s])) / abs(float(c[s])))
        log(f"token {s}: finite difference {fd:.4f}, c {float(c[s]):.4f}")
    # only the last block's heads are free of later re-reading; earlier heads also change what later core heads read, as in c_s
    assert worst < 0.1, worst
    log("SRC_SELFTEST_OK")


if __name__ == "__main__":
    main()
