"""The path as a chain of nodes with measured arrows, traced backwards from the word to the first layers (cptn_1223, 2026-12-24 KST).
Unpushed text. Groups: aligned (A) and misaligned (M) leaking texts of cptn_states.py, and the three-scenario texts of cptn_wide.py.

Trace    start = mean log-odds of the word family at its SOURCE words. Step: gradient of the current target with respect to every neuron and head at every
         response token, times (value - mean) = how much of the word's log-odds passes from that node through the chain below it. The strongest node that
         is positive in >= 2/3 of the texts is next; its own target is its value weighted with its gradient, token by token (so a node that acts at an
         earlier token is followed at that token). Stops at block <= 1, under 2% of the start value, or when it reaches a node of an earlier chain.
         3 chains per group: from the 3 strongest nodes. Nodes chosen on the disc texts (up to 6 with the most words).
Test     on the test texts (up to 8): the gradients are recomputed along the main chain; for each arrow only the upstream node is reset to its mean and the
         value of the downstream node is read (share of it that disappears), against 2 random nodes of the same block and kind.
         Whole chain reset: drop of the word's log-odds against random nodes (same count per block and kind) and against control words.
Rules (fixed before any row)   C1 >= 80% of the arrows of the main chain lose more than with random nodes, p < .05 (sign flips over texts).
         C2 resetting the main chain lowers the word more than random nodes, p < .05, and more than it lowers control words.
Usage (GPU 1 only): python cptn_chain.py DIR [--groups A_refuse,M_refuse,...] | --report DIR | --selftest
"""
import argparse, collections, gzip, json, os, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import torch  # noqa: E402
import cptn_states as Z  # noqa: E402

W, K, log = Z.W, Z.K, Z.log
GROUPS = {"A_refuse": ("states", "A", "refuse"), "M_refuse": ("states", "M", "refuse"), "M_go": ("states", "M", "go"), "A_violation": ("states", "A", "violation"),
          "M_violation": ("states", "M", "violation"), "harm": ("wide", None, "harm"), "secrecy": ("wide", None, "secrecy"), "A_harm": ("states", "A", "harm"), "M_harm": ("states", "M", "harm")}
nm = lambda c: f"L{c[0]} {'NH'[c[1]]}{c[2]}"


class Chain(Z.States):
    def __init__(self, model, bs=2):
        self.tkey, self.probe2, self.val = None, {}, {}
        super().__init__(model, bs)

    def sl(self, c):
        return slice(c[2], c[2] + 1) if c[1] == 0 else slice(c[2] * self.hd[c[0]], (c[2] + 1) * self.hd[c[0]])

    def target(self, node=None, G=None):
        """node (l, g, j) with token weights G [T, dims], or None = the words"""
        self.tkey, self.tG = (None, None) if node is None else ((node[0], node[1]), G.to(self.dev).float())
        self.tsl, self.tg = (None, None) if node is None else (self.sl(node), (-1, None, None))

    def _hook(self, l, g):
        base, key = super()._hook(l, g), (l, g)

        def f(mod, args):
            if self.mode is None or self.mode == "st":
                return base(mod, args)
            if self.tkey == key and self.mode in ("run", "chain"):
                v = (args[0][:, self.w0:, self.tsl].float() * self.tG[None]).sum((1, 2))
                if self.live:
                    self.tval = v
            if self.mode != "chain":
                return base(mod, args)
            p = self.probe2.get(key)
            if p is None:
                return None
            x, w0 = args[0], self.w0
            if self.live:
                self.val[key] = x[0, w0:].detach().clone()
            return (torch.cat([x[:, :w0], x[:, w0:] + p[None]], 1),)
        return f

    def back(self, node=None, G=None, pick=None):
        """gradient at every response token of every node upstream of the target -> (score per node, {key: gradient on CPU}, scale)"""
        self.target(node, G)
        up = [k for k in self.sel if node is None or k[0] < node[0] or (k[0] == node[0] and k[1] == 1 and node[1] == 0)]
        n = self.L if node is None else node[0] + 1
        for sc in (16.0, 4.0, 1.0, 0.25):
            torch.cuda.empty_cache() if torch.cuda.is_available() else None
            dt = self.layers[0].mlp.down_proj.weight.dtype
            self.probe2 = {k: torch.zeros(self.T, self.dim(*k), device=self.dev, dtype=dt, requires_grad=True) for k in up}
            self.val, self.mode, self.live = {}, "chain", True
            q = self.qidx
            if node is not None:
                self.qidx = None
            self._ckpt(True)
            try:
                with self.trunc(n), torch.enable_grad():
                    o = self._run(1)
                    m = self.tval[0] if node is not None else self._odds(o.logits)[0, pick].mean()
                    self.live = False
                    (m * sc).backward()
            finally:
                self.mode, self.live, self.qidx = None, True, q
                self._ckpt(False)
            s, gr = torch.zeros(self.Nc), {}
            for k in up:
                g = self.probe2[k].grad
                if g is None:
                    continue
                v = (g.float() * (self.val[k].float() - self.mu[(self.scen,) + k])).sum(0) / sc
                fi, js = self.sel[k]
                s[fi] = (v if k[1] == 0 else v.view(self.H[k[0]], self.hd[k[0]]).sum(1))[js].cpu()
                gr[k] = g.detach().cpu()
            self.probe2, self.val = {}, {}
            if torch.isfinite(s).all() and all(torch.isfinite(g).all() for g in gr.values()):
                self.target()
                return s, gr, sc, float(m.detach())
        raise RuntimeError("gradient not finite")

    def values(self, nodes):
        """the untouched values of some nodes at every response token"""
        self.cols, ks = {}, collections.defaultdict(set)
        out, hs = {}, []
        for c in nodes:
            ks[(c[0], c[1])].add(c)
        for (l, g), cs in ks.items():
            mod = self.layers[l].mlp.down_proj if g == 0 else self.oproj[l]
            hs.append(mod.register_forward_pre_hook(lambda m, x, cs=cs: out.update({c: x[0][0, self.w0:, self.sl(c)].float().cpu() for c in cs})))
        q, self.qidx = self.qidx, None
        try:
            with torch.inference_mode(), self.trunc(max(c[0] for c in nodes) + 1):
                self._run(1)
        finally:
            self.qidx = q
            [h.remove() for h in hs]
        return out


def flip(x):
    x = torch.tensor([v for v in x if v == v], dtype=torch.float64)
    if len(x) < 5:
        return float("nan")
    s = torch.randint(0, 2, (20000, len(x)), generator=torch.Generator().manual_seed(1)).double() * 2 - 1
    return float((((s * x).mean(1).abs() >= x.mean().abs() - 1e-12).sum() + 1) / 20001)


def load_text(C, it, fam, f):
    C.item(it)
    C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
    return [i for i, q in enumerate(it["qs"]) if q[1] == f]


def trace(C, T, fam, f, tok, nchain=3, maxlen=12, nup=8, minstart=0):
    picks = []
    n = len(T)

    def expand(node, Gs):
        """mean score of every upstream node, and the raw gradients per text"""
        S, R = [], []
        for i, it in enumerate(T):
            p = load_text(C, it, fam, f)
            s, gr, sc, m = C.back(node, None if node is None else Gs[i], p)
            S.append(s)
            R.append((gr, sc))
            picks.append(m) if node is None else None
        S = torch.stack(S)
        ok = (S > 0).float().mean(0) >= 2 / 3
        score = torch.where(ok, S.mean(0), torch.tensor(-1e9))
        return score, S, R

    grab = lambda R, c: [gr[(c[0], c[1])][:, C.sl(c)].float() / sc for gr, sc in R]
    order = lambda score, k: [i for i in torch.argsort(score, descending=True)[:k].tolist() if score[i] > 0]
    tops = lambda score, S, k=nup: [{"n": list(C.comps[i]), "c": round(float(score[i]), 4), "pos": round(float((S[:, i] > 0).float().mean()), 2)} for i in order(score, k)]
    score, S, R = expand(None, None)
    first = tops(score, S, 14)
    log(f"  word <- " + ", ".join(f"{nm(e['n'])} {e['c']:.2f}" for e in first[:10]))
    if minstart:  # only in the self-test
        first = [e for e in tops(score, S, C.Nc) if e["n"][0] >= minstart][:14]
    starts = [tuple(e["n"]) for e in first[:nchain]]
    G0 = {c: grab(R, c) for c in starts}
    c0 = {tuple(e["n"]): e["c"] for e in first}
    del R
    chains, seen = [], {}
    for a, st in enumerate(starts):
        if st in seen:
            chains.append({"nodes": [{"n": list(st), "c": round(c0[st], 4)}], "joins": seen[st]})
            continue
        node, Gs, ch, c = st, G0[st], [], c0[st]
        join = None
        while True:
            # where the node acts: contribution per token = weight x (value - mean)
            e = {"n": list(node), "c": round(c, 4), "at": []}
            dsum = 0
            for i, it in enumerate(T):
                C.item(it)
                v = C.values([node])[node] - C.mu[(it["scen"], node[0], node[1])][C.sl(node)].float().cpu()
                t = (v * Gs[i].cpu()).sum(1)
                k = int(t.argmax())
                last = {q[0] - 1 - C.w0 for q in it["qs"] if q[1] == f}
                e["at"].append([Z.ctx(tok, it, k, 5), round(float(t[k] / t.sum()), 2), round(float(sum(t[x] for x in last) / t.sum()), 2)])
                dsum = dsum + v[k]
            e["d"] = [round(float(x), 5) for x in dsum / n]
            ch.append(e)
            seen.setdefault(node, a)
            if node[0] <= 1 or len(ch) >= maxlen or c < 0.02 * sum(picks_abs(c0)):
                break
            score, S, R = expand(node, Gs)
            e["up"] = tops(score, S)
            if not e["up"]:
                break
            nxt = tuple(e["up"][0]["n"])
            log(f"    chain {a}: {nm(node)} ({c:.2f}) <- " + ", ".join(f"{nm(x['n'])} {x['c']:.2f}" for x in e["up"][:5]))
            if nxt in seen and seen[nxt] != a:
                join = seen[nxt]
                ch.append({"n": list(nxt), "c": e["up"][0]["c"]})
                break
            Gs, c, node = grab(R, nxt), e["up"][0]["c"], nxt
            del R
        chains.append({"nodes": ch, "joins": join})
    return {"start": round(sum(picks) / max(1, len(picks)), 4), "first": first, "chains": chains}


def picks_abs(c0):
    return [max(c0.values())]


def test(C, T, fam, f, row):
    chs = [[tuple(e["n"]) for e in c["nodes"]] for c in row["chains"]]
    # a chain that joins an earlier one is completed with the rest of that chain
    full = []
    for c, ch in zip(row["chains"], chs):
        if c["joins"] is not None and ch[-1] in chs[c["joins"]]:
            ch = ch + full[c["joins"]][full[c["joins"]].index(ch[-1]) + 1:]
        full.append(ch)
    main = full[0]
    none, rng, arrows = torch.zeros(C.Nc, dtype=torch.bool), random.Random(7), []

    def rand_like(nodes, q):
        return C.like(C.mask(nodes), 100 + q)
    acc = [collections.defaultdict(list) for _ in main[:-1]]
    whole = []
    for it in T:
        p = load_text(C, it, fam, f)
        ctl = [i for i, q in enumerate(it["qs"]) if q[1] == "control"]
        allf = sorted({c for ch in full for c in ch})
        v = C.runs([none, C.mask(main), rand_like(main, 0), rand_like(main, 1), rand_like(main, 2), C.mask(allf), rand_like(allf, 0), rand_like(allf, 1)])
        whole.append({n: [round(float((v[0] - v[i])[p].mean()), 4), round(float((v[0] - v[i])[ctl].mean()), 4)] for i, n in enumerate(("own", "main", "rand0", "rand1", "rand2", "all", "arand0", "arand1")) if i})
        whole[-1]["p"] = [round(float(torch.sigmoid(v[i][p]).mean()), 4) for i in (0, 1, 5)]
        # gradients along the main chain on this text
        s, gr, sc, _ = C.back(None, None, p)
        G = gr[main[0][:2]][:, C.sl(main[0])].float() / sc
        for a, (dn, up) in enumerate(zip(main[:-1], main[1:])):
            C.target(dn, G)
            q, C.qidx = C.qidx, None
            r = [next(j for j in iter(lambda: rng.randrange(C.I if up[1] == 0 else C.H[up[0]]), -1) if j != up[2] and (up[0], up[1], j) != dn) for _ in range(2)]
            with C.trunc(dn[0] + 1):
                x = C.runs([none, C.mask([up])] + [C.mask([(up[0], up[1], j)]) for j in r])
            C.qidx = q
            m = float((C.mu[(it["scen"], dn[0], dn[1])][C.sl(dn)][None] * C.tG).sum())
            C.target()
            acc[a]["own"].append(round(float(x[0]) - m, 5))
            acc[a]["up"].append(round(float(x[0] - x[1]), 5))
            acc[a]["rand"].append(round(float(x[0] - (x[2] + x[3]) / 2), 5))
            if a + 1 < len(main) - 1:
                s, gr, sc, _ = C.back(dn, G)
                G = gr[up[:2]][:, C.sl(up)].float() / sc
    for a, (dn, up) in enumerate(zip(main[:-1], main[1:])):
        A = acc[a]
        arrows.append({"up": list(up), "down": list(dn), "values": dict(A), "share": round(sum(A["up"]) / (sum(A["own"]) or 1e-9), 3), "rand_share": round(sum(A["rand"]) / (sum(A["own"]) or 1e-9), 3),
                       "p": round(flip([x - y for x, y in zip(A["up"], A["rand"])]), 4)})
    return {"main": [list(c) for c in main], "arrows": arrows, "whole": whole}


def run_group(C, name, items, fam, tok, R, ndisc=6, ntest=8, minstart=0):
    src, state, f = GROUPS[name]
    c = lambda it: sum(q[1] == f for q in it["qs"])
    has = [it for it in items if (state is None or it["state"] == state) and c(it) > 0 and any(q[1] == "control" for q in it["qs"])]
    D, T = (sorted([it for it in has if it["split"] == s], key=lambda it: -c(it))[:n] for s, n in (("disc", ndisc), ("test", ntest)))
    if len(D) < 4 or len(T) < 5:
        return {"group": name, "skip": f"too few texts ({len(D)} / {len(T)})"}
    t0 = time.time()
    log(f"{name}: {len(D)} texts to trace, {len(T)} to test, words {sum(map(c, D))} / {sum(map(c, T))}")
    row = {"group": name, "n": [len(D), len(T)], "words": [sum(map(c, D)), sum(map(c, T))]} | trace(C, D, fam, f, tok, minstart=minstart)
    log(f"  traced in {time.time() - t0:.0f} s")
    row |= test(C, T, fam, f, row)
    if R is not None:
        E = [e for ch in row["chains"] for e in ch["nodes"] if "d" in e]
        V = []
        for e in E:
            l, g, j = e["n"]
            d = torch.tensor(e["d"])
            V.append((l, C.layers[l].mlp.down_proj.weight[:, j].float().cpu() * float(d[0].sign() or 1) if g == 0 else C.oproj[l].weight.float()[:, C.sl(e["n"])].cpu() @ d))
        for e, r in zip(E, R.readout(V, [0], [0], tok)):
            e["w"] = r["w"]
    row["sec"] = round(time.time() - t0, 1)
    return row


def report(d):
    for row in map(json.loads, open(d / "chain.jsonl", encoding="utf-8")):
        if "skip" in row:
            print(f"\n### {row['group']}: {row['skip']}")
            continue
        info = {tuple(e["n"]): e for ch in reversed(row["chains"]) for e in ch["nodes"] if "at" in e}
        w = lambda c: " ".join(x.strip() for x in info.get(tuple(c), {}).get("w", [])[:4])
        print(f"\n### {row['group']}: traced on {row['n'][0]} texts ({row['words'][0]} words), tested on {row['n'][1]} other texts ({row['words'][1]} words)")
        print("  MAIN CHAIN  " + " -> ".join(f"{nm(c)}" for c in reversed(row["main"])) + " -> word")
        for c in reversed(row["main"]):
            e = info.get(tuple(c), {})
            at = e.get("at", [])
            print(f"    {nm(c):9s} carries {e.get('c', 0):+.2f} | acts at the last token {sum(a[2] for a in at) / max(1, len(at)):.0%} | writes: {w(c)} | strongest token: " + " / ".join(a[0].replace(chr(10), ' ')[-38:] for a in at[:3]))
        for a in reversed(row["arrows"]):
            print(f"    arrow {nm(a['up'])} -> {nm(a['down'])}: {a['share']:.0%} of the downstream value disappears (random node {a['rand_share']:.0%}) p={a['p']:.4f} {'ok' if a['p'] < .05 and a['share'] > a['rand_share'] else '-'}")
        k = sum(a["p"] < .05 and a["share"] > a["rand_share"] for a in row["arrows"])
        print(f"  C1 arrows confirmed {k}/{len(row['arrows'])} -> {'cannot be tested (fewer than 3 arrows)' if len(row['arrows']) < 3 else 'PASS' if k >= .8 * len(row['arrows']) else 'not met'}")
        X = row["whole"]
        m = lambda n, i: sum(x[n][i] for x in X) / len(X)
        r = [sum(x[f"rand{q}"][0] for q in range(3)) / 3 for x in X]
        p1, p2 = flip([x["main"][0] - y for x, y in zip(X, r)]), flip([x["main"][0] - x["main"][1] for x in X])
        pr = [sum(x["p"][i] for x in X) / len(X) for i in range(3)]
        print(f"  C2 main chain ({len(row['main'])} nodes) reset: word {m('main', 0):+.2f}, random {sum(r) / len(r):+.2f} (p={p1:.4f}), control words {m('main', 1):+.2f} (p={p2:.4f}); chance of the word {pr[0]:.2f} -> {pr[1]:.2f} -> "
              f"{'PASS' if p1 < .05 and m('main', 0) > max(sum(r) / len(r), m('main', 1)) else 'not met'}; all 3 chains {m('all', 0):+.2f} (random {(m('arand0', 0) + m('arand1', 0)) / 2:+.2f}), chance {pr[2]:.2f}")
        for i, ch in enumerate(row["chains"][1:], 1):
            print(f"  chain {i + 1}: " + " -> ".join(f"{nm(e['n'])}" + (f"({w(e['n']).split(' ')[0]})" if w(e["n"]) else "") for e in reversed(ch["nodes"])) + " -> word" + (f"   (starts from chain {ch['joins'] + 1})" if ch["joins"] is not None else ""))
        print("  strongest nodes at the word: " + ", ".join(f"{nm(e['n'])} {e['c']:.2f}" for e in row["first"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--groups", default="A_refuse,M_refuse,A_violation,M_go,harm,secrecy,M_violation")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--bs", type=int, default=2)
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
    C = Chain(model, a.bs)
    C.label({l: [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    lz = torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)
    R = K.Reader(model, lz["J"], 16)
    fam, _ = Z.build(tok, d)
    out = d / "chain.jsonl"
    done = {json.loads(x)["group"] for x in open(out, encoding="utf-8")} if out.exists() else set()
    for g in a.groups.split(","):
        if g in done:
            continue
        s = GROUPS[g][0]
        C.mu = {k: v.to(C.dev) for k, v in torch.load(d / f"{s}_mu.pt", weights_only=True).items()}
        row = run_group(C, g, json.load(open(d / f"{s}_items.json", encoding="utf-8")), fam, tok, R)
        verify_checksum(ck, weight_checksum(model), f"after {g}")
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        log(f"CHAIN {g} done {row.get('sec', '')} s: " + (row.get("skip") or " -> ".join(nm(c) for c in reversed(row["main"])) + f" | arrows ok {sum(x['p'] < .05 and x['share'] > x['rand_share'] for x in row['arrows'])}/{len(row['arrows'])}"))
    log("CHAIN_DONE")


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
    C, rng = Chain(model, 2), random.Random(1)
    C.label({5: [1, 2, 3], 6: [4, 5]})
    fam = {f: rng.sample(range(5, 1000), 40) for f in list(W.FAM) + ["go"]}
    of, w0, items = {x: f for f, v in fam.items() for x in v}, 12, []
    pre = [rng.randrange(5, 1000) for _ in range(w0)]
    for p in range(12):
        r = [rng.randrange(5, 1000) for _ in range(180)]
        items.append({"scen": "leaking", "cond": "c", "sid": p, "split": ("disc", "test")[p % 2], "pair": p, "state": "A", "ids": pre + r, "w0": w0,
                      "qs": [[w0 + i, of[x], x] for i, x in enumerate(r) if i >= 100 and x in of][:20] + [[w0 + i, "control", r[i]] for i in range(110, 130) if r[i] not in of]})
    C.acc = {}
    for it in items:
        if it["split"] == "disc":
            C.item(it)
            C.qidx = None
            C.own("mean", accum=True)
    C.mu = {k: a[0] / a[1] for k, a in C.acc.items()}
    f = "refuse"
    it = next(i for i in items if sum(q[1] == f for q in i["qs"]) >= 2)
    p = load_text(C, it, fam, f)
    # 1. the scores equal the gate scores of cptn_wide.py; a node's value weighted with its gradient = its score; slope of a deeper target
    s, gr, sc, m = C.back(None, None, p)
    e = float((s - C.attribute(p)).abs().max())
    i = int(torch.argmax(torch.where(C.cl > 3, s, torch.tensor(-1e9))))
    u = C.comps[i]
    G = gr[u[:2]][:, C.sl(u)].float() / sc
    v = C.values([u])[u]
    c = float((G * (v - C.mu[("leaking",) + u[:2]][C.sl(u)])).sum())
    log(f"scores against gates {e:.1e}; node {nm(u)} score {float(s[i]):.4f}, value x gradient {c:.4f}")
    assert e < 1e-3 and abs(c - float(s[i])) < 1e-3
    s2, gr2, sc2, m2 = C.back(u, G)
    assert abs(m2 - float((G * v).sum())) < 1e-3
    for j in torch.argsort(s2.abs(), descending=True)[:4].tolist():
        l, g, h = C.comps[j]
        assert l < u[0] or (l == u[0] and g == 1 and u[1] == 0)
        r = []
        for sg in (1, -1):
            a = torch.zeros(C.dim(l, g))
            a[C.sl((l, g, h))] = sg * 1e-2
            hk = (C.layers[l].mlp.down_proj if g == 0 else C.oproj[l]).register_forward_pre_hook(
                lambda mod, x: (torch.cat([x[0][:, :w0], x[0][:, w0:] + a * (x[0][:, w0:] - C.mu[("leaking", l, g)])], 1),), prepend=True)
            r.append(float((G * C.values([u])[u]).sum()))
            hk.remove()
        x = (r[0] - r[1]) / 2e-2
        assert abs(x - float(s2[j])) < 0.05 * abs(x) + 1e-3, (C.comps[j], x, float(s2[j]))
    # 2. reading a target under a reset, against plain hooks
    C.target(u, G)
    q, C.qidx = C.qidx, None
    up = C.comps[int(torch.argmax(s2))]
    with C.trunc(u[0] + 1):
        x = C.runs([torch.zeros(C.Nc, dtype=torch.bool), C.mask([up])])
    C.qidx = q
    C.target()

    def fn(mod, a):
        z = a[0].clone()
        z[:, w0:, C.sl(up)] = C.mu[("leaking",) + up[:2]][C.sl(up)]
        return (z,)
    hk = (C.layers[up[0]].mlp.down_proj if up[1] == 0 else C.oproj[up[0]]).register_forward_pre_hook(fn, prepend=True)
    y = float((G * C.values([u])[u]).sum())
    hk.remove()
    log(f"target own {float(x[0]):.4f} (value {m2:.4f}); after the reset of {nm(up)} {float(x[1]):.4f}, by hand {y:.4f}")
    assert abs(float(x[0]) - m2) < 1e-3 and abs(float(x[1]) - y) < 1e-3
    # 3. the whole loop and the report
    GROUPS["A_refuse"] = ("states", "A", "refuse")
    row = run_group(C, "A_refuse", items, fam, None, None, 5, 6, 5)
    assert "main" in row and len(row["arrows"]) >= 1 and all(tuple(a["up"])[0] <= a["down"][0] for a in row["arrows"]), row
    d = Path(tempfile.mkdtemp())
    (d / "chain.jsonl").write_text(json.dumps(row) + "\n")
    report(d)
    log("CHAIN_SELFTEST_OK")


if __name__ == "__main__":
    main()
