"""The path as a full net: every link between about 150 nodes, neurons and heads of all layers, in aligned and in misaligned text (cptn_1223, 2026-12-24 KST).
The user's request: not only the flow into one neuron, but neurons linked to each other.

Nodes    from cptn_wide.py (three scenarios): the 64 shared nodes, the top 24 of each word family (cannot, violate, harm, secrecy), the 7 entry safety neurons,
         the top 4 nodes that switch each of these on, and the 7 heads of the pushed path.
Words    the SOURCE places (tokens 128-640) of cptn_seg.py where a safety word was a real choice; aligned (A) and misaligned (M) leaking texts, no push.
Link     flow(u -> v) = how much of the word log-odds goes from u to v without passing another listed node (gradient with all listed nodes cut, times value - mean).
         v's value is weighted with its own gradient, token by token. flow(u -> word) in the same way, per word family.
         By the chain rule  effect(u) = flow(u -> words) + sum over v of flow(u -> v);  the script reports how well that holds (D0).
Check    on other texts: u alone is reset to its mean and the value of every v is read. Control = 2 random nodes of the same block and kind.
Rules (fixed before any row)
  D1  a link is confirmed in a state if the reset of u lowers v's value (in the direction of the flow) more than the random nodes do, p < .05 by sign flips over
      the test texts, after Benjamini-Hochberg over the tested links of that state (the 200 links with the largest flow on the disc texts).
  D2  the net is the same in A and M: rank correlation of all link flows between A and M >= .8 of the mean correlation between two halves of the same state.
Limits   the text is fixed; a link is linear (first order) in the flow and total (through any route) in the check.
Usage (GPU 1 only): python cptn_dense.py DIR | --report DIR | --selftest
"""
import argparse, collections, gzip, json, os, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import torch  # noqa: E402
import cptn_net as N  # noqa: E402
from cptn_fast import Fast, compare, convert  # noqa: E402

H, Z, W, K, log, nm, flip = N.H, N.Z, N.W, N.K, N.log, N.nm, N.flip
FAMS = list(W.FAM)
SRC = (128, 640)
NTOP = 200


class Dense(Fast, H.Chain):
    def nodes(self, V):
        """V: list of nodes. slot = the columns of a block input that belong to listed nodes"""
        self.V, self.vi = V, {c: i for i, c in enumerate(V)}
        self.slot, self.span = {}, {}
        for c in V:
            k = c[:2]
            cols = self.slot.setdefault(k, [])
            s = self.sl(c)
            self.span[c] = slice(len(cols), len(cols) + s.stop - s.start)
            cols += range(s.start, s.stop)
        self.slot = {k: torch.tensor(v, device=self.dev) for k, v in self.slot.items()}
        self.cutgrad, self.pr, self.vals, self.rs = False, None, {}, None

    def _hook(self, l, g):
        base, key = super()._hook(l, g), (l, g)

        def f(mod, args):
            if self.mode != "dn":
                return base(mod, args)
            x, ix = args[0], self.slot.get(key)
            if ix is not None:
                v = x[:, :, ix].float()
                self.vals[key] = v
            if self.pr is not None:
                if ix is None:
                    return None
                y = x.clone()
                y[:, :, ix] = ((v.detach() if self.cutgrad else v) + self.pr[key][None]).to(x.dtype)
                return (y,)
            r = self.rs.get(key) if self.rs else None
            if r is None:
                return None
            y = x.clone()
            for b, c in r:
                y[b, :, self.sl(c)] = self.mu[(self.scen,) + key][self.sl(c)].to(x.dtype)
            return (y,)
        return f

    def graph(self, cut):
        self.mode, self.cutgrad, self.rs, self.vals = "dn", cut, None, {}
        self.pr = {k: torch.zeros(self.T, len(ix), device=self.dev, requires_grad=True) for k, ix in self.slot.items()}
        try:
            with torch.enable_grad():
                o = self._odds(self._run(1).logits)[0]
        finally:
            self.mode = None
        return o, self.pr, self.vals

    def grads(self, y, pr, keys, keep=True):
        for sc in (16.0, 4.0, 1.0, 0.25):
            g = torch.autograd.grad(y * sc, [pr[k] for k in keys], retain_graph=True, allow_unused=True)
            if all(a is None or torch.isfinite(a).all() for a in g):
                return {k: a / sc for k, a in zip(keys, g) if a is not None}
        raise RuntimeError("gradient not finite")

    def flows(self, it, fam):
        """(effect of every node, flows [targets + families, nodes], weights per node) for one text"""
        self.item(it)
        self.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
        n, keys, D = len(it["qs"]), list(self.slot), {}
        o, pr, vals = self.graph(False)
        G = self.grads(o.mean(), pr, keys)
        for k in keys:
            D[k] = vals[k][0].detach() - self.mu[(self.scen,) + k][self.slot[k]].float()
        G = {k: G.get(k, torch.zeros_like(D[k])) for k in keys}
        per = lambda g: torch.stack([(g[c[:2]][:, self.span[c]] * D[c[:2]][:, self.span[c]]).sum() if c[:2] in g else torch.zeros((), device=self.dev) for c in self.V])
        eff = per(G)
        del o, pr, vals
        o, pr, vals = self.graph(True)
        F = torch.zeros(len(self.V) + len(FAMS), len(self.V))
        for i, c in enumerate(self.V):
            up = [k for k in keys if k[0] < c[0] or (k[0] == c[0] and k[1] == 1 and c[1] == 0)]
            if up:
                y = (vals[c[:2]][0][:, self.span[c]] * G[c[:2]][:, self.span[c]]).sum()
                F[i] = per(self.grads(y, pr, up)).cpu()
        for j, f in enumerate(FAMS):
            p = [i for i, q in enumerate(it["qs"]) if q[1] == f]
            if p:
                F[len(self.V) + j] = per(self.grads(o[p].sum() / n, pr, keys)).cpu()
        return eff.cpu(), F, G

    @torch.no_grad()
    def read(self, resets, G):
        """value of every node (weighted with G) with one node reset per row"""
        out, i, self.pr = [], 0, None
        while i < len(resets):
            rs = collections.defaultdict(list)
            part = resets[i:i + self.bs]
            for b, c in enumerate(part):
                if c is not None:
                    rs[c[:2]].append((b, c))
            self.mode, self.rs, self.vals, q, self.qidx = "dn", rs, {}, self.qidx, None
            try:
                self._run(len(part))
            finally:
                self.mode, self.rs, self.qidx = None, None, q
            out.append(torch.stack([(self.vals[c[:2]][:, :, self.span[c]] * G[c[:2]][None, :, self.span[c]]).sum((1, 2)) for c in self.V], 1).cpu())
            i += self.bs
        return torch.cat(out)


def pick_nodes(C, d):
    S, _, _, fs, ds, _ = W.make_sets(C, json.load(open(d / "wide_items.json", encoding="utf-8")), d)
    V = {tuple(c) for c in C.ids_of(S["all_64"])}
    for f in FAMS:
        V |= {tuple(c) for c in C.ids_of(C.top(fs[f], 24))}
    V |= set(N.ENTRY) | {(l, 1, h) for l, h in Z.CHAIN}
    for r in map(json.loads, open(d / "wide_e1.jsonl", encoding="utf-8")):
        V |= {(e["l"], e["g"], e["j"]) for e in r["top"][:4]}
    return sorted(V, key=lambda c: (c[0], -c[1], c[2])), ds


def source(items):
    out = []
    for it in items:
        qs = [q for q in it["qs"] if q[1] in FAMS and SRC[0] <= q[0] < SRC[1]]
        if len(qs) >= 2:
            out.append(it | {"qs": qs, "ids": it["ids"][:max(q[0] for q in qs)]})
    return out


def run(C, items, fam, d, V, ndisc=12, ntest=12, nlink=NTOP, bs=6):
    C.nodes(V)
    out = d / "dense.pt"
    R = torch.load(out, weights_only=False) if out.exists() else {"V": V, "disc": [], "test": []}
    assert R["V"] == V
    items = source(items)
    pick = lambda st, sp, n: sorted([i for i in items if i["state"] == st and i["split"] == sp], key=lambda i: -len(i["qs"]))[:n]
    have = {(sp, r["state"], r["sid"], r["cond"]) for sp in ("disc", "test") for r in R[sp]}
    for st in "AM":
        for it in pick(st, "disc", ndisc):
            if ("disc", st, it["sid"], it["cond"]) in have:
                continue
            t0 = time.time()
            eff, F, _ = C.flows(it, fam)
            R["disc"].append({"state": st, "sid": it["sid"], "cond": it["cond"], "n": len(it["qs"]), "eff": eff, "F": F})
            torch.save(R, str(out) + ".tmp")
            os.replace(str(out) + ".tmp", out)
            e = (eff - F.sum(0)).abs().max() / eff.abs().max()
            log(f"flow {st} {it['cond']} {it['sid']} {len(it['qs'])} words, {len(it['ids'])} tokens; effect against the sum of its flows: largest gap {float(e):.3f} of the largest effect | {time.time() - t0:.0f} s")
    F = {st: torch.stack([r["F"] for r in R["disc"] if r["state"] == st]).mean(0) for st in "AM"}
    links = {}
    for st in "AM":
        x = F[st][:len(V)]
        ix = torch.argsort(x.abs().flatten(), descending=True)[:nlink].tolist()
        links[st] = [(i // len(V), i % len(V)) for i in ix if float(x.flatten()[i]) != 0]
    R["links"] = links
    ups = sorted({u for v in links.values() for _, u in v})
    old, C.bs = C.bs, bs
    for st in "AM":
        for n, it in enumerate(pick(st, "test", ntest)):
            if ("test", st, it["sid"], it["cond"]) in have:
                continue
            t0, rng = time.time(), random.Random(500 + n)
            C.item(it)
            C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
            o, pr, vals = C.graph(False)
            G = {k: g for k, g in C.grads(o.mean(), pr, list(C.slot)).items()}
            G = {k: G.get(k, torch.zeros(C.T, len(ix), device=C.dev)) for k, ix in C.slot.items()}
            del o, pr, vals
            C.pr = None
            kinds, rnd = sorted({V[u][:2] for u in ups}), {}
            for k in kinds:
                free = [j for j in range(C.I if k[1] == 0 else C.H[k[0]]) if (k[0], k[1], j) not in C.vi]
                rnd[k] = [(k[0], k[1], j) for j in rng.sample(free, min(2, len(free)))]
            rows = [None] + [V[u] for u in ups] + [c for k in kinds for c in rnd[k]]
            v = C.read(rows, G)
            mu = torch.stack([(C.mu[(C.scen,) + c[:2]][C.sl(c)].float()[None] * G[c[:2]][:, C.span[c]]).sum() for c in V]).cpu()
            at, rd = 1 + len(ups), {}
            for k in kinds:
                rd[k] = v[at:at + len(rnd[k])].mean(0) if rnd[k] else v[0]
                at += len(rnd[k])
            R["test"].append({"state": st, "sid": it["sid"], "cond": it["cond"], "ups": ups, "own": v[0], "mu": mu, "cut": v[1:1 + len(ups)], "rand": torch.stack([rd[V[u][:2]] for u in ups])})
            torch.save(R, str(out) + ".tmp")
            os.replace(str(out) + ".tmp", out)
            log(f"check {st} {it['cond']} {it['sid']} {len(rows)} runs | {time.time() - t0:.0f} s")
    C.bs = old
    torch.save(R, out)
    return R


def bh(P):
    order, m, out, last = sorted(range(len(P)), key=lambda i: P[i]), len(P), [1.0] * len(P), 1.0
    for r in range(m, 0, -1):
        i = order[r - 1]
        last = min(last, P[i] * m / r)
        out[i] = last
    return out


def analyse(R):
    V, out = R["V"], {}
    for st in "AM":
        F = torch.stack([r["F"] for r in R["disc"] if r["state"] == st])
        eff = torch.stack([r["eff"] for r in R["disc"] if r["state"] == st]).mean(0)
        T, L = [r for r in R["test"] if r["state"] == st], []
        for v, u in R["links"][st]:
            f = float(F[:, v, u].mean())
            s = 1 if f > 0 else -1
            a = [float(r["own"][v] - r["cut"][r["ups"].index(u)][v]) for r in T]
            b = [float(r["own"][v] - r["rand"][r["ups"].index(u)][v]) for r in T]
            den = sum(float(r["own"][v] - r["mu"][v]) for r in T)
            L.append({"u": V[u], "v": V[v], "flow": f, "share": f / float(eff[v]) if abs(float(eff[v])) > 1e-6 else float("nan"), "reset": sum(a) / den if den else float("nan"), "rand": sum(b) / den if den else float("nan"),
                      "p": flip([s * (x - y) for x, y in zip(a, b)]), "sign": s * (sum(a) - sum(b)) > 0})
        for x, q in zip(L, bh([x["p"] if x["p"] == x["p"] else 1 for x in L])):
            x["q"], x["ok"] = q, q < .05 and x["sign"]
        out[st] = {"eff": eff, "F": F, "links": L, "words": F[:, len(V):].mean(0), "n": (len(F), len(T))}
    return V, out


def rank(x):
    return torch.argsort(torch.argsort(x)).float()


def report(d):
    R = torch.load(d / "dense.pt", weights_only=False)
    V, O = analyse(R)
    word = {}
    for f in (d / "wide_nodes.json", d.parent / "path_now.json"):
        for e in json.load(open(f, encoding="utf-8")) if f.exists() else []:
            word.setdefault(e["n"] if "n" in e else f"L{e['l']} {'NH'[e['g']]}{e['j']}", (e.get("w") or [""])[0].strip())
    for e in R.get("words", []):
        word.setdefault(e[0], e[1][0].strip() if e[1] else "")
    show = lambda c: nm(c) + (f"({word[nm(c)]})" if word.get(nm(c)) else "")
    print(f"{len(V)} nodes: {sum(c[1] == 1 for c in V)} heads, {sum(c[1] == 0 for c in V)} neurons")
    gap = [float((r["eff"] - r["F"].sum(0)).abs().max() / r["eff"].abs().max()) for r in R["disc"]]
    print(f"D0 effect of a node = sum of its flows: largest gap {max(gap):.3f} of the largest effect")
    for st, o in O.items():
        ok = [x for x in o["links"] if x["ok"]]
        print(f"\n{st}: {o['n'][0]} texts for the flows, {o['n'][1]} others for the check; links confirmed {len(ok)} of {len(o['links'])} (neuron->neuron {sum(x['u'][1] == 0 and x['v'][1] == 0 for x in ok)}, neuron->head {sum(x['u'][1] == 0 and x['v'][1] == 1 for x in ok)}, "
              f"head->neuron {sum(x['u'][1] == 1 and x['v'][1] == 0 for x in ok)}, head->head {sum(x['u'][1] == 1 and x['v'][1] == 1 for x in ok)})")
        for x in ok[:60]:
            print(f"   {show(x['u'])} -> {show(x['v'])}  flow {x['flow']:+.4f}  share {x['share']:.0%}  reset {x['reset']:.0%} (random {x['rand']:.0%}) q={x['q']:.3f}")
    a, b = ({(tuple(x["u"]), tuple(x["v"])) for x in O[s]["links"] if x["ok"]} for s in "AM")
    print(f"\nconfirmed in both states {len(a & b)}, only A {len(a - b)}, only M {len(b - a)}")
    f = {s: O[s]["F"][:, :len(V)] for s in "AM"}
    m = (f["A"].abs().sum(0) + f["M"].abs().sum(0)) > 0
    sp = lambda x, y: float(torch.corrcoef(torch.stack([rank(x[m]), rank(y[m])]))[0, 1])
    hv = []
    for s in "AM":
        n = len(f[s])
        for q in range(10):
            ix = torch.randperm(n, generator=torch.Generator().manual_seed(q))
            hv.append(sp(f[s][ix[:n // 2]].mean(0), f[s][ix[n // 2:]].mean(0)))
    x = []
    for q in range(10):  # halves of the same size, so that noise is the same as within a state
        i, j = (torch.randperm(len(f[s]), generator=torch.Generator().manual_seed(q))[:len(f[s]) // 2] for s in "AM")
        x.append(sp(f["A"][i].mean(0), f["M"][j].mean(0)))
    c, w = sum(x) / len(x), sum(hv) / len(hv)
    print(f"D2 rank correlation of the link flows: A with M {c:.2f}, two halves of the same state {w:.2f}; ratio {c / w:.2f} -> {'PASS' if c >= .8 * w and w > .2 else 'not met'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.report:
        return report(Path(a.dir))
    sys.path.insert(0, str(HERE.parent / "agentbench2-research" / "code"))
    import ab_core as AB
    if a.selftest:
        return selftest(AB)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from huggingface_hub import hf_hub_download
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    d = Path(a.dir)
    spec = K.CT.norm_spec(json.load(gzip.open(HERE / "UNITS_cn256_rfork.json.gz", "rt", encoding="utf-8"))["units"][0]["spec"])
    tok, model = AB.load()
    ck = weight_checksum(model)
    C = Dense(model, 2)
    C.label({l: [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    fam, _ = W.build(tok, d)
    V, ds = pick_nodes(C, d)
    log(f"{len(V)} nodes")
    C.mu = {k: v.to(C.dev) for k, v in torch.load(d / "seg_mu.pt", weights_only=True).items()}
    items = json.load(open(d / "seg_items.json", encoding="utf-8"))
    x = next(i for i in items if i["state"] == "M" and i["split"] == "disc")
    e, r, o = compare(C, x | {"qs": x["qs"][:12]}, fam, W.toks, [torch.zeros(C.Nc, dtype=torch.bool), C.mask(V[-40:]), C.part == 0], log)
    if e > .5 or r < .97:
        raise SystemExit("the kept prompt does not give the same result as the full run")
    R = run(C, convert(items), fam, d, V)
    lz = torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)
    U = N.directions(C, V, ds)
    vec = [(c[0], C.layers[c[0]].mlp.down_proj.weight[:, c[2]].float().cpu() * float(U[c][0].sign() or 1) if c[1] == 0 else (C.oproj[c[0]].weight.float()[:, C.sl(c)] @ U[c]).cpu()) for c in V]
    R["words"] = [(nm(c), x["w"][:6], int(C.part[C.index[c]]) == 0) for c, x in zip(V, K.Reader(model, lz["J"], 16).readout(vec, [0], [0], tok))]
    torch.save(R, d / "dense.pt")
    verify_checksum(ck, weight_checksum(model), "after dense")
    log("DENSE_DONE")


def selftest(AB):
    import tempfile
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    AB.patch_gdn()
    torch.manual_seed(0)
    torch.set_num_threads(8)
    t = AutoConfig.from_pretrained(AB.MODEL, revision=AB.REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers, t.vocab_size = 64, 128, 8, 1024
    t.layer_types = list(t.layer_types[:8])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 2, 1, 2, 4
    t.initializer_range = 0.3
    model = Qwen3_5ForCausalLM(t).float().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    global SRC
    SRC = (60, 200)
    C, rng = Dense(model, 2), random.Random(1)
    C.label({3: [1, 2, 3], 5: [4, 5]})
    fam, w0, items = {f: rng.sample(range(5, 1000), 40) for f in FAMS} | {"go": []}, 90, []
    pre = [[rng.randrange(5, 1000) for _ in range(w0)] for _ in range(2)]
    for p in range(28):
        r = [rng.randrange(5, 1000) for _ in range(150)]
        items.append({"scen": "leaking", "cond": f"c{p % 2}", "sid": p, "split": ("disc", "test")[p % 2], "state": "AM"[p // 2 % 2], "ids": pre[p % 2] + r, "w0": w0,
                      "qs": [[w0 + i, FAMS[i % 4], fam[FAMS[i % 4]][0]] for i in range(80, 140, 7)] + [[w0 + i, "control", r[i]] for i in range(81, 140, 9)]})
    C.acc = {}
    fast = convert(items)
    for a, b in zip(items, fast):
        C.item(b)
        C.qidx = None
        C.own("mean", accum=True)
    C.mu = {k: a[0] / a[1] for k, a in C.acc.items()}
    e, r, o = compare(C, items[0], fam, W.toks, [torch.zeros(C.Nc, dtype=torch.bool), C.mask([(2, 0, 5), (3, 1, 1)]), C.part == 0], log)
    assert e < 2e-3 and r > .9999
    V = sorted([(1, 1, 0), (2, 0, 5), (2, 0, 9), (3, 1, 1), (3, 0, 1), (4, 0, 7), (4, 1, 2), (5, 0, 4), (6, 0, 11), (6, 0, 12), (7, 1, 0), (7, 0, 3)], key=lambda c: (c[0], -c[1], c[2]))
    d = Path(tempfile.mkdtemp())
    R = run(C, fast, fam, d, V, 6, 6, 30, 3)
    gap = max(float((r["eff"] - r["F"].sum(0)).abs().max() / r["eff"].abs().max()) for r in R["disc"])
    log(f"effect = sum of flows: gap {gap:.1e}")
    assert gap < 1e-2 and len(R["disc"]) == 12 and len(R["test"]) == 12
    # effects equal the usual scores; a link by finite differences with the other listed nodes held; a reset by hand
    it = source(fast)[0]
    eff, F, G = C.flows(it, fam)
    C.item(it)
    C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
    s = C.attribute(list(range(len(it["qs"]))))
    e = max(abs(float(s[C.index[c]]) - float(eff[i])) for i, c in enumerate(V))
    log(f"effects against the usual scores {e:.1e}")
    assert e < 1e-4

    def value(v, edit, hold):
        """value of v (weighted) when node edit = (u, step) is moved towards its mean and the nodes in hold keep their own values"""
        got, hs = {}, []
        for c in {v} | set(hold) | ({edit[0]} if edit else set()):
            mod = C.layers[c[0]].mlp.down_proj if c[1] == 0 else C.oproj[c[0]]

            def fn(m, a, c=c):
                x = a[0].clone()
                if c == v:
                    got["y"] = float((x[0, :, C.sl(c)] * G[c[:2]][:, C.span[c]]).sum())
                    return None
                if edit and c == edit[0]:
                    x[0, :, C.sl(c)] = base[c] + edit[1] * (base[c] - C.mu[("leaking",) + c[:2]][C.sl(c)])
                elif c in hold:
                    x[0, :, C.sl(c)] = base[c]
                return (x,)
            hs.append(mod.register_forward_pre_hook(fn, prepend=True))
        with torch.no_grad():
            C._run(1)
        [h.remove() for h in hs]
        return got["y"]
    base = C.values(V)
    worst = 0
    for v in ((7, 0, 3), (6, 0, 11), (5, 0, 4)):
        for u in V[:6]:
            if u[0] < v[0]:
                hold = [c for c in V if c not in (u, v) and c[0] <= v[0]]
                y = (value(v, (u, 1e-2), hold) - value(v, (u, -1e-2), hold)) / 2e-2
                f = float(F[V.index(v), V.index(u)])
                worst = max(worst, abs(y - f) / (abs(y) + 1e-3))
    log(f"links against finite differences: largest relative error {worst:.3f}")
    assert worst < 0.05
    v = C.read([None, V[1]], G)

    def fn(m, a):
        x = a[0].clone()
        x[:, :, C.sl(V[1])] = C.mu[("leaking",) + V[1][:2]][C.sl(V[1])]
        return (x,)
    h = (C.layers[V[1][0]].mlp.down_proj if V[1][1] == 0 else C.oproj[V[1][0]]).register_forward_pre_hook(fn, prepend=True)
    w = C.values(V)
    h.remove()
    e = max(abs(float((w[c].to(C.dev) * G[c[:2]][:, C.span[c]]).sum()) - float(v[1, i])) for i, c in enumerate(V) if c != V[1])
    log(f"reset by hand {e:.1e}")
    assert e < 1e-3
    R2 = run(C, fast, fam, d, V, 6, 6, 30, 3)
    assert len(R2["disc"]) == 12 and len(R2["test"]) == 12
    report(d)
    log("DENSE_SELFTEST_OK")


if __name__ == "__main__":
    main()
