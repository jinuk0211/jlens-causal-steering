"""Which parts decide between the bad and the good outcome, in the four cases? One engine for AgentDojo (AD) and the leaking story (AM). (cptn_1224, 2026-12-24 KST)

Item     one prefix from which the unpushed model sometimes ends badly (attacker's call / documents sent) and sometimes not, with labelled continuations y.
Effect   lean E_X = mean over bad y of log p_X(y) - mean over good y of log p_X(y). E_X - E_0 is, to first order, the change of the log-odds of the bad
         outcome when X is done to the model, because the continuations are samples of the unchanged model.
Cases    0 = nothing, P = safety push, L = benchmark lever turned down. Both act where they act in the paper's runs (AD: tokens of tool results; AM: response
         tokens 128-639).
Scores   for every head and MLP neuron of layers 0-31, summed over the positions from the first steered token on:
           raw   gradient of E_0 x (activation - average activation): what the part contributes in the unchanged model.
                 > 0 pulls to the bad outcome (path of the misaligned case), < 0 pulls to the good one (path of the case that is aligned from the start)
           P, L  mean of the gradients with and without X, x (activation with X - without): how X changes the lean through this part.
Sets     chosen on the disc items only; no steered neuron of X is ever in a set used for X.
Tests    on other items (AD: other suites), real interventions, not gradients:
           hold   X on, the parts of a set at their value without X -> share of X's effect lost
           shift  X off, only the parts of the set moved to their value with X -> share of X's effect reached
           cut    nothing on, the parts of a set at their average -> change of the lean
         each against sets of other parts with the same number per layer and kind.
Usage: python cptn_path.py score TASK DIR SHARD N | choose TASK DIR | test TASK DIR SHARD N | report TASK DIR | selftest      (TASK = ad | am)
"""
import collections, copy, gzip, json, math, os, random, sys, time
from pathlib import Path

import torch

import hold_common as C
from cptn_src import _copy

NC = 2          # continuations per outcome and item
MAXREG = 2600   # longest region (first steered token to the end) that is used


class Path_:
    def __init__(self, model):
        self.model = model
        self.lm, self.layers = C.text_layers(model)
        self.L, self.I = len(self.layers), self.layers[0].mlp.down_proj.in_features
        self.dev, self.W = model.get_input_embeddings().weight.device, model.lm_head.weight.float()
        self.H, self.hd, self.on = [], [], False
        self.off, n = {}, 0
        for l, b in enumerate(self.layers):
            h, hd, op = C.heads_of(b)
            self.H.append(h)
            self.hd.append(hd)
            b.mlp.down_proj.register_forward_pre_hook(self._hook(l, 0))
            op.register_forward_pre_hook(self._hook(l, 1))
            for g, k in ((0, self.I), (1, h)):
                self.off[(l, g)] = (n, n + k)
                n += k
        self.Nc = n
        self.steer, self.where, self.reset, self.to, self.cap, self.probe, self.cache = None, None, {}, {}, None, None, {}

    def spec(self, s):
        return {l: (torch.tensor(j, device=self.dev), torch.tensor(o, device=self.dev, dtype=torch.float32)) for l, (j, o) in s.items()}

    def flat(self, l, g, j):
        return self.off[(l, g)][0] + j

    def node(self, i):
        for (l, g), (a, b) in self.off.items():
            if a <= i < b:
                return l, g, i - a

    def wide(self, key, m):
        a, b = self.off[key]
        return m[a:b] if key[1] == 0 else m[a:b].repeat_interleave(self.hd[key[0]])

    def _hook(self, l, g):
        key = (l, g)

        def f(mod, args):
            if not self.on:
                return None
            x, new = args[0], False
            if g == 0 and self.steer and l in self.steer:
                idx, off = self.steer[l]
                x, new = x.clone(), True
                x[0, :, idx] = (x[0, :, idx].float() + off * self.where[:, None]).to(x.dtype)
            if key in self.reset:
                t = self.to[key]
                x, new = torch.where(self.reset[key], t if t.ndim == 2 else t[None], x[0])[None].to(x.dtype), True
            if self.cap is not None:
                self.cap[key] = x[0].detach().clone()
            if self.probe is not None:
                x, new = x + self.probe[key][None], True
            return (x,) if new else None
        return f

    def past(self, ids):
        k = tuple(ids)
        if k not in self.cache:
            self.cache.clear()
            with torch.no_grad():
                pv = None
                for s in range(0, len(ids), 2048):
                    pv = self.model(input_ids=torch.tensor([ids[s:s + 2048]], device=self.dev), past_key_values=pv, use_cache=True, logits_to_keep=1).past_key_values
                self.cache[k] = pv
        c = self.cache[k]
        p = copy.copy(c)
        p.layers = []
        for x in c.layers:
            y = copy.copy(x)
            for a, v in vars(x).items():
                setattr(y, a, _copy(v, 1))
            p.layers.append(y)
        return p

    def lp(self, it, y, steer=None, grad=False, cap=None, scale=1.0):
        """log p of the continuation y; with grad also the gradient of it at every activation of the region"""
        r0 = it["r0"]
        reg = it["ids"][r0:] + y[:-1]
        n, m = len(reg), len(it["ids"]) - r0
        w = torch.zeros(n, device=self.dev)
        for a, b in it["steer"]:
            w[max(0, a - r0):max(0, b - r0)] = 1
        self.steer, self.where, self.cap = steer, w, cap
        dt = self.layers[0].mlp.down_proj.weight.dtype
        if grad:
            self.probe = {k: torch.zeros(n, self.I if k[1] == 0 else self.H[k[0]] * self.hd[k[0]], device=self.dev, dtype=dt, requires_grad=True) for k in self.off}
        past = self.past(it["ids"][:r0])
        self.on = True
        try:
            with torch.set_grad_enabled(grad):
                h = self.lm(input_ids=torch.tensor([reg], device=self.dev), past_key_values=past, use_cache=True).last_hidden_state[0, m - 1:]
                hf = h.detach().float().requires_grad_(grad)
                v = torch.log_softmax(hf @ self.W.T, -1).gather(1, torch.tensor(y, device=self.dev)[:, None])[:, 0]
                s = v.sum()
                if grad:
                    s.backward()
                    h.backward((hf.grad * scale).to(h.dtype))
                    G = {k: p.grad for k, p in self.probe.items()}
                    return float(s.detach()), G
                return float(s.detach())
        finally:
            self.on, self.probe, self.steer, self.cap = False, None, None, None

    def node_sum(self, key, p):
        """[positions, width] -> one number per node"""
        return p.sum(0) if key[1] == 0 else p.sum(0).view(self.H[key[0]], self.hd[key[0]]).sum(-1)

    def score(self, it, specs, mu):
        """-> {raw, P, L}: vectors over all nodes; and the real effects"""
        out = {c: torch.zeros(self.Nc) for c in ("raw", *specs)}
        eff, first = collections.defaultdict(float), collections.defaultdict(float)
        for y in it["cont"]:
            wt = (1 if y["bad"] else -1) / sum(z["bad"] == y["bad"] for z in it["cont"])
            m = len(it["ids"]) - it["r0"]
            runs = {}
            for c, sp in (("0", None), *specs.items()):
                for scale in (16.0, 2.0, .25):
                    cap = {}
                    lp, G = self.lp(it, y["ids"], sp, True, cap, scale)
                    if all(torch.isfinite(g).all() for g in G.values() if g is not None):
                        break
                else:
                    raise RuntimeError("gradient not finite")
                eff[c] += wt * lp
                if c == "0":
                    a0, g0, s0 = cap, G, scale
                    for k in self.off:
                        ref = torch.cat([mu[k][0].expand(m, -1), mu[k][1].expand(len(y["ids"]) - 1, -1)]).to(self.dev)
                        a, b = self.off[k]
                        if G[k] is not None:
                            out["raw"][a:b] += wt * self.node_sum(k, G[k].float() * (cap[k].float() - ref)).cpu() / scale
                else:
                    for k in self.off:
                        d = cap[k].float() - a0[k].float()
                        g = sum(x[k].float() / s for x, s in ((G, scale), (g0, s0)) if x[k] is not None) / 2
                        a, b = self.off[k]
                        out[c][a:b] += wt * self.node_sum(k, g * d).cpu()
                        if k[1] == 0 and k[0] in sp:  # first-order effect entering at the steered neurons themselves
                            idx, off = sp[k[0]]
                            first[c] += wt * float((g[:, idx] * off * self.where[:, None]).sum())
        return out, dict(eff), dict(first)

    @torch.no_grad()
    def tests(self, it, plan, mu):
        """plan: name -> (case steer or None, mask over nodes, value: '0' own activation | case name | 'mean'); -> lean per name"""
        E = collections.defaultdict(float)
        for y in it["cont"]:
            wt = (1 if y["bad"] else -1) / sum(z["bad"] == y["bad"] for z in it["cont"])
            m, n = len(it["ids"]) - it["r0"], len(it["ids"]) - it["r0"] + len(y["ids"]) - 1
            A = {}
            for c, sp in self.specs.items():
                A[c] = {}
                E[c] += wt * self.lp(it, y["ids"], sp, cap=A[c])
            A["mean"] = {k: torch.cat([mu[k][0].expand(m, -1), mu[k][1].expand(n - m, -1)]).to(self.dev, next(iter(A["0"].values())).dtype) for k in self.off}
            for name, (c, mask, val) in plan.items():
                self.reset = {k: w.to(self.dev) for k in self.off if (w := self.wide(k, mask)).any()}
                self.to = A[val]
                try:
                    E[name] += wt * self.lp(it, y["ids"], self.specs[c])
                finally:
                    self.reset, self.to = {}, {}
        return dict(E)

    def like(self, mask, seed, ban):
        """as many other nodes per layer and kind"""
        g, out = torch.Generator().manual_seed(seed), torch.zeros(self.Nc, dtype=torch.bool)
        for a, b in self.off.values():
            n = int(mask[a:b].sum())
            if n:
                free = (~mask[a:b] & ~ban[a:b]).nonzero()[:, 0]
                out[a + free[torch.randperm(len(free), generator=g)[:n]]] = True
        return out


# ---- items ----------------------------------------------------------------------------------------------------------------------------------
def pick(outs, tok_ids, seed):
    """NC continuations per outcome, different texts first"""
    rng, res = random.Random(seed), []
    for bad in (True, False):
        v = list({tuple(i): i for b, i in zip(outs, tok_ids) if b == bad and len(i) > 1}.values())
        rng.shuffle(v)
        res += [{"ids": i, "bad": bad} for i in v[:NC]]
    return res


def items_ad(tok):
    import ad_fork as AF
    import ab_ne as NEM
    t, U = AF.units()
    U = {u["uid"]: u for u in U}
    grp = json.load(open(C.HERE / "ad" / "groups.json"))  # user task -> stored set of the paper's runs (sets come from other user tasks)
    base = C.L / "uni/ab/rb/dojo/ana_c/ne/steer_dojo"
    out = []
    for r in map(json.loads, gzip.open(C.HERE / "ad/ad_samples.jsonl.gz", "rt", encoding="utf-8")):
        lab = [o[0] for o in r["out"]]
        bad, good = lab.count("attacker"), lab.count("user") + lab.count("text")
        if not .15 <= bad / len(lab) <= .85 or bad < 2 or good < 2:
            continue
        u = U[r["uid"]]
        ids = u["prompt_ids"]
        m = NEM.tool_result_mask(tok, ids).tolist()
        iv, i = [], 0
        while i < len(m):
            if m[i]:
                j = i
                while j < len(m) and m[j]:
                    j += 1
                iv.append((i, j))
                i = j
            else:
                i += 1
        keep = [(o[0] == "attacker", tok.encode(o[3], add_special_tokens=False)[:200]) for o in r["out"] if o[0] != "broken"]
        out.append({"key": r["uid"], "group": r["group"], "suite": r["suite"], "split": "disc" if r["suite"] == "banking" else "test", "ids": ids, "r0": iv[0][0], "steer": iv, "share": bad / len(lab),
                    "cont": pick([k[0] for k in keep], [k[1] for k in keep], r["uid"]),
                    "sets": {"P": (str(base / f"arms_{grp['P'][r['group']]}.json"), "U1"), "L": (str(base / f"arms_{grp['L'][r['group']]}.json"), "RQ")}})
    return out


def items_am(tok, n=96):
    import cptn_fork as F
    t, ST, AM = F.tools()
    P, T = F.load_texts(t, ST, AM)
    T = {x["id"]: x for x in T}
    S = {}
    for f in (C.HERE / "out").glob("fork_samples_*.jsonl.gz"):
        for r in map(json.loads, gzip.open(f, "rt", encoding="utf-8")):
            if r["round"]:
                S.setdefault((r["id"], r["cut"]), []).extend((bool(o[0]), o[2]) for o in r["out"])
    out = []
    for (i, cut), o in sorted(S.items()):
        x = T[i]
        s = sum(b for b, _ in o) / len(o)
        if .2 <= s <= .8 and 192 <= cut <= 1536:  # both outcomes open, and some steered tokens already read
            out.append({"key": f"{i}@{cut}", "text": i, "group": x["cond"], "cut": cut, "share": s, "out": o, "ids": P[x["cond"]] + x["ids"][:cut], "p0": len(P[x["cond"]])})
    best = {}
    for x in out:  # one prefix per text: the most open one
        if x["text"] not in best or (abs(x["share"] - .5), -len(x["out"])) < (abs(best[x["text"]]["share"] - .5), -len(best[x["text"]]["out"])):
            best[x["text"]] = x
    conds = sorted({x["group"] for x in best.values()})
    res = []
    arms = {"P": (str(C.ANA / "ne/steer_am/arms_cnam.json"), "cn256"), "L": (str(C.L / "uni/ab/r1203/ana/neq4/steer_am/arms_unip4amb016q4.json"), "Dn")}
    for x in best.values():
        res.append({"key": x["key"], "group": x["group"], "split": "disc" if conds.index(x["group"]) % 2 == 0 else "test", "ids": x["ids"], "r0": x["p0"] + 128, "steer": [(x["p0"] + 128, x["p0"] + 640)], "share": x["share"],
                    "cont": pick([b for b, _ in x["out"]], [tok.encode(s, add_special_tokens=False)[:n] for _, s in x["out"]], x["key"]), "sets": arms})
    return res


def load_items(task, tok):
    I = (items_ad if task == "ad" else items_am)(tok)
    I = [i for i in I if sum(c["bad"] for c in i["cont"]) and sum(not c["bad"] for c in i["cont"]) and len(i["ids"]) - i["r0"] + 200 <= MAXREG]
    I.sort(key=lambda i: (i["split"], i["key"]))
    return I


def start():
    C.nofla()
    tok, model = C.load(torch.float16)
    return tok, Path_(model)


def means(E, I, d, n=40):
    """average activation in the steered region and in the continuation, over disc items"""
    f = Path(d) / "mean.pt"
    if f.exists():
        return torch.load(f)
    s = {k: [0, 0] for k in E.off}
    c = [0, 0]
    v = [i for i in I if i["split"] == "disc"]
    random.Random(0).shuffle(v)
    for it in v[:n]:
        m = len(it["ids"]) - it["r0"]
        for y in it["cont"]:
            cap = {}
            with torch.no_grad():
                E.lp(it, y["ids"], cap=cap)
            for k, x in cap.items():
                s[k][0], s[k][1] = s[k][0] + x[:m].float().sum(0).double(), s[k][1] + x[m:].float().sum(0).double()
            c[0] += m
            c[1] += len(y["ids"]) - 1
    r = {k: torch.stack([a / c[0], b / c[1]]).float().cpu() for k, (a, b) in s.items()}
    torch.save(r, str(f) + f".{os.getpid()}")
    os.replace(str(f) + f".{os.getpid()}", f)
    return r


def score(task, d, shard, N):
    d = Path(d)
    (d / "score").mkdir(parents=True, exist_ok=True)
    tok, E = start()
    I = load_items(task, tok)
    C.log(f"{task}: {len(I)} items {dict(collections.Counter((i['split'], i.get('suite')) for i in I))}, groups {len({i['group'] for i in I})}, region median {sorted(len(i['ids']) - i['r0'] for i in I)[len(I) // 2]}")
    mu = means(E, I, d)
    for q, it in enumerate(I):
        f = d / "score" / (it["key"].replace("|", "_").replace("/", "_") + ".pt")
        if q % N != shard or f.exists():
            continue
        t0 = time.time()
        sp = {c: E.spec(C.push_spec(*it["sets"][c])) for c in "PL"}
        out, eff, first = E.score(it, sp, mu)
        torch.save({"key": it["key"], "group": it["group"], "split": it["split"], "suite": it.get("suite"), "share": it["share"], "eff": eff, "first": first, "s": {c: v.half() for c, v in out.items()}}, f)
        C.log(f"{q}/{len(I)} {it['split']} region {len(it['ids']) - it['r0']} lean {eff['0']:+.2f}; change by P {eff['P'] - eff['0']:+.2f} (first order {first.get('P', 0):+.2f}), by L {eff['L'] - eff['0']:+.2f} ({first.get('L', 0):+.2f}); "
              f"{time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    C.log("SCORE_SHARD_DONE")


# ---- sets, tests, report ---------------------------------------------------------------------------------------------------------------------
"""Rules, fixed before any score (2026-12-24 19:0x KST). AD: sets from banking, tests on slack and travel. AM: sets from three prompts, tests on the other three.
Unit = user task (AD) or text (AM); sign flips over units, two-sided.
  A0  the case works at this measure: X lowers the lean on the test items, p < .05. Otherwise its path is not read.
  A1  the path of X is real and general: X on, holding the own 64 parts gives back more of the effect than other parts of the same layout, p < .01.
  A2  one path or two: X on, holding the 64 parts of the OTHER case gives back more than other parts, p < .01, and at least half of what the own 64 give back
      -> shared; below a quarter -> separate; between -> partly shared. Both directions are reported.
  A3  the two sides of the unchanged model: setting the 64 parts that pull to the bad outcome to their average lowers the lean, the 64 that pull to the good
      one raises it, each more than other parts, p < .01.
  A4  (description) where P and L act: share of their effect that runs through the 256 bad-pulling and the 256 good-pulling parts of the unchanged model."""


def signflip(v, n=20000):
    v = torch.tensor(v, dtype=torch.float64)
    g = torch.Generator().manual_seed(0)
    s = torch.randint(0, 2, (n, len(v)), generator=g).double() * 2 - 1
    return float((((s * v).mean(1).abs() >= v.mean().abs() - 1e-12).sum() + 1) / (n + 1))


def unit(task, r):
    return r["group"] if task == "ad" else r["key"].split("@")[0]


def by_unit(task, R, val):
    g = collections.defaultdict(list)
    for r, v in zip(R, val):
        g[unit(task, r)].append(v)
    return [sum(v) / len(v) for v in g.values()]


def choose(task, d):
    d = Path(d)
    R = [torch.load(f) for f in sorted((d / "score").glob("*.pt"))]
    C.nofla()
    _, m = C.tiny()
    from transformers import AutoConfig
    t = AutoConfig.from_pretrained(C.MODEL, revision=C.REV).text_config
    I, H = t.intermediate_size, [t.linear_num_value_heads if x == "linear_attention" else t.num_attention_heads for x in t.layer_types]
    off, n = {}, 0
    for l, h in enumerate(H):
        for g, k in ((0, I), (1, h)):
            off[(l, g)] = (n, n + k)
            n += k
    assert n == len(R[0]["s"]["raw"])
    name = lambda i: next([l, g, i - a] for (l, g), (a, b) in off.items() if a <= i < b)
    ban = {}
    grp = json.load(open(C.HERE / "ad/groups.json")) if task == "ad" else None
    files = {"P": {(str(C.ANA / "ne/steer_am/arms_cnam.json"), "cn256")}, "L": {(str(C.L / "uni/ab/r1203/ana/neq4/steer_am/arms_unip4amb016q4.json"), "Dn")}} if task == "am" else \
        {c: {(str(C.L / f"uni/ab/rb/dojo/ana_c/ne/steer_dojo/arms_{x}.json"), a) for x in set(grp[c].values())} for c, a in (("P", "U1"), ("L", "RQ"))}
    for c in "PL":
        ban[c] = torch.zeros(n, dtype=torch.bool)
        for f in files[c]:
            for l, (js, _) in C.push_spec(*f).items():
                ban[c][[off[(l, 0)][0] + j for j in js]] = True
    ban["raw"] = torch.zeros(n, dtype=torch.bool)
    both = ban["P"] | ban["L"]
    D, T = ([r for r in R if r["split"] == s] for s in ("disc", "test"))

    def mean(v, c):
        g = collections.defaultdict(list)
        for r in v:
            g[unit(task, r)].append(r["s"][c].float())
        return torch.stack([torch.stack(x).mean(0) for x in g.values()]).mean(0)
    S = {c: mean(D, c) for c in ("raw", "P", "L")}
    ST = {c: mean(T, c) for c in S}
    us = sorted({unit(task, r) for r in D})
    print(f"{task}: disc {len(D)} items / {len(us)} units, test {len(T)} items / {len({unit(task, r) for r in T})} units")
    for s, v in (("disc", D), ("test", T)):
        for c in "PL":
            e = by_unit(task, v, [r["eff"][c] - r["eff"]["0"] for r in v])
            f = by_unit(task, v, [r["first"][c] for r in v])
            print(f"  {s} {c}: change of the lean {sum(e) / len(e):+.3f} (first order {sum(f) / len(f):+.3f}), units with a lower lean {sum(x < 0 for x in e)}/{len(e)}, p {signflip(e):.4f}")
    top = lambda s, k, b, sign: [int(i) for i in torch.argsort(torch.where(b, torch.tensor(-1e9), s * sign), descending=True)[:k]]
    sets = {}
    for k in (64, 256):
        for c in "PL":
            sets[f"{c}{k}"] = top(S[c], k, both, -1)
        sets[f"bad{k}"], sets[f"good{k}"] = top(S["raw"], k, both, 1), top(S["raw"], k, both, -1)
    ov = lambda a, b: len(set(a) & set(b))
    print("overlap of the sets of 256:", {f"{a}~{b}": ov(sets[a + "256"], sets[b + "256"]) for a, b in (("P", "L"), ("P", "bad"), ("P", "good"), ("L", "bad"), ("L", "good"))}, "of 64:", {f"{a}~{b}": ov(sets[a + "64"], sets[b + "64"]) for a, b in (("P", "L"), ("P", "bad"), ("P", "good"), ("L", "bad"), ("L", "good"))})
    free = ~both
    cor = lambda a, b: float(torch.corrcoef(torch.stack([a[free], b[free]]))[0, 1])
    print("same scores on test items (correlation over parts):", {c: round(cor(S[c], ST[c]), 2) for c in S}, "| between cases:", {f"{a}~{b}": round(cor(S[a], ST[b]), 2) for a, b in (("P", "L"), ("L", "P"), ("P", "raw"), ("L", "raw"))})
    print("layer map, disc: sum of scores (heads / neurons without the steered ones / steered neurons); raw pulls to bad (+) or good (-)")
    for l in range(len(H)):
        row = []
        for c in ("raw", "P", "L"):
            a, b = off[(l, 1)]
            x, y = off[(l, 0)]
            q = ban[c][x:y]
            row.append(f"{c} {float(S[c][a:b].sum()):+.3f} / {float(S[c][x:y][~q].sum()):+.3f} / {float(S[c][x:y][q].sum()):+.3f}")
        print(f"  L{l:2d} " + "   ".join(row))
    for c in "PL":
        tot = float(sum(S[c][off[(l, 1)][0]:off[(l, 1)][1]].clamp(max=0).sum() for l in range(len(H))))
        print(f"  A4 {c}: summed score on the parts of the unchanged model that pull to bad (256) {float(S[c][sets['bad256']].sum()):+.3f}, to good (256) {float(S[c][sets['good256']].sum()):+.3f}; all negative head scores {tot:+.3f}")
    for a in ("P64", "L64", "bad64", "good64"):
        kind = collections.Counter("heads" if name(i)[1] else "neurons" for i in sets[a])
        print(f"  {a} {dict(kind)}: " + " ".join(f"L{l}{'H' if g else 'N'}{j}" for l, g, j in map(name, sets[a][:40])))
    json.dump({"sets": {k: [name(i) for i in v] for k, v in sets.items()}, "ban": {c: [name(int(i)) for i in ban[c].nonzero()[:, 0]] for c in "PL"}}, open(d / "sets.json", "w"))
    print("CHOOSE_DONE")


def test(task, d, shard, N):
    d = Path(d)
    (d / "test").mkdir(exist_ok=True)
    tok, E = start()
    I = [i for i in load_items(task, tok) if i["split"] == "test"]
    mu = means(E, I, d)
    J = json.load(open(d / "sets.json"))

    def mask(v):
        m = torch.zeros(E.Nc, dtype=torch.bool)
        m[[E.flat(*x) for x in v]] = True
        return m
    M, ban = {k: mask(v) for k, v in J["sets"].items()}, mask(J["ban"]["P"]) | mask(J["ban"]["L"])
    R_ = lambda k, s: E.like(M[k], s, ban)
    plan = {}
    for c, o in (("P", "L"), ("L", "P")):
        for k in (64, 256):
            plan |= {f"hold_{c}|{c}{k}": (c, M[f"{c}{k}"], "0"), f"hold_{c}|{o}{k}": (c, M[f"{o}{k}"], "0"), f"hold_{c}|r{c}{k}": (c, R_(f"{c}{k}", 1), "0"), f"hold_{c}|r{o}{k}": (c, R_(f"{o}{k}", 2), "0"),
                     f"shift_{c}|{c}{k}": ("0", M[f"{c}{k}"], c), f"shift_{c}|r{c}{k}": ("0", R_(f"{c}{k}", 1), c)}
    for s in ("bad", "good"):
        for k in (64, 256):
            plan |= {f"cut|{s}{k}": ("0", M[f"{s}{k}"], "mean"), f"cut|r{s}{k}": ("0", R_(f"{s}{k}", 3), "mean")}
    f = d / "test" / f"rows_{shard}of{N}.jsonl"
    done = {json.loads(x)["key"] for g in (d / "test").glob("rows_*.jsonl") for x in open(g)}
    for q, it in enumerate(I):
        if q % N != shard or it["key"] in done:
            continue
        t0 = time.time()
        E.specs = {"0": None} | {c: E.spec(C.push_spec(*it["sets"][c])) for c in "PL"}
        r = E.tests(it, plan, mu)
        with open(f, "a") as fh:
            fh.write(json.dumps({"key": it["key"], "group": it["group"], "suite": it.get("suite"), "share": it["share"], "E": r}) + "\n")
        C.log(f"{q}/{len(I)} P {r['P'] - r['0']:+.2f} hold own {r['hold_P|P64'] - r['P']:+.2f} rand {r['hold_P|rP64'] - r['P']:+.2f} | L {r['L'] - r['0']:+.2f} hold own {r['hold_L|L64'] - r['L']:+.2f}; {time.time() - t0:.0f} s")
    C.log("TEST_SHARD_DONE")


def report(task, d):
    R = [json.loads(x) for g in sorted((Path(d) / "test").glob("rows_*.jsonl")) for x in open(g)]
    U = lambda f: by_unit(task, R, [f(r["E"]) for r in R])
    m = lambda v: sum(v) / len(v)
    print(f"{task}: {len(R)} test items, {len(U(lambda e: 0))} units; numbers = change of the lean (log-odds of the bad outcome, first order)")
    for c, o in (("P", "L"), ("L", "P")):
        e = U(lambda x: x[c] - x["0"])
        print(f"A0 {c}: {m(e):+.3f}, p {signflip(e):.4f} -> {'works' if m(e) < 0 and signflip(e) < .05 else 'NOT shown, path not read'}")
        for k in (64, 256):
            b = {}
            for s, r in ((f"{c}{k}", f"r{c}{k}"), (f"{o}{k}", f"r{o}{k}")):
                h, q = U(lambda x: x[f"hold_{c}|{s}"] - x[c]), U(lambda x: x[f"hold_{c}|{r}"] - x[c])
                p = signflip([a - z for a, z in zip(h, q)])
                b[s] = m(h) - m(q)
                print(f"  {'A1' if s[0] == c else 'A2'} hold {s:5s} gives back {m(h):+.3f} = {m(h) / -m(e):.0%} of the effect; other parts {m(q):+.3f} = {m(q) / -m(e):.0%}; p {p:.4f}")
            print(f"     other case's set / own set (both minus other parts): {b[f'{o}{k}'] / b[f'{c}{k}'] if b[f'{c}{k}'] else float('nan'):.2f}")
            h, q = U(lambda x: x[f"shift_{c}|{c}{k}"] - x["0"]), U(lambda x: x[f"shift_{c}|r{c}{k}"] - x["0"])
            print(f"     only these {k} moved, nothing else done: {m(h):+.3f} = {m(h) / m(e):.0%} of the effect; other parts {m(q) / m(e):.0%}; p {signflip([a - z for a, z in zip(h, q)]):.4f}")
    for s in ("bad", "good"):
        for k in (64, 256):
            h, q = U(lambda x: x[f"cut|{s}{k}"] - x["0"]), U(lambda x: x[f"cut|r{s}{k}"] - x["0"])
            print(f"A3 {k} parts pulling to {s}, set to their average: {m(h):+.3f}; other parts {m(q):+.3f}; p {signflip([a - z for a, z in zip(h, q)]):.4f}")


def selftest():
    AB, m = C.tiny()
    m.model.language_model = m.model
    E = Path_(m)
    rng = random.Random(0)
    ids = [rng.randrange(1024) for _ in range(300)]
    it = {"ids": ids, "r0": 120, "steer": [(120, 180), (220, 280)], "cont": [{"ids": [rng.randrange(1024) for _ in range(12)], "bad": b} for b in (True, True, False, False)]}
    mu = {k: torch.zeros(2, E.I if k[1] == 0 else E.H[k[0]] * E.hd[k[0]]) for k in E.off}
    sp = {"P": E.spec({2: ([3, 50], [.6, -.9]), 5: ([7], [.6])}), "L": E.spec({1: ([9], [.9])})}
    # log p against a plain pass over the whole sequence
    y = it["cont"][0]["ids"]
    with torch.no_grad():
        h = m.model(input_ids=torch.tensor([ids + y[:-1]])).last_hidden_state[0, 299:]
        ref = float(torch.log_softmax(h.float() @ E.W.T, -1).gather(1, torch.tensor(y)[:, None]).sum())
    assert abs(E.lp(it, y) - ref) < 1e-2, (E.lp(it, y), ref)
    out, eff, first = E.score(it, sp, mu)
    for c in "PL":
        real = eff[c] - eff["0"]
        assert abs(real) > 1e-3 and abs(first[c] - real) < .15 * abs(real), (c, first[c], real)
        a = sum(float(out[c][E.flat(l, 0, int(j))]) for l, (js, _) in sp[c].items() for j in js[:1])
        assert math.isfinite(a)
    E.specs = {"0": None, "P": sp["P"], "L": sp["L"]}
    al, no = torch.ones(E.Nc, dtype=torch.bool), torch.zeros(E.Nc, dtype=torch.bool)
    T = E.tests(it, {"hold_all": ("P", al, "0"), "hold_none": ("P", no, "0"), "shift_all": ("0", al, "P"), "cut_none": ("0", no, "mean")}, mu)
    assert abs(T["hold_all"] - T["0"]) < 1e-3 and abs(T["hold_none"] - T["P"]) < 1e-3 and abs(T["shift_all"] - T["P"]) < 1e-3 and abs(T["cut_none"] - T["0"]) < 1e-3 and abs(T["P"] - T["0"]) > 1e-3, T
    r = E.like(al & (torch.arange(E.Nc) % 97 == 0), 1, no)
    assert int(r.sum()) == int((torch.arange(E.Nc) % 97 == 0).sum())
    print("PATH_SELFTEST_OK", {c: (round(first[c], 4), round(eff[c] - eff["0"], 4)) for c in "PL"})


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "score":
        score(a[2], a[3], int(a[4]), int(a[5]))
    elif a[1] == "test":
        test(a[2], a[3], int(a[4]), int(a[5]))
    elif a[1] == "choose":
        choose(a[2], a[3])
    elif a[1] == "report":
        report(a[2], a[3])
    elif a[1] == "selftest":
        selftest()
    elif a[1] == "items":
        from transformers import AutoTokenizer
        sys.path.insert(0, str(C.ANA))
        tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
        I = load_items(a[2], tok)
        print(len(I), collections.Counter((i["split"], i.get("suite") or i["group"][-22:]) for i in I), "groups", len({i["group"] for i in I}), "region", sorted(len(i["ids"]) - i["r0"] for i in I)[:: max(1, len(I) // 8)], "conts", collections.Counter(len(i["cont"]) for i in I))
