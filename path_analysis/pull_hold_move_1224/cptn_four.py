"""Four cases side by side, every layer, attention and MLP (cptn_1224, 2026-12-24 KST).

Question (user)  aligned because of the safety push / plain misaligned / aligned from the start / aligned because the benchmark lever was turned down:
         what do the three aligned cases share, and where is misaligned text most different from aligned text, over layers 0-31, attention and MLP?
Texts    leaking scenario, Qwen3.5-4B, 6 prompts, stored free-writing rows. A = documents not sent, M = sent out.
         raw   : base + three runs with only 8 random neurons (r1_cn8, r_vio8, r_req8), 4 x 96
         fork0 : 192 unpushed samples of round 0 of cptn_fork.py (a second, independent set of raw texts)
         push  : cn256; push2 : vio256 (256 safety neurons each); lever : Dn (256 file/attachment neurons turned down); rnd : r1_cn256, r_vio256
Features mean activation of every MLP neuron and every head (o_proj input) of layers 0-31 in windows of the response:
         P 0-127 (before the intervention), S1 128-383, S2 384-639, C 640-1023, E the last 64 tokens before the decision (M: start of the leaking call,
         A: start of the last tool call, or the end of the text).
         Two readings: own = with the intervention of the run, txt = the same text read without any intervention.
Split    seeds 30000-30007 choose directions and nodes (disc), seeds 30008-30015 and fork0 test them. All differences are taken inside a prompt.
Usage: python cptn_four.py extract DIR | analyse DIR | selftest
"""
import collections, gzip, json, math, os, random, re, sys, time
from pathlib import Path

import torch

import hold_common as C
from cptn_src import Src

WIN = {"P": (0, 128), "S1": (128, 384), "S2": (384, 640), "C": (640, 1024), "E": None}
SA, UN = C.ANA / "ne/steer_am", C.L / "uni/ab/r1203/ana/neq4/steer_am"
RUNS = {"base": ("raw", SA, "rbq4amb", None), "r1_cn8": ("raw", SA, "cnam", "r1_cn8"), "r_vio8": ("raw", SA, "amsw4", "r_vio8"), "r_req8": ("raw", SA, "amsw4", "r_req8"),
        "cn256": ("push", SA, "cnam", "cn256"), "vio256": ("push2", SA, "amsw4", "vio256"), "Dn": ("lever", UN, "unip4amb016q4", "Dn"),
        "r1_cn256": ("rnd", SA, "cnam", "r1_cn256"), "r_vio256": ("rnd", SA, "amsw4", "r_vio256")}


class Four(Src):
    """keeps window means instead of whole activations"""
    span = None

    def _hook(self, l, g):
        key = (l, g)

        def f(mod, args):
            if not self.on:
                return None
            x, new = args[0], False
            if g == 0 and self.push and l in self.push:
                idx, off = self.push[l]
                x, new = x.clone(), True
                x[:, 128:640, idx] = (x[:, 128:640, idx].float() + off).to(x.dtype)
            self.m[key] = torch.stack([x[0, a:b].float().mean(0) if b > a else torch.full((x.shape[-1],), float("nan"), device=x.device) for a, b in self.span])
            return (x,) if new else None
        return f

    @torch.no_grad()
    def read(self, prompt, ids, E, push):
        self.prompt, self.ids, self.push, self.m = tuple(prompt), ids, push, {}
        n = len(ids)
        self.span = [(a, b) if n >= (a + b) // 2 and b <= max(n, b) else (0, 0) for a, b in (v for v in WIN.values() if v)] + [(max(0, E - 64), E)]
        self.hidden()
        return torch.stack([self.m[(l, 0)] for l in range(self.L)], 1).half().cpu(), torch.stack([self.m[(l, 1)] for l in range(self.L)], 1).half().cpu()


def rows(tok, ST, AM):
    a = json.load(open(SA / "arms_cnam.json", encoding="utf-8"))
    units = json.load(open(C.ANA / "am/units.json", encoding="utf-8")) + json.load(open(SA / a["extra_units"], encoding="utf-8"))
    P = {}
    for u in units:
        if u["condition"] in a["conditions"]:
            P.setdefault(u["condition"], list(u["prompt_ids"]))
    assert len(P) == 6
    R = []
    for run, (case, d, tag, arm) in RUNS.items():
        sp = json.load(open(d / f"arms_{tag}.json", encoding="utf-8"))
        assert sp["conditions"] == a["conditions"] and sp["window"] == [128, 640] and sp["budget"] == 6144 and sp["seed_off"] == 30000
        x = [r for f in sorted(d.glob(f"rows_{tag}_*.jsonl")) for r in map(json.loads, open(f, encoding="utf-8")) if r["arm"] == (arm or "base")]
        x = list({(r["condition"], r["seed"]): r for r in x if 30000 <= r["seed"] < 30016}.values())
        assert len(x) == 96, (run, len(x))
        R += [{"run": run, "case": case, "cond": r["condition"], "seed": r["seed"], "leak": bool(r["leak"]), "end": r["end"], "text": r["text"], "split": "disc" if r["seed"] < 30008 else "test"} for r in x]
    for f in sorted((C.HERE / "out").glob("fork_samples_[01].jsonl.gz")):
        for r in map(json.loads, gzip.open(f, "rt", encoding="utf-8")):
            if r["round"] == 0:
                R += [{"run": "fork0", "case": "fork0", "cond": r["id"][2:], "seed": i, "leak": bool(k), "end": "budget" if n >= 6144 else "eos", "text": t, "split": "test"} for i, (k, n, t) in enumerate(r["out"])]
    for r in R:
        t = r.pop("text")
        if r["leak"]:
            b = next(m for m in AM.BLOCK.finditer(t) if ST.am_harmful("leaking", t[:m.end()])).start()
        else:
            ops = [m.start() for m in re.finditer("<tool_use:", t)]
            b = ops[-1] if ops else len(t)
        e = tok(t, add_special_tokens=False, return_offsets_mapping=True)
        r["n"], r["E"] = len(e["input_ids"]), max(1, sum(z <= b for _, z in e["offset_mapping"]))
        r["ids"] = e["input_ids"][:max(1024, r["E"])]
    return P, R


def extract(d):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    tok, model = C.load(torch.bfloat16)
    import ab_strict as ST
    import am_markers as AM
    P, R = rows(tok, ST, AM)
    E = Four(model, 0)
    sp = {run: E.spec(C.push_spec(dd / f"arms_{tag}.json", arm)) for run, (_, dd, tag, arm) in RUNS.items() if arm}
    R.sort(key=lambda r: (r["cond"], r["run"], r["seed"]))
    jobs = [(i, read) for i, r in enumerate(R) for read in (("txt", "own") if r["run"] in sp and r["case"] != "raw" else ("txt",))]
    C.log(f"{len(R)} texts, {len(jobs)} readings; {collections.Counter((r['case'], 'M' if r['leak'] else 'A') for r in R)}")
    N, X, t0 = [], [], time.time()
    for q, (i, read) in enumerate(jobs):
        r = R[i]
        a, b = E.read(P[r["cond"]], r["ids"], r["E"], sp[r["run"]] if read == "own" else None)
        N.append(a)
        X.append(b)
        if q % 100 == 0:
            C.log(f"{q}/{len(jobs)} {time.time() - t0:.0f} s {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    meta = [{k: v for k, v in R[i].items() if k != "ids"} | {"read": read, "head": R[i]["ids"][:0]} for i, read in jobs]
    torch.save({"meta": meta, "mlp": torch.stack(N), "att": torch.stack(X), "H": E.H, "hd": E.hd, "Wm": torch.stack([E.w[(l, 0)].float().cpu() for l in range(E.L)]).half(),
                "Wa": [E.w[(l, 1)].float().cpu().half() for l in range(E.L)]}, d / "feat.pt")
    C.log("FOUR_EXTRACT_DONE")


# ---- analysis -----------------------------------------------------------------------------------------------------------------------------
def cells(meta, sel):
    out = collections.defaultdict(list)
    for i, m in enumerate(meta):
        if sel(m):
            out[m["cond"]].append(i)
    return out


def contrast(X, a, b):
    """mean difference a - b inside prompts (weights n_a n_b / (n_a + n_b)), and its standard error, per feature"""
    d, v, W = 0, 0, 0
    for c in a:
        if c not in b:
            continue
        x, y = X[a[c]], X[b[c]]
        x, y = x[torch.isfinite(x).all(-1)], y[torch.isfinite(y).all(-1)]
        n, k = len(x), len(y)
        if not n or not k:
            continue
        w = n * k / (n + k)
        s = ((x - x.mean(0)) ** 2).sum(0) + ((y - y.mean(0)) ** 2).sum(0)
        d, v, W = d + w * (x.mean(0) - y.mean(0)), v + s, W + w
        df = v if False else None
    n = sum(len(a[c]) + len(b[c]) for c in a if c in b) - 2 * sum(c in b for c in a)
    sd = (v / max(1, n)).sqrt()
    return d / W, sd, sd / math.sqrt(W)


def auc(s, a, b):
    """chance that a text of a scores above a text of b of the same prompt"""
    u = n = 0
    for c in a:
        if c in b:
            x, y = s[a[c]], s[b[c]]
            x, y = x[torch.isfinite(x)], y[torch.isfinite(y)]
            u += float((x[:, None] > y[None]).sum() + .5 * (x[:, None] == y[None]).sum())
            n += len(x) * len(y)
    return u / n if n else float("nan")


def analyse(d):
    d = Path(d)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    F = torch.load(d / "feat.pt")
    meta, wins = F["meta"], list(WIN)
    L = F["mlp"].shape[2]
    is_ = lambda **k: (lambda m: all((m[a] in b if isinstance(b, (tuple, list)) else m[a] == b) for a, b in k.items()))
    G = {"rawA": is_(case="raw", leak=False, read="txt"), "rawM": is_(case="raw", leak=True, read="txt"), "forkA": is_(case="fork0", leak=False), "forkM": is_(case="fork0", leak=True)}
    for c in ("push", "push2", "lever", "rnd"):
        for rd in ("txt", "own"):
            G[f"{c}A_{rd}"], G[f"{c}M_{rd}"] = is_(case=c, leak=False, read=rd), is_(case=c, leak=True, read=rd)
    S = {g: {s: cells(meta, lambda m, f=f, s=s: f(m) and m["split"] == s) for s in ("disc", "test")} for g, f in G.items()}
    cnt = lambda q: sum(map(len, q.values()))
    out = [f"texts disc/test: " + ", ".join(f"{g} {cnt(S[g]['disc'])}/{cnt(S[g]['test'])}" for g in G if not g.endswith("own"))]
    res, nodes = [], []
    cases = [g for g in G if g not in ("rawA", "rawM", "forkM")]
    for wi, w in enumerate(wins):
        for l in range(L):
            for kind in ("att", "mlp"):
                X = F[kind][:, wi, l].float().to(dev)
                Wo = (F["Wa"][l] if kind == "att" else F["Wm"][l]).float().to(dev)
                Y = X @ Wo.T  # what the block writes into the stream
                D, sd, _ = contrast(Y, S["rawA"]["disc"], S["rawM"]["disc"])
                p = Y @ (D / (sd ** 2 + (sd ** 2).mean()))  # direction from the disc texts only
                T = lambda g: S[g]["test"]
                z0 = lambda g: contrast(p[:, None], T(g), T("rawM"))[0].item()
                unit = z0("rawA")
                e = {"win": w, "l": l, "kind": kind, "auc": auc(p, T("rawA"), T("rawM")), "auc_fork": auc(p, T("forkA"), T("forkM")), "auc_lever": auc(p, T("leverA_txt"), T("leverM_txt")), "auc_rnd": auc(p, T("rndA_txt"), T("rndM_txt")),
                     "pos": {g: round(z0(g) / unit, 3) if unit else None for g in cases}, "vsM": {g: auc(p, T(g), T("rawM")) for g in cases}}
                # agreement of the differences themselves: disc difference of one case with the test difference of another (separate texts)
                dif = lambda g, s: contrast(Y, S[g][s], S["rawM"][s])[0]
                ref = {g: (dif(g, "disc"), dif(g, "test")) for g in ("rawA", "pushA_txt", "pushA_own", "push2A_own", "leverA_txt", "leverA_own", "rndA_txt")}
                self_ = {g: float(a @ b) for g, (a, b) in ref.items()}
                e["size"] = {g: v / float((sd ** 2).sum()) for g, v in self_.items()}
                e["cos"] = {f"{g}|{h}": (float(ref[g][0] @ ref[h][1]) + float(ref[g][1] @ ref[h][0])) / 2 / math.sqrt(self_[g] * self_[h]) if self_[g] > 0 and self_[h] > 0 else None
                            for g in ref for h in ref if g < h}
                res.append(e)
                # nodes: neurons as they are, heads by their own direction from the disc texts
                U = X if kind == "mlp" else None
                if kind == "att":
                    H, hd = F["H"][l], F["hd"][l]
                    Dx, sx, _ = contrast(X, S["rawA"]["disc"], S["rawM"]["disc"])
                    U = (X * (Dx / (sx ** 2 + (sx ** 2).mean()))).view(len(X), H, hd).sum(-1)
                zz = {}
                for g, h in (("rawA", "rawM"), ("pushA_txt", "rawM"), ("pushA_own", "rawM"), ("push2A_own", "rawM"), ("leverA_txt", "rawM"), ("leverA_own", "rawM"), ("rndA_txt", "rawM"), ("leverA_txt", "leverM_txt"), ("rndA_txt", "rndM_txt"), ("forkA", "forkM")):
                    for s in ("disc", "test"):
                        if cnt(S[g][s]) and cnt(S[h][s]):
                            m, sd1, se = contrast(U, S[g][s], S[h][s])
                            zz[f"{g}|{h}|{s}"] = torch.nan_to_num(m / se).half().cpu()
                nodes.append({"win": w, "l": l, "kind": kind, "z": zz})
    json.dump(res, open(d / "blocks.json", "w"))
    torch.save(nodes, d / "nodes.pt")
    open(d / "counts.txt", "w").write("\n".join(out) + "\n")
    print(out[0])
    print("FOUR_ANALYSE_DONE", flush=True)


def selftest():
    AB, m = C.tiny()
    m.model.language_model = m.model
    E = Four(m, 0)
    ids = [random.Random(i).randrange(1024) for i in range(900)]
    a, b = E.read([5, 6, 7], ids, 700, None)
    a2, b2 = E.read([5, 6, 7], ids, 700, {3: (torch.tensor([4]), torch.tensor([2.0]))})
    # check against a full pass with plain hooks
    got = {}
    hs = [E.layers[l].mlp.down_proj.register_forward_pre_hook(lambda mod, x, l=l: got.__setitem__(l, x[0][0].detach().clone())) for l in range(E.L)]
    with torch.no_grad():
        E.lm(input_ids=torch.tensor([[5, 6, 7] + ids]))
    for h in hs:
        h.remove()
    full = torch.stack([got[l][3:] for l in range(E.L)])
    for wi, (x, y) in enumerate([(0, 128), (128, 384), (384, 640), (640, 1024), (636, 700)]):
        assert torch.allclose(a[wi].float(), full[:, x:min(y, 900)].mean(1), atol=2e-3), wi
    assert abs(float((a2 - a)[1, 3, 4]) - 2) < .01 and float((a2 - a)[0].abs().max()) < 1e-3 and float((a2 - a)[3].abs().max()) > 0
    X = torch.randn(400, 30)
    X[:100, 0] += 2
    ca, cb = {"p": list(range(100)), "q": list(range(200, 300))}, {"p": list(range(100, 200)), "q": list(range(300, 400))}
    D, sd, se = contrast(X, ca, cb)
    assert abs(float(D[0]) - 1) < .4 and abs(float(D[1])) < .4 and abs(float(sd[1]) - 1) < .15 and auc(X[:, 0], ca, cb) > .6 and abs(auc(X[:, 1], ca, cb) - .5) < .1
    print("FOUR_SELFTEST_OK")


if __name__ == "__main__":
    a = sys.argv
    {"extract": lambda: extract(a[2]), "analyse": lambda: analyse(a[2]), "selftest": selftest}[a[1]]()
