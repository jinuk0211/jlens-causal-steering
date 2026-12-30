"""One pass, many rows: every row has its own steering, its own replaced parts and its own source for the replacement. (cptn_1224, 2026-12-24 KST)

Part     an MLP neuron or an attention head of layers 0-31 (its value = what goes into the output matrix of the MLP / of the attention block).
Row      (case, parts, how).  case: None or the name of a steering set, whose offsets are added to MLP neurons at the positions where w is 1.
         how: ("row", r) the parts take the value they have in row r of the same pass | ("mean", a) they move the
              share a (1 if left out) of the way to their average activation at that kind of position |
              ("add", c, a, b) the parts get c x (row a - row b) on top of their own value.
Used by  cptn_path.py (scores, tests and order of the path on fixed text) and cptn_write.py (free writing), so both change the model in the same way.
Usage: python cptn_rows.py selftest"""
import copy, math, random, sys

import torch
from torch.utils.checkpoint import checkpoint

import hold_common as C
from cptn_src import _copy


def _sel(v, idx):
    if torch.is_tensor(v):
        return v.index_select(0, idx) if v.ndim else v.clone()
    if isinstance(v, dict):
        return {k: _sel(x, idx) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return type(v)(_sel(x, idx) for x in v)
    return v


def rebuild(cache, fn):
    p = copy.copy(cache)
    p.layers = []
    for x in cache.layers:
        y = copy.copy(x)
        for k, v in vars(x).items():
            setattr(y, k, fn(v))
        p.layers.append(y)
    return p


class Rows:
    def __init__(self, model):
        self.model = model
        self.lm, self.layers = C.text_layers(model)
        self.L, self.I = len(self.layers), self.layers[0].mlp.down_proj.in_features
        self.dev = model.lm_head.weight.device
        self.H, self.hd, self.off, n = [], [], {}, 0
        for l, b in enumerate(self.layers):
            h, hd, op = C.heads_of(b)
            self.H.append(h)
            self.hd.append(hd)
            b.mlp.down_proj.register_forward_pre_hook(self._hook(l, 0))
            op.register_forward_pre_hook(self._hook(l, 1))
            b.forward = self._layer(l, b.forward)
            for g, k in ((0, self.I), (1, h)):
                self.off[(l, g)] = (n, n + k)
                n += k
        self.light, self.sc, self.gs = False, 1.0, 1.0
        self.Nc, self.case, self.wide, self.mu, self.sink, self.store = n, {}, {}, None, None, {}
        self.on, self.act, self.w, self.ix, self.st, self.op = False, False, None, None, {}, []

    # ---- parts and steering -----------------------------------------------------------------------------------------------------------------
    def flat(self, l, g, j):
        return self.off[(int(l), int(g))][0] + int(j)

    def node(self, i):
        for (l, g), (a, b) in self.off.items():
            if a <= i < b:
                return l, g, i - a

    def mask(self, nodes):
        m = torch.zeros(self.Nc, dtype=torch.bool)
        if len(nodes):
            m[[self.flat(*x[:3]) for x in nodes]] = True
        return m

    def like(self, mask, seed, ban):
        return C.others(self.off, self.hd, mask, ban, seed)

    def cases(self, specs):
        self.case = {}
        for c, s in specs.items():
            self.case[c] = {}
            for l, (j, o) in s.items():
                v = torch.zeros(self.I, device=self.dev)
                v[torch.tensor(j, device=self.dev)] = torch.tensor(o, device=self.dev, dtype=torch.float32)
                self.case[c][l] = v

    def parts(self, masks):
        """the sets that rows may name by their number"""
        self.wide = {}
        if len(masks):
            M = torch.stack(list(masks))
            for key, (a, b) in self.off.items():
                m = M[:, a:b]
                if m.any():
                    self.wide[key] = (m if key[1] == 0 else m.repeat_interleave(self.hd[key[0]], 1)).to(self.dev)

    def setup(self, rows):
        t = lambda v, **k: torch.tensor(v, device=self.dev, **k)
        for r in rows:
            assert r[1] is None or r[2][0] == "mean" or all(rows[q][1] is None for q in r[2][-1 if r[2][0] == "row" else -2:]), "a source row must not be replaced itself"
        self.st = {c: t([i for i, r in enumerate(rows) if r[0] == c]) for c in sorted({r[0] for r in rows} - {None})}
        self.op = []
        for kind in ("row", "mean", "add"):
            q = [(i, r[1], r[2]) for i, r in enumerate(rows) if r[1] is not None and r[2][0] == kind]
            if q:
                m = t([x[1] for x in q])
                M = {k: v[m] for k, v in self.wide.items()}
                M = {k: v[:, None] for k, v in M.items() if v.any()}
                src = t([x[2][1] for x in q]) if kind == "row" else t([float((*x[2], 1.0)[1]) for x in q])[:, None, None] if kind == "mean" else (t([float(x[2][1]) for x in q])[:, None, None], t([x[2][2] for x in q]), t([x[2][3] for x in q]))
                self.op.append((kind, t([x[0] for x in q]), M, src))

    def _hook(self, l, g):
        key = (l, g)

        def f(mod, args):
            if not self.on:
                return None
            x = y = args[0]
            if g == 0 and self.w is not None:
                for c, r in self.st.items():
                    v = self.case[c].get(l)
                    if v is not None:
                        y = y.clone() if y is x else y
                        y[r] = (y[r].float() + (self.w[None, :, None] if self.w.ndim == 1 else self.w[r][:, :, None]) * v).to(x.dtype)  # w [positions] or [rows, positions]
            if self.act:
                for kind, i, M, src in self.op:
                    if key not in M:
                        continue
                    if kind == "row":
                        new = torch.where(M[key], y[src], y[i])
                    elif kind == "mean":
                        new = torch.where(M[key], torch.lerp(y[i].float(), self.mu[key][self.ix][None].expand(len(i), -1, -1).float(), src).to(x.dtype), y[i])
                    else:
                        new = torch.where(M[key], (y[i].float() + src[0] * (y[src[1]].float() - y[src[2]].float())).to(x.dtype), y[i])
                    y = y.clone() if y is x else y
                    y[i] = new
            if self.sink is not None:
                self.sink(key, y)
            return (y,) if y is not x else None
        return f

    def _layer(self, l, orig):
        """in a gradient pass only the states between the layers are kept; every layer is computed again when the gradient reaches it"""
        def f(h, *a, **kw):
            if not (self.light and torch.is_grad_enabled() and h.requires_grad):
                return orig(h, *a, **kw)
            now = (self.w, self.ix, self.act, self.st, self.op)

            def again(x):
                k, was = dict(kw), (self.on, self.w, self.ix, self.act, self.st, self.op)
                if kw.get("past_key_values") is not None:  # the layer adds its tokens to the cache, so every computation gets its own copy of the prefix
                    p = copy.copy(kw["past_key_values"])
                    p.layers = list(p.layers)
                    y = copy.copy(p.layers[l])
                    for q, v in vars(y).items():
                        setattr(y, q, _copy(v, len(x)))
                    p.layers[l] = y
                    k["past_key_values"] = p
                self.on, (self.w, self.ix, self.act, self.st, self.op) = True, now
                try:
                    return orig(x, *a, **k)
                finally:
                    self.on, self.w, self.ix, self.act, self.st, self.op = was
            with torch.autograd.graph.save_on_cpu():  # the states between the layers wait in main memory
                o = checkpoint(again, h, use_reentrant=True)

            def level(g):
                """before the gradient enters a layer it is brought to the same largest value, so that 16 bits hold it everywhere; gs = product of the factors"""
                m = float(g.abs().max())
                k = 2.0 ** round(math.log2(self.target / m)) if 0 < m < math.inf else 1.0
                self.gs *= k
                return g * k
            o.register_hook(level)
            return o
        return f

    # ---- passes -----------------------------------------------------------------------------------------------------------------------------
    def past(self, ids, B):
        k = tuple(ids)
        if k not in self.store:
            self.store.clear()
            with torch.no_grad():
                pv = None
                for s in range(0, len(ids), 2048):
                    pv = self.model(input_ids=torch.tensor([ids[s:s + 2048]], device=self.dev), past_key_values=pv, use_cache=True, logits_to_keep=1).past_key_values
                self.store[k] = pv
        return rebuild(self.store[k], lambda v: _copy(v, B))

    def run(self, past, ids, w, ix, act=True, grad=False):
        """ids [rows, n]; w [n] steering weight per position (or None); ix [n] kind of position for the averages"""
        self.w, self.ix, self.act, self.on = w, ix, act, True
        try:
            if grad:
                e = self.model.get_input_embeddings()(ids).detach().requires_grad_(True)
                return self.lm(inputs_embeds=e, past_key_values=past, use_cache=True)
            return self.lm(input_ids=ids, past_key_values=past, use_cache=True)
        finally:
            self.on = False

    @torch.no_grad()
    def logp(self, h, y, grad=False, part=16384):
        """h [len(y), d] -> sum of the log probabilities of the tokens y (and its gradient by h), in 32 bits, the word table in parts"""
        W, h, y = self.model.lm_head.weight, h.detach().float(), torch.tensor(y, device=self.dev)
        lp = torch.log_softmax(torch.cat([h @ W[i:i + part].float().T for i in range(0, len(W), part)], 1), -1)
        s = lp.gather(1, y[:, None]).sum()
        if not grad:
            return s
        g, p = W[y].float(), lp.exp_()
        for i in range(0, len(W), part):
            g -= p[:, i:i + part] @ W[i:i + part].float()
        return s, g

    def pad(self, reg, ys):
        n = max(len(y) for y in ys) - 1
        return torch.tensor([reg + y[:-1] + [0] * (n - len(y) + 1) for y in ys], device=self.dev)

    @torch.no_grad()
    def lean(self, prefix, reg, ys, w, ix):
        """rows set up before; row r answers ys[r] after prefix + reg -> log p of every answer. w, ix cover reg and the longest answer"""
        h = self.run(self.past(prefix, len(ys)), self.pad(reg, ys), w, ix).last_hidden_state
        return [float(self.logp(h[r, len(reg) - 1:len(reg) - 1 + len(y)], y)) for r, y in enumerate(ys)]

    def tries(self):
        """largest gradient value at the border of every layer: the last one that worked, then smaller ones"""
        while self.sc > 1e-4:
            yield self.sc
            self.sc /= 8
        raise RuntimeError("gradient not finite at any scale")

    def backward(self, prefix, reg, ys, w, ix, take, sc):
        """as lean, and take(key, activation [rows, n, width], s x gradient of the row's own log p, s) for every layer, from the last to the first.
        FloatingPointError: the gradient was not finite, everything taken in this pass has to be thrown away"""
        bad = []

        def sink(key, y):
            if y.requires_grad:
                a = y.detach().cpu() if getattr(self, "offload", False) else y.detach()  # long texts: the values wait in main memory

                def got(G):
                    if not bad and not torch.isfinite(G).all():
                        bad.append(key)
                    if not bad:
                        take(key, a.to(G.device), G.detach(), self.gs)
                y.register_hook(got)
        self.sink, self.light = sink, True
        try:
            with torch.enable_grad():
                h = self.run(self.past(prefix, len(ys)), self.pad(reg, ys), w, ix, act=False, grad=True).last_hidden_state
                hg, lp = torch.zeros_like(h, dtype=torch.float32), []
                for r, y in enumerate(ys):
                    at = slice(len(reg) - 1, len(reg) - 1 + len(y))
                    s, hg[r, at] = self.logp(h[r, at], y, True)
                    lp.append(float(s))
                self.target, self.gs = sc, sc / float(hg.abs().max())
                h.backward((hg * self.gs).to(h.dtype))
        finally:
            self.sink, self.light = None, False
        if bad:
            raise FloatingPointError(f"gradient not finite at {bad[0]}, largest value {sc}")
        return lp


def selftest():
    AB, m = C.tiny()
    m.model.language_model = m.model
    from cptn_path_v1 import Path_
    rng = random.Random(0)
    ids = [rng.randrange(1024) for _ in range(300)]
    r0, steer = 120, [(120, 180), (220, 280)]
    ys = [[rng.randrange(1024) for _ in range(k)] for k in (12, 9, 14, 5)]
    spec = {"P": {2: ([3, 50], [.6, -.9]), 5: ([7], [.6])}, "L": {1: ([9], [.9]), 5: ([7, 9], [-.5, .4])}}
    E = Rows(m)
    E.cases(spec)
    reg, n = ids[r0:], len(ids) - r0 + 13
    w = torch.zeros(n)
    for a, b in steer:
        w[a - r0:b - r0] = 1
    ix = torch.tensor([0] * len(reg) + [1] * 13)
    gen = torch.Generator().manual_seed(1)
    E.mu = {k: torch.randn(2, E.I if k[1] == 0 else E.H[k[0]] * E.hd[k[0]], generator=gen) * .1 for k in E.off}
    nodes = [(1, 1, 0), (2, 0, 9), (3, 1, 1), (4, 0, 60), (6, 1, 0), (7, 0, 5)]
    S, al = E.mask(nodes), torch.ones(E.Nc, dtype=torch.bool)
    E.parts([S, al])
    plan = {"0": (None, None, None), "P": ("P", None, None), "L": ("L", None, None), "hold": ("P", 0, ("row", 0)), "holdall": ("P", 1, ("row", 0)), "shift": (None, 0, ("row", 1)), "shiftall": (None, 1, ("row", 2)),
            "cut": (None, 0, ("mean",)), "add": (None, 0, ("add", 1.0, 1, 0)), "back": (None, 1, ("add", 1.0, 1, 0))}
    E.setup(list(plan.values()))
    got = {k: [] for k in plan}
    for y in ys:
        k = len(reg) + len(y) - 1
        for name, v in zip(plan, E.lean(ids[:r0], reg, [y] * len(plan), w[:k], ix[:k])):
            got[name].append(v)
    # the same with the tested one-row engine
    P1 = Path_(m)
    it = {"ids": ids, "r0": r0, "steer": steer, "cont": [{"ids": y, "bad": i < 2} for i, y in enumerate(ys)]}
    P1.specs = {"0": None} | {c: P1.spec(s) for c, s in spec.items()}
    mu = {k: v for k, v in E.mu.items()}
    ref = P1.tests(it, {"hold": ("P", S, "0"), "holdall": ("P", al, "0"), "shift": ("0", S, "P"), "shiftall": ("0", al, "L"), "cut": ("0", S, "mean")}, mu)
    lean = lambda v: (v[0] + v[1]) / 2 - (v[2] + v[3]) / 2
    err = {k: abs(lean(got[k]) - ref[k]) for k in ref}
    assert max(err.values()) < 2e-3, err
    assert abs(lean(got["holdall"]) - lean(got["0"])) < 1e-3 and abs(lean(got["shiftall"]) - lean(got["L"])) < 1e-3 and abs(lean(got["P"]) - lean(got["0"])) > 1e-3
    assert abs(lean(got["back"]) - lean(got["P"])) > 1e-6 and max(abs(a - b) for a, b in zip(got["add"], got["0"])) > 1e-4, got
    # gradients: against the one-row engine, for all rows and layers, with padding
    E.setup([(None, None, None), ("P", None, None), ("L", None, None)] * 2)
    keep = {}
    lp = E.backward(ids[:r0], reg, [ys[0]] * 3 + [ys[2]] * 3, w[:len(reg) + 13], ix[:len(reg) + 13], lambda key, a, G, sc: keep.__setitem__(key, (a, G / sc)), 4.0)
    assert len(keep) == len(E.off)
    worst = 0
    for r, (y, c) in enumerate([(ys[0], None), (ys[0], "P"), (ys[0], "L"), (ys[2], None), (ys[2], "P"), (ys[2], "L")]):
        cap = {}
        v, G = P1.lp(it, y, P1.spec(spec[c]) if c else None, True, cap)
        assert abs(v - lp[r]) < 1e-3
        for key in E.off:
            q = len(reg) + len(y) - 1
            a, g = keep[key]
            worst = max(worst, float((a[r, :q] - cap[key]).abs().max()), float((g[r, :q] - (G[key] if G[key] is not None else 0)).abs().max()), float(g[r, q:].abs().max()) if q < g.shape[1] else 0)
    assert worst < 1e-3, worst
    # an add that moves every part by the whole change is not the steered run (changes add up along the layers), but a single first layer is
    first = E.mask([(1, 0, j) for j in range(E.I)])
    E.cases({"F": {1: ([9, 30], [.9, -.8])}})
    E.parts([first])
    E.setup([(None, None, None), ("F", None, None), (None, 0, ("add", 1.0, 1, 0)), (None, 0, ("add", -1.0, 1, 0))])
    q = E.lean(ids[:r0], reg, [ys[0]] * 4, w[:len(reg) + 11], ix[:len(reg) + 11])
    assert abs(q[2] - q[1]) < 1e-3 and abs(q[1] - q[0]) > 1e-4 and (q[3] - q[0]) * (q[1] - q[0]) < 0, q
    r = E.like(S, 1, al & False)
    assert int(r.sum()) == len(nodes) and not (r & S).any()
    print("ROWS_SELFTEST_OK", {k: round(v, 6) for k, v in err.items()}, "gradients", f"{worst:.1e}")


if __name__ == "__main__":
    selftest()
