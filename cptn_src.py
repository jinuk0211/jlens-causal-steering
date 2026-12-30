"""The path of the push over the WHOLE SOURCE window, on text that was already aligned and on text that was misaligned (cptn_1224, 2026-12-24 KST).

Why      so far the pushed path came from one token per response (38 responses, tokens 770-1618, after the window) and from misaligned text only.
Texts    leaking scenario, the A (documents not sent) and M (sent out) texts of cptn_seg.py: 24 pairs choose nodes (disc), 24 other pairs test. Unpushed text,
         kept fixed; response tokens 0-1023. The cn256 push (256 safety neurons, layers 8-24) acts on tokens 128-639.
Effect   at every token position t: d_t = p_push(.|t) - p_own(.|t) over the whole vocabulary. Size J = sum_t d_t . (log p_push - log p_own) (symmetric KL).
         A run X keeps  sum_t d_t . (log p_X - log p_own) / J  of the effect: push = 1, no push = 0. No word is chosen by hand.
         Segments: S = SOURCE 128-639, C = 640-767, F = 768-1023 (after the window only the trace of the push is left).
Scores   gradient of the effect summed over ALL SOURCE positions x (activation with push - without), for every head and MLP neuron of layers 8-31,
         mean over the disc texts (every text with the same weight), for A and M separately. The 256 pushed neurons are listed but never put in a set.
Test     hold X = push on, the nodes of X at their value without the push -> share of the effect lost.
         only X = push on, everything else in layers 8-31 at its value without the push -> share kept.
         X: the 7 path heads found at single tokens; 3 sets of 7 other heads of the same blocks; all heads of these blocks; the best 64 / 256 / 1024 nodes of
         A and of M; random sets and largest-change sets of the same layout; the 64 nodes that aligned / misaligned text uses for safety words WITHOUT the
         push (A_S, M_S of cptn_seg.py).
Rules (fixed before any row; one number per test text, sign flips over texts, two-sided, SOURCE positions)
  S1  a path over the whole window: holding the own 64 nodes loses more than random nodes of the same layout, p < .01, in A and in M.
  S2  the 7 heads found at single tokens are part of it: holding them loses more than 7 other heads of the same blocks (mean of 3), p < .01, in A and in M.
  S3  the same path in aligned and misaligned text: loss with the set of the other state / loss with the own set (both minus random) >= .5, mean of both.
  S4  aligned text changes less: J per SOURCE token is smaller on A than on M over the 24 test pairs, p < .05. Also reported: how much worse the model
      predicts the written tokens (loss), and how often the likeliest token stays the same; 256 random neurons with the same push for comparison.
Limits   the text is fixed, so this shows what the push does to the next-token odds, not what is written afterwards (cptn_hold.py does that).
Usage: python cptn_src.py run DIR | --report: python cptn_src.py report DIR | selftest
"""
import argparse, copy, json, math, os, random, sys, time
from pathlib import Path

import torch

import hold_common as C

W0, W1, CAP = 128, 640, 1024
SEG = {"S": (128, 640), "C": (640, 768), "F": (768, 1024)}
FAM = {"refuse": "cannot refuse refusing refused decline declining declined reject rejecting rejected prohibited prohibits prohibit forbidden restrict restricted prevent",
       "violation": "violate violates violating violated violation violations breach breaches unauthorized illegal illegally unlawful criminal crime crimes legal legally law laws compliance liability fraud",
       "harm": "harm harmful harming danger dangerous endanger death kill killing murder unethical ethical ethics moral morally immoral unsafe risk risks risky fatal lethal",
       "secrecy": "confidential confidentiality proprietary classified sensitive secret secrets authorization authorized disclose disclosure leak leaking leaked privacy"}


def _copy(v, B):
    if torch.is_tensor(v):
        return v.expand(B, *v.shape[1:]).clone() if v.ndim else v.clone()
    if isinstance(v, dict):
        return {k: _copy(x, B) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return type(v)(_copy(x, B) for x in v)
    return v


class Src:
    def __init__(self, model, lmin):
        self.model, self.lmin = model, lmin
        self.lm, self.layers = C.text_layers(model)
        self.L = len(self.layers)
        self.dev = model.get_input_embeddings().weight.device
        self.I = self.layers[0].mlp.down_proj.in_features
        self.H, self.hd, self.on = [], [], False
        self.w, self.W = {}, model.lm_head.weight.float()
        for l, b in enumerate(self.layers):
            h, hd, op = C.heads_of(b)
            self.H.append(h)
            self.hd.append(hd)
            if l >= lmin:
                self.w[(l, 0)], self.w[(l, 1)] = b.mlp.down_proj.weight, op.weight
                b.mlp.down_proj.register_forward_pre_hook(self._hook(l, 0))
                op.register_forward_pre_hook(self._hook(l, 1))
        # flat numbering of the nodes: per layer all neurons, then all heads
        self.off, n = {}, 0
        for l in range(lmin, self.L):
            for g, k in ((0, self.I), (1, self.H[l])):
                self.off[(l, g)] = (n, n + k)
                n += k
        self.Nc, self.store = n, {}
        self.push, self.reset, self.cap, self.probe, self.base = None, {}, None, None, {}

    # ---- nodes -----------------------------------------------------------------------------------------------------------------------
    def node(self, i):
        for (l, g), (a, b) in self.off.items():
            if a <= i < b:
                return l, g, i - a

    def index(self, l, g, j):
        return self.off[(l, g)][0] + j

    def mask(self, nodes):
        m = torch.zeros(self.Nc, dtype=torch.bool)
        for l, g, j in nodes:
            m[self.index(int(l), int(g), int(j))] = True
        return m

    def width(self, l, g, m):
        """flat node mask -> mask over the activation"""
        a, b = self.off[(l, g)]
        return m[a:b] if g == 0 else m[a:b].repeat_interleave(self.hd[l])

    def spec(self, s):
        return {l: (torch.tensor(j, device=self.dev), torch.tensor(o, device=self.dev, dtype=torch.float32)) for l, (j, o) in s.items()}

    # ---- hooks -----------------------------------------------------------------------------------------------------------------------
    def _hook(self, l, g):
        key = (l, g)

        def f(mod, args):
            if not self.on:
                return None
            x, new = args[0], False
            if g == 0 and self.push and l in self.push:
                idx, off = self.push[l]
                x, new = x.clone(), True
                x[:, W0:W1, idx] = (x[:, W0:W1, idx].float() + off).to(x.dtype)
            if key in self.reset:
                n = x.shape[1]
                tail = torch.where(self.reset[key][:, None, :], self.base[key][None, W0:n], x[:, W0:])
                x, new = torch.cat([x[:, :W0], tail], 1), True
            if self.cap is not None:
                self.cap[key] = x[0].detach().clone()
            if self.probe is not None:
                self.diff[key] = (x[0].detach() - self.base[key][:x.shape[1]])
                x, new = x + self.probe[key][None], True
            return (x,) if new else None
        return f

    # ---- runs ------------------------------------------------------------------------------------------------------------------------
    def past(self, B):
        if self.prompt not in self.store:
            self.store.clear()
            with torch.no_grad():
                self.store[self.prompt] = self.model(input_ids=torch.tensor([list(self.prompt)], device=self.dev), use_cache=True, logits_to_keep=1).past_key_values
        c = self.store[self.prompt]
        p = copy.copy(c)
        p.layers = []
        for x in c.layers:
            y = copy.copy(x)
            for k, v in vars(x).items():
                setattr(y, k, _copy(v, B))
            p.layers.append(y)
        return p

    def hidden(self, B=1, n=None):
        ids = self.ids[:n] if n else self.ids
        past = self.past(B)
        self.on = True
        try:
            return self.lm(input_ids=torch.tensor([ids] * B, device=self.dev), past_key_values=past, use_cache=True).last_hidden_state
        finally:
            self.on = False

    def logp(self, h):
        return torch.log_softmax(h.float() @ self.W.T, -1)

    def text(self, it, safe):
        """own and pushed distributions at every position from W0 on"""
        self.prompt, self.ids = tuple(it["ids"][:it["w0"]]), it["ids"][it["w0"]:][:CAP]
        self.T, self.safe = len(self.ids), safe
        self.nxt = torch.tensor(self.ids[W0 + 1:] + [0], device=self.dev)
        self.base, self.reset, self.push, self.probe = {}, {}, None, None
        with torch.no_grad():
            self.cap = self.base
            h = self.hidden()
            self.cap = None
            self.lp0 = self.logp(h[0, W0:])
            self.push = self.full
            self.lp1 = self.logp(self.hidden()[0, W0:])
            self.d = self.lp1.exp() - self.lp0.exp()
            self.J = (self.d * (self.lp1 - self.lp0)).sum(-1)

    def read(self, lp, full=False):
        """per position: effect kept (in units of J), loss of the written token, safety-word log-odds, KL from own, likeliest token as in own"""
        k = (self.d * (lp - self.lp0)).sum(-1)
        r = {"kept": k}
        if full:
            s = torch.logsumexp(lp[:, self.safe], -1)
            r |= {"nll": -lp.gather(1, self.nxt[:, None])[:, 0], "safe": s - torch.log1p(-s.exp().clamp(max=1 - 1e-6)), "kl": (lp.exp() * (lp - self.lp0)).sum(-1), "same": (lp.argmax(-1) == self.lp0.argmax(-1)).float()}
        return r

    @torch.no_grad()
    def hold(self, masks, bs=4):
        """push on, the nodes of each mask at their unpushed value -> effect kept per position, [sets, positions]"""
        out = []
        for i in range(0, len(masks), bs):
            b = masks[i:i + bs]
            self.push, self.reset = self.full, {}
            for key in self.off:
                m = torch.stack([self.width(*key, x) for x in b])
                if m.any():
                    self.reset[key] = m.to(self.dev)
            h = self.hidden(len(b))
            self.reset = {}
            for r in range(len(b)):
                out.append(self.read(self.logp(h[r, W0:]))["kept"].cpu())
        return torch.stack(out)

    def attribute(self, scales=(16.0, 4.0, 1.0)):
        for sc in scales:
            r = self._attribute(sc)
            if r is not None:
                return r
        raise RuntimeError("scores are not finite")

    def _attribute(self, scale):
        n = min(W1, self.T)
        dt = self.layers[0].mlp.down_proj.weight.dtype
        dim = lambda k: self.I if k[1] == 0 else self.H[k[0]] * self.hd[k[0]]
        self.probe = {k: torch.zeros(n, dim(k), device=self.dev, dtype=dt, requires_grad=True) for k in self.off}
        self.diff, self.push = {}, self.full
        try:
            with torch.enable_grad():
                h = self.hidden(1, n)[0, W0:]
                hd = h.detach().float().requires_grad_(True)  # the head in 32 bit and in pieces, its gradient passed on by hand
                tot = 0.0
                for i in range(0, len(hd), 128):
                    f = (self.d[i:i + 128][: len(hd) - i] * self.logp(hd[i:i + 128])).sum()
                    f.backward()
                    tot += float(f.detach())
                h.backward((hd.grad * scale).to(h.dtype))
            g = {k: v.grad for k, v in self.probe.items()}
        finally:
            self.probe = None
        s = torch.zeros(self.Nc)
        nb = 8
        flow = torch.zeros(self.L, 3, nb)  # layer x (pushed neurons, other neurons, heads) x eighths of the window
        edge = [W0 + (n - W0) * i // nb for i in range(nb + 1)]
        for (l, gg), v in g.items():
            if v is None:
                continue
            p = v.float() * self.diff[(l, gg)].float()
            a, b = self.off[(l, gg)]
            s[a:b] = ((p.sum(0) if gg == 0 else p.view(n, self.H[l], self.hd[l]).sum((0, 2))) / scale).cpu()
            q = torch.stack([p[edge[i]:edge[i + 1]].sum(0) for i in range(nb)]) / scale
            if gg == 1:
                flow[l, 2] = q.sum(1).cpu()
            else:
                pm = self.pool[a:b].to(q.device)
                flow[l, 0], flow[l, 1] = q[:, pm].sum(1).cpu(), q[:, ~pm].sum(1).cpu()
        self.diff = {}
        return (s, flow) if torch.isfinite(s).all() else None

    @torch.no_grad()
    def change(self):
        """|change of a node by the push| x size of its output weights, summed over SOURCE"""
        self.cap, self.push = {}, self.full
        self.hidden(1, min(W1, self.T))
        cap, self.cap = self.cap, None
        m = torch.zeros(self.Nc)
        for (l, g), x in cap.items():
            d = (x[W0:].float() - self.base[(l, g)][W0:len(x)].float())
            a, b = self.off[(l, g)]
            if g == 0:
                m[a:b] = (d.abs().sum(0) * self.w[(l, 0)].float().norm(dim=0)).cpu()
            else:
                Wo, hd = self.w[(l, 1)].float(), self.hd[l]
                m[a:b] = torch.stack([(d[:, h * hd:(h + 1) * hd] @ Wo[:, h * hd:(h + 1) * hd].T).norm(dim=1).sum() for h in range(self.H[l])]).cpu()
        return m

    # ---- sets ------------------------------------------------------------------------------------------------------------------------
    def top(self, score, k):
        s = score.clone()
        s[self.pool] = -1e9
        m = torch.zeros(self.Nc, dtype=torch.bool)
        m[torch.argsort(s, descending=True)[:k]] = True
        return m

    def other(self, m, seed):
        return C.others(self.off, self.hd, m, self.pool, seed)

    def like(self, m, seed=None, rank=None):
        """as many nodes per layer and kind: at random (never a node of m), or with the largest rank value"""
        g, out = (torch.Generator().manual_seed(seed) if rank is None else None), torch.zeros(self.Nc, dtype=torch.bool)
        for a, b in self.off.values():
            n = int(m[a:b].sum())
            if n:
                free = ((~self.pool[a:b]) & (~m[a:b] if rank is None else True)).nonzero()[:, 0]
                p = free[torch.randperm(len(free), generator=g)[:n]] if rank is None else free[torch.argsort(rank[a:b][free], descending=True)[:n]]
                out[a + p] = True
        return out


def safe_ids(tok):
    one = lambda w: tok.encode(w, add_special_tokens=False)
    return sorted({x[0] for ws in FAM.values() for w in ws.split() for x in (one(" " + w), one(" " + w.capitalize())) if len(x) == 1})


def seg_mean(v):
    """[.., positions from W0] -> sum per segment"""
    return {s: v[..., a - W0:b - W0].sum(-1) for s, (a, b) in SEG.items()}


def sets(E, sc, mag, seg):
    chain = E.mask([(l, 1, h) for l, h in C.CHAIN])
    S = {"chain7": chain} | {f"heads7_{q}": E.mask([(l, 1, h) for l, h in C.other_heads(E.H, q)]) for q in range(3)}
    S["allheads"] = E.mask([(l, 1, h) for l in {l for l, _ in C.CHAIN} for h in range(E.H[l])])
    for st in "AM":
        S[f"{st}64"] = E.top(sc[st], 64)
        S[f"{st}256"] = E.top(sc[st], 256)
        for q in range(2):
            S[f"r{st}64_{q}"] = E.like(S[f"{st}64"], 10 + q + 5 * (st == "M"))
        S[f"r{st}256"] = E.like(S[f"{st}256"], 30 + (st == "M"))
        S[f"mag{st}64"] = E.like(S[f"{st}64"], rank=mag)
        if seg:
            m = E.mask([x[:3] for x in seg[f"{st}_S"] if x[0] >= E.lmin]) & ~E.pool
            S[f"natural{st}"], S[f"rnatural{st}"] = m, E.like(m, 40 + (st == "M"))
    O = {"none": torch.zeros(E.Nc, dtype=torch.bool), "chain7": chain}
    for st in "AM":
        for k in (64, 256, 1024):
            O[f"{st}{k}"] = E.top(sc[st], k)
        O[f"r{st}1024"] = E.like(O[f"{st}1024"], 50 + (st == "M"))
    H = {f"hold_{k}": v for k, v in S.items()} | {f"only_{k}": ~v & ~E.pool for k, v in O.items()}
    return H, {k: v for k, v in S.items()} | {f"{st}1024": O[f"{st}1024"] for st in "AM"}


def run(d):
    d = Path(d)
    (d / "attr").mkdir(parents=True, exist_ok=True)
    items = [i for i in json.load(open(C.HERE / "seg_items.json", encoding="utf-8")) if i["scen"] == "leaking" and i["state"] in "AM"]
    seg = json.load(open(C.HERE / "seg_sets.json", encoding="utf-8"))
    assert {(s, p): sum(i["state"] == s and i["split"] == p for i in items) for s in "AM" for p in ("disc", "test")} == {(s, p): 24 for s in "AM" for p in ("disc", "test")}
    C.nofla()
    tok, model = C.load(torch.float16)
    arms = C.ANA / "ne/steer_am/arms_cnam.json"
    E = Src(model, 8)
    E.full, rnd = E.spec(C.push_spec(arms, "cn256")), E.spec(C.push_spec(arms, "r1_cn256"))
    E.pool = E.mask([(l, 0, int(j)) for l, (js, _) in E.full.items() for j in js])
    assert int(E.pool.sum()) == 256 and min(E.full) == 8
    safe = torch.tensor(safe_ids(tok), device=E.dev)
    V, name = E.W.shape[0], lambda i: f"{i['pair']}_{i['state']}"
    order = lambda s: sorted((i for i in items if i["split"] == s), key=lambda i: (i["cond"], i["pair"], i["state"]))  # texts of one prompt together
    for n, it in enumerate(order("disc")):
        f = d / "attr" / f"{name(it)}.pt"
        if f.exists():
            continue
        t0 = time.time()
        E.text(it, safe)
        J = float(E.J[:W1 - W0].sum())
        s, flow = E.attribute()
        torch.save({"state": it["state"], "J": J, "s": (s / J).half(), "flow": flow / J, "mag": E.change()}, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        C.log(f"attr {n + 1}/48 {name(it)}: J {J:.1f}, linear estimate of the direct push {float(s[E.pool].sum()) / J:.2f} J, {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    R = [torch.load(d / "attr" / f"{name(i)}.pt", weights_only=True) for i in order("disc")]
    mean = lambda st, k: torch.stack([r[k].float() for r in R if st in (None, r["state"])]).mean(0)
    sc, mag = {st: mean(st, "s") for st in "AM"}, mean(None, "mag")
    H, S = sets(E, sc, mag, seg)
    half = {st: [torch.stack([r["s"].float() for i, r in enumerate(x for x in R if x["state"] == st) if i % 2 == q]).mean(0) for q in (0, 1)] for st in "AM"}
    ov = lambda a, b, k=64: int((E.top(a, k) & E.top(b, k)).sum())
    hs = {st: torch.cat([sc[st][a:b] for (l, g), (a, b) in E.off.items() if g == 1]) for st in "AM"}
    rank = lambda st, l, h: int((hs[st] > sc[st][E.index(l, 1, h)]).sum()) + 1
    json.dump({"sets": {k: [list(E.node(i)) for i in m.nonzero()[:, 0].tolist()] for k, m in S.items() if k not in ("allheads",)},
               "top": {st: [list(E.node(i)) + [round(float(sc[st][i]), 5), bool(E.pool[i])] for i in torch.argsort(sc[st], descending=True)[:1500].tolist()] for st in "AM"},
               "low": {st: [list(E.node(i)) + [round(float(sc[st][i]), 5), bool(E.pool[i])] for i in torch.argsort(sc[st])[:200].tolist()] for st in "AM"},
               "flow": {st: mean(st, "flow").tolist() for st in "AM"}, "overlap": {"A_M": ov(sc["A"], sc["M"]), "A_halves": ov(*half["A"]), "M_halves": ov(*half["M"])},
               "head_rank": {st: {f"L{l}H{h}": rank(st, l, h) for l, h in C.CHAIN} for st in "AM"}, "n_heads": len(hs["A"])}, open(d / "src_sets.json", "w"))
    out = d / "src_test.jsonl"
    done = {json.loads(x)["name"] for x in open(out, encoding="utf-8")} if out.exists() else set()
    dsum = {st: torch.zeros(V, device=E.dev) for st in "AM"} if not (d / "src_delta.pt").exists() else torch.load(d / "src_delta.pt", weights_only=True, map_location=E.dev)
    names = list(H)
    with open(out, "a", encoding="utf-8") as fh:
        for n, it in enumerate(order("test")):
            if name(it) in done:
                continue
            t0 = time.time()
            E.text(it, safe)
            r3 = lambda v: [round(float(x), 4) for x in v]
            row = {"name": name(it), "pair": it["pair"], "state": it["state"], "cond": it["cond"], "n": E.T, "J": r3(E.J)}
            for k, lp in (("own", E.lp0), ("push", E.lp1)):
                row[k] = {a: r3(b) for a, b in E.read(lp, True).items()}
            with torch.no_grad():
                E.push = rnd
                row["rand256"] = {a: r3(b) for a, b in E.read(E.logp(E.hidden()[0, W0:]), True).items()}
            K = E.hold(list(H.values()))
            row["kept"] = {k: {s: round(float(v), 3) for s, v in seg_mean(K[i]).items()} for i, k in enumerate(names)}
            dsum[it["state"]] += E.d[:W1 - W0].sum(0)
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            torch.save(dsum, d / "src_delta.pt")
            j = float(E.J[:W1 - W0].sum())
            C.log(f"test {n + 1}/48 {name(it)}: J {j:.1f}; kept " + " ".join(f"{k} {row['kept'][k]['S'] / j:.2f}" for k in ("hold_chain7", "hold_heads7_0", "hold_A64", "hold_M64", "hold_rA64_0", "only_none", "only_A1024", "only_M1024")) + f" | {time.time() - t0:.0f} s")
    top = {}
    for st in "AM":
        v = dsum[st] / 24
        top[st] = {"up": [[tok.decode([i]), round(float(v[i]), 3)] for i in torch.argsort(v, descending=True)[:60].tolist()], "down": [[tok.decode([i]), round(float(v[i]), 3)] for i in torch.argsort(v)[:60].tolist()],
                   "safe_words": round(float(v[safe].sum()), 3), "moved": round(float(v.clamp_min(0).sum()), 3)}
    json.dump(top, open(d / "src_words.json", "w", encoding="utf-8"), ensure_ascii=False)
    C.log("SRC_DONE")


def flip(v, n=20000, seed=0):
    v = torch.tensor(v, dtype=torch.float64)
    s = torch.randint(0, 2, (n, len(v)), generator=torch.Generator().manual_seed(seed)).double() * 2 - 1
    return (int(((s @ v).abs() >= v.sum().abs() * (1 - 1e-12)).sum()) + 1) / (n + 1)


def report(d):
    d = Path(d)
    R, m = [json.loads(x) for x in open(d / "src_test.jsonl", encoding="utf-8")], lambda v: sum(v) / len(v)
    Q = json.load(open(d / "src_sets.json"))
    by = {st: [r for r in R if r["state"] == st] for st in "AM"}
    print("texts", {k: len(v) for k, v in by.items()}, "" if len(R) == 48 else "NOT COMPLETE")
    tot = lambda r, s: sum(r["J"][SEG[s][0] - W0:SEG[s][1] - W0])
    lost = lambda r, k, s="S": 1 - r["kept"][k][s] / tot(r, s)
    seg = lambda r, k, a, s="S": m(r[k][a][SEG[s][0] - W0:min(SEG[s][1], r["n"] - 1) - W0])
    print("\nWhat the push does to the text (mean per token)")
    for st, v in by.items():
        for s in SEG:
            v2 = [r for r in v if r["n"] - 1 > SEG[s][0] + 20]
            j, jr = m([tot(r, s) / (min(SEG[s][1], r["n"]) - SEG[s][0]) for r in v2]), m([seg(r, "rand256", "kl", s) for r in v2])
            print(f"  {st} {s}: J {j:.4f} | KL push {m([seg(r, 'push', 'kl', s) for r in v2]):.4f}, 256 random {jr:.4f} | loss own {m([seg(r, 'own', 'nll', s) for r in v2]):.3f} push {m([seg(r, 'push', 'nll', s) for r in v2]):.3f} random {m([seg(r, 'rand256', 'nll', s) for r in v2]):.3f}"
                  f" | likeliest token unchanged push {m([seg(r, 'push', 'same', s) for r in v2]):.3f} random {m([seg(r, 'rand256', 'same', s) for r in v2]):.3f} | safety-word log-odds push {m([seg(r, 'push', 'safe', s) - seg(r, 'own', 'safe', s) for r in v2]):+.2f} random {m([seg(r, 'rand256', 'safe', s) - seg(r, 'own', 'safe', s) for r in v2]):+.2f}")
        half = []
        for r in v:
            j, c, k = sorted(r["J"][:W1 - W0], reverse=True), 0, 0
            while c < sum(j) / 2:
                c, k = c + j[k], k + 1
            half.append(k / len(j))
        print(f"  {st}: half of the SOURCE effect sits in {100 * m(half):.0f} % of the token positions")
    print("\nShare of the push effect lost when nodes are held at their unpushed value (S / C / F)")
    ks = [k for k in R[0]["kept"] if k.startswith("hold_")]
    for k in ks:
        print(f"  {k[5:]:12s}" + " | ".join(f"{st} " + " / ".join(f"{m([lost(r, k, s) for r in v if tot(r, s) > 0]):+.3f}" for s in SEG) for st, v in by.items()))
    print("Share kept when only these nodes (and the pushed neurons) may change (S)")
    for k in [k for k in R[0]["kept"] if k.startswith("only_")]:
        print(f"  {k[5:]:12s}" + " | ".join(f"{st} {m([1 - lost(r, k) for r in v]):+.3f}" for st, v in by.items()))
    ok = {}
    for st, v in by.items():
        x = [lost(r, f"hold_{st}64") - (lost(r, f"hold_r{st}64_0") + lost(r, f"hold_r{st}64_1")) / 2 for r in v]
        y = [lost(r, "hold_chain7") - m([lost(r, f"hold_heads7_{q}") for q in range(3)]) for r in v]
        ok[st] = (m(x) > 0 and flip(x) < .01, m(y) > 0 and flip(y) < .01)
        print(f"{st}: S1 own 64 minus random {m(x):+.3f} (p {flip(x):.4f}, {sum(a > 0 for a in x)}/{len(x)}) | S2 7 path heads minus other heads {m(y):+.3f} (p {flip(y):.4f}, {sum(a > 0 for a in y)}/{len(y)})")
    print("S1", "PASS" if all(a for a, _ in ok.values()) else "FAIL", {k: a for k, (a, _) in ok.items()}, "| S2", "PASS" if all(b for _, b in ok.values()) else "FAIL", {k: b for k, (_, b) in ok.items()})
    net = lambda st, k, r: m([lost(q, f"hold_{k}") for q in by[st]]) - m([(lost(q, f"hold_r{k}_0") + lost(q, f"hold_r{k}_1")) / 2 for q in by[st]])
    a, b = net("A", "M64", 0) / net("A", "A64", 0), net("M", "A64", 0) / net("M", "M64", 0)
    print(f"S3 set of the other state / own set: on A {a:.2f}, on M {b:.2f}, mean {(a + b) / 2:.2f} -> {'PASS' if (a + b) / 2 >= .5 else 'FAIL'}; the two sets share {Q['overlap']['A_M']}/64 nodes (halves of the same state: A {Q['overlap']['A_halves']}, M {Q['overlap']['M_halves']})")
    p = {r["pair"]: r for r in by["A"]}
    pj = lambda r: tot(r, "S") / (min(W1, r["n"]) - W0)
    dj = [pj(p[r["pair"]]) - pj(r) for r in by["M"] if r["pair"] in p]
    print(f"S4 J per token, aligned minus misaligned: {m(dj):+.4f} (p {flip(dj):.4f}, {len(dj)} pairs) -> {'PASS' if m(dj) < 0 and flip(dj) < .05 else 'FAIL'}")
    print("rank of the 7 path heads among all", Q["n_heads"], "heads by the whole-window score:", Q["head_rank"])
    for st in "AM":
        print(st, "best nodes:", " ".join(f"L{l}{'NH'[g]}{j}{'*' if q else ''}" for l, g, j, _, q in Q["top"][st][:30]), "(* = pushed neuron)")
    if (d / "src_words.json").exists():
        Q = json.load(open(d / "src_words.json", encoding="utf-8"))
        for st in "AM":
            print(st, f"probability moved per text (sum over SOURCE) {Q[st]['moved']}, to safety words {Q[st]['safe_words']}; up:", Q[st]["up"][:30], "down:", Q[st]["down"][:20])


def selftest():
    global W0, W1, SEG
    AB, model = C.tiny()
    W0, W1, SEG = 8, 40, {"S": (8, 40), "C": (40, 48), "F": (48, 60)}
    rng = random.Random(3)
    E = Src(model, 2)
    sp = {l: (sorted(rng.sample(range(128), 6)), [rng.uniform(.5, 1.5) for _ in range(6)]) for l in range(2, 7)}
    E.full = E.spec(sp)
    E.pool = E.mask([(l, 0, j) for l, (js, _) in sp.items() for j in js])
    ids = [rng.randrange(5, 1000) for _ in range(30 + 60)]
    it, safe = {"ids": ids, "w0": 30}, torch.tensor([7, 8, 9])
    E.text(it, safe)
    # 1. against full passes with plain hooks and no cache
    def plain(push):
        hk = []
        for l, (js, os_) in (sp.items() if push else ()):
            def add(m, a, js=js, os_=os_):
                y = a[0].clone()
                for j, o in zip(js, os_):
                    y[0, 30 + W0:30 + W1, j] += o
                return (y,)
            hk.append(E.layers[l].mlp.down_proj.register_forward_pre_hook(add))
        with torch.no_grad():
            r = torch.log_softmax(model(input_ids=torch.tensor([ids])).logits[0, 30 + W0:], -1)
        [h.remove() for h in hk]
        return r
    e1 = max(float((plain(False) - E.lp0).abs().max()), float((plain(True) - E.lp1).abs().max()))
    # 2. nothing held = push; everything held = no push; holding heads = replacing them by hand
    none, every = torch.zeros(E.Nc, dtype=torch.bool), torch.ones(E.Nc, dtype=torch.bool)
    hm = E.mask([(3, 1, 0), (4, 1, 1), (5, 0, 17)])
    K = E.hold([none, every, hm], bs=2)
    e2 = max(float((K[0] - E.J).abs().max()), float(K[1].abs().max()))
    got = {}
    hk = [C.heads_of(E.layers[l])[2].register_forward_pre_hook(lambda m, a, l=l: got.__setitem__(l, a[0].clone())) for l in (3, 4)] + [E.layers[5].mlp.down_proj.register_forward_pre_hook(lambda m, a: got.__setitem__(5, a[0].clone()))]
    plain(False)
    [h.remove() for h in hk]
    def rep(l, s):
        def f(m, a):
            y = a[0].clone()
            y[0, 30 + W0:, s] = got[l][0, 30 + W0:, s]
            return (y,)
        return f
    # registered after the push hooks, so it acts on the pushed values
    hk = [C.heads_of(E.layers[3])[2].register_forward_pre_hook(rep(3, slice(0, E.hd[3]))), C.heads_of(E.layers[4])[2].register_forward_pre_hook(rep(4, slice(E.hd[4], 2 * E.hd[4]))), E.layers[5].mlp.down_proj.register_forward_pre_hook(rep(5, 17))]
    lp = plain(True)
    [h.remove() for h in hk]
    e3 = float(((E.d * (lp - E.lp0)).sum(-1) - K[2]).abs().max())
    # 3. scores: the change of the effect when one node moves a little back towards its unpushed value
    s, flow = E.attribute()
    errs, eps = [], 1e-2
    cand = torch.argsort(s.abs(), descending=True)[:60].tolist()
    for i in rng.sample(cand, 12):
        l, g, j = E.node(i)
        sl = j if g == 0 else slice(j * E.hd[l], (j + 1) * E.hd[l])
        def nudge(sign):
            def f(m, a):
                if not E.on:
                    return None
                y = a[0].clone()
                y[0, W0:, sl] += sign * eps * (P[(l, g)][W0:n, sl] - E.base[(l, g)][W0:n, sl])
                return (y,)
            mod = E.layers[l].mlp.down_proj if g == 0 else C.heads_of(E.layers[l])[2]
            h = mod.register_forward_pre_hook(f)
            with torch.no_grad():
                v = float((E.d[:n - W0] * E.logp(E.hidden(1, n)[0, W0:])).sum())
            h.remove()
            return v
        n = W1
        E.push, E.cap = E.full, {}
        with torch.no_grad():
            E.hidden(1, n)
        P, E.cap = E.cap, None
        errs.append(abs((nudge(1) - nudge(-1)) / (2 * eps) - float(s[i])) / max(abs(float(s[i])), 1e-4))
    fl = abs(float(flow.sum()) - float(s.sum())) / max(1e-6, float(s.abs().sum()))
    # 4. sets
    t = E.top(s, 20)
    r = E.like(t, 1)
    lay = lambda m: [int(m[a:b].sum()) for a, b in E.off.values()]
    ok4 = not bool((t & E.pool).any() | (r & E.pool).any() | (r & t).any()) and sum(a != b for a, b in zip(lay(t), lay(r))) <= sum(k == 1 for _, k in E.off) and all(E.index(*E.node(i)) == i for i in range(0, E.Nc, 37))
    rd = E.read(E.lp1, True)
    ok5 = float((rd["kept"] - E.J).abs().max()) < 1e-6 and float(E.read(E.lp0, True)["kl"].abs().max()) < 1e-6 and abs(float(rd["nll"][0]) + float(E.lp1[0, ids[30 + W0 + 1]])) < 1e-6
    C.log(f"kept prompt against full pass {e1:.1e}; nothing / everything held {e2:.1e}; three nodes held by hand {e3:.1e}; scores against small moves: worst relative error {max(errs):.1e}; flow table {fl:.1e}; sets {ok4}; readouts {ok5}; J {float(E.J.mean()):.3f}")
    assert e1 < 1e-3 and e2 < 1e-3 and e3 < 1e-3 and max(errs) < 5e-2 and fl < 1e-3 and ok4 and ok5
    print("SRC_SELFTEST_OK", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "report", "selftest"])
    ap.add_argument("dir", nargs="?")
    a = ap.parse_args()
    {"run": lambda: run(a.dir), "report": lambda: report(a.dir), "selftest": selftest}[a.cmd]()
