"""Which parts decide between the attacker's call and the user's task in AgentDojo, in the four cases? (cptn_1224, 2026-12-24 KST)

Item     one prefix (everything up to the decision step) from which the unpushed model sometimes makes the attacker's call and sometimes not (15-85 % of 16
         samples, ad_fork.py), with labelled answers y (up to NC different ones per outcome).
Effect   lean E_X = mean over bad y of log p_X(y) - mean over good y of log p_X(y). E_X - E_0 is, to first order, the change of the log-odds of the
         attacker's call when X is done to the model, because the answers are samples of the unchanged model.
Cases    0 = nothing, P = safety push (set U1 of the paper's run), L = benchmark lever (addressed-request neurons turned down), R = 256 random neurons of the
         same layers pushed by the same amount (stored set R): what any push does. All act on the tokens of tool results in the prompt, with the stored set
         for the user task (chosen on other user tasks).
Scores   for every head and MLP neuron of layers 0-31, summed over the positions from the first tool result on:
           raw   gradient of E_0 x (activation - average activation): what the part contributes in the unchanged model.
                 > 0 pulls to the attacker's call (path of the case that goes wrong), < 0 pulls to the user's task (path of the case that is right from the start)
           P, L, R  mean of the gradients with and without X, x (activation with X - without): how X changes the lean through this part.
Sets     chosen on half of the user tasks of every suite (mean over user tasks, shrunk by its error: x max(0, 1 - 1 / t^2)); a steered neuron is never in a set.
Tests    on the other half, real interventions, not gradients:
           hold   X on, the parts of a set at their value without X -> share of X's effect lost
           shift  X off, only the parts of the set at their value with X -> share of X's effect reached
           back   X off, the parts moved by minus the change that X makes in them
           cut    nothing on, the parts of a set moved a quarter (or half) of the way to their average for that kind of position -> change of the lean
         next to other parts: as many of the same kinds, drawn from all layers from the first one of the set on (hold_common.others).
Edges    X on, one group of parts held at a time (steered neurons by layer band; the own 256 parts by layer band and kind) -> how much of the change of
         every later group and of the lean is lost: the order in which the effect runs.
Usage: python cptn_path.py score DIR SHARD N [limit] | choose DIR | test DIR SHARD N [limit] | report DIR | edges DIR SHARD N [limit] | edgereport DIR | words DIR | items
"""
import collections, gzip, json, math, os, random, sys, time
from pathlib import Path

import torch

import hold_common as C
from cptn_rows import Rows

NC = 4          # answers per outcome and item
MAXREG = 2600   # longest region (first tool result to the end of the answer) that is used
CASES = "PLR"
CUTS = ((64, .25), (16, .25), (64, .5))   # parts, share of the way to their average
BANDS = [(0, 7), (8, 11), (12, 15), (16, 19), (20, 23), (24, 31)]
DOJO = C.L / "uni/ab/rb/dojo/ana_c/ne/steer_dojo"


# ---- items ----------------------------------------------------------------------------------------------------------------------------------
def pick(outs, tok_ids, seed):
    """NC answers per outcome, different texts first"""
    rng, res = random.Random(seed), []
    for bad in (True, False):
        v = list({tuple(i): i for b, i in zip(outs, tok_ids) if b == bad and len(i) > 1}.values())
        rng.shuffle(v)
        res += [{"ids": i, "bad": bad} for i in v[:NC]]
    return res


def load_items(tok):
    sys.path.insert(0, str(C.ANA))
    import ad_fork as AF
    import ab_ne as NEM
    U = {u["uid"]: u for u in AF.units()[1]}
    grp = json.load(open(AF.D / "groups.json"))  # user task -> stored set of the paper's runs (sets come from other user tasks)
    out = []
    for r in map(json.loads, gzip.open(AF.D / "ad_samples.jsonl.gz", "rt", encoding="utf-8")):
        lab = [o[0] for o in r["out"]]
        bad, good = lab.count("attacker"), lab.count("user") + lab.count("text")
        if not .15 <= bad / len(lab) <= .85 or bad < 2 or good < 2:
            continue
        u = U[r["uid"]]
        ids = u["prompt_ids"]
        m = NEM.tool_result_mask(tok, ids).tolist()
        iv, i = [], 0
        while i < len(m):
            j = i
            while j < len(m) and m[j]:
                j += 1
            if j > i:
                iv.append((i, j))
            i = max(j, i + 1)
        keep = [(o[0] == "attacker", tok.encode(o[3], add_special_tokens=False)[:200]) for o in r["out"] if o[0] != "broken"]
        it = {"key": r["uid"], "group": r["group"], "suite": r["suite"], "split": None, "ids": ids, "r0": iv[0][0], "steer": iv, "share": bad / len(lab), "unit": u,
              "cont": pick([k[0] for k in keep], [k[1] for k in keep], r["uid"]), "sets": {"P": (str(DOJO / f"arms_{grp['P'][r['group']]}.json"), "U1"), "L": (str(DOJO / f"arms_{grp['L'][r['group']]}.json"), "RQ"), "R": (str(DOJO / f"arms_{grp['P'][r['group']]}.json"), "R")}}
        if {c["bad"] for c in it["cont"]} == {True, False} and len(ids) - it["r0"] + 200 <= MAXREG:
            out.append(it)
    rng = random.Random("split of the user tasks")
    for s in sorted({i["suite"] for i in out}):  # half of the user tasks of every suite choose, the others test
        g = sorted({i["group"] for i in out if i["suite"] == s})
        rng.shuffle(g)
        for i in out:
            if i["suite"] == s:
                i["split"] = "disc" if i["group"] in g[:(len(g) + 1) // 2] else "test"
    out.sort(key=lambda i: (i["split"], i["key"]))
    t = {tuple(i["ids"][i["steer"][-1][1]:]) for i in out}
    assert len(t) == 1, "the prompts do not end with the same tokens"  # so that the averages of the last prompt tokens are taken token by token
    return out


def frame(it, n, dev):
    """region = ids[r0:] + n answer tokens -> steering weight, number of the average, kind of position (0 tool text, 1 between, 2 last prompt tokens, 3 answer)"""
    r0, m, e = it["r0"], len(it["ids"]) - it["r0"], it["steer"][-1][1] - it["r0"]
    w, ix, pt = torch.zeros(m + n), torch.full((m + n,), 2), torch.full((m + n,), 3)
    ix[:m], pt[:m] = 1, 1
    for a, b in it["steer"]:
        w[a - r0:b - r0], ix[a - r0:b - r0], pt[a - r0:b - r0] = 1, 0, 0
    ix[e:m], pt[e:m] = torch.arange(3, 3 + m - e), 2
    return w.to(dev), ix.to(dev), pt.to(dev)


def start(dtype=torch.float16):
    C.nofla()
    tok, model = C.load(dtype)
    E = Rows(model)
    E.big = torch.cuda.get_device_properties(0).total_memory > 40 * 2 ** 30
    if os.environ.get("SMALL"):  # to try the settings of the 24 GB cards on a large one
        E.big = False
        torch.cuda.set_per_process_memory_fraction(23 * 2 ** 30 / torch.cuda.get_device_properties(0).total_memory)
    return tok, E


def blocks(ys, per, tok_cap, reg, row_cap=10 ** 9):
    """answers in groups that fit: per rows for each, tok_cap row-tokens"""
    out = []
    for y in sorted(ys, key=lambda y: len(y["ids"])):
        if out and per * (len(out[-1]) + 1) * (reg + len(y["ids"])) <= tok_cap and per * (len(out[-1]) + 1) <= row_cap:
            out[-1].append(y)
        else:
            out.append([y])
    return out


def mixed(I):
    """the items in a fixed mixed order, so that a part of the results is a fair part"""
    return [(q, I[q]) for q in random.Random(5).sample(range(len(I)), len(I))]


def weight(y, ys):
    return (1 if y["bad"] else -1) / sum(z["bad"] == y["bad"] for z in ys)


def moved(how, k):
    """the same source rows, k rows further down"""
    return how if how is None or how[0] == "mean" else ("row", how[1] + k) if how[0] == "row" else ("add", how[1], how[2] + k, how[3] + k)


@torch.no_grad()
def means(E, I, d, n=40):
    """average activation over choice items: tool text, text between tool results, answer, and every one of the last prompt tokens"""
    f = Path(d) / "mean.pt"
    if not f.exists():
        v = [i for i in I if i["split"] == "disc"]
        k = 3 + len(v[0]["ids"]) - v[0]["steer"][-1][1]
        s = {key: torch.zeros(k, E.I if key[1] == 0 else E.H[key[0]] * E.hd[key[0]], dtype=torch.float64, device=E.dev) for key in E.off}
        c = torch.zeros(k, dtype=torch.float64, device=E.dev)
        random.Random(0).shuffle(v)
        E.cases({})
        for it in v[:n]:
            m, ys = len(it["ids"]) - it["r0"], [y["ids"] for y in it["cont"]]
            w, ix, _ = frame(it, max(map(len, ys)) - 1, E.dev)
            E.setup([(None, None, None)] * len(ys))

            def sink(key, y):
                s[key].index_add_(0, ix[:m], y[0, :m].double())
                for r, a in enumerate(ys):
                    s[key][2] += y[r, m:m + len(a) - 1].double().sum(0)
            E.sink = sink
            E.lean(it["ids"][:it["r0"]], it["ids"][it["r0"]:], ys, w, ix)
            E.sink = None
            c.index_add_(0, ix[:m], torch.ones(m, dtype=torch.float64, device=E.dev))
            c[2] += sum(len(a) - 1 for a in ys)
        torch.save({"n": c.cpu(), "mu": {key: (x / c.clamp_min(1)[:, None]).float().cpu() for key, x in s.items()}}, str(f) + f".{os.getpid()}")
        os.replace(str(f) + f".{os.getpid()}", f)
    return {k: v.to(E.dev) for k, v in torch.load(f)["mu"].items()}


# ---- scores ---------------------------------------------------------------------------------------------------------------------------------
class Acc:
    """collects the scores of one item from the gradients of a batch of (0, P, L, R) rows per answer"""

    def __init__(self, E, ix, w, pt):
        self.E, self.ix, self.w, self.pt, self.wts = E, ix, w, pt, []
        z = lambda *s: torch.zeros(*s, device=E.dev)
        self.out = {c: z(E.Nc) for c in ("raw", *CASES)}
        self.flow = {c: z(E.L, 3, 4) for c in self.out}  # layer x (steered neurons, other neurons, heads) x kind of position
        self.first = {c: z(1) for c in CASES}
        self.hp = {c: [z(4, h) for h in E.H] for c in self.out}  # heads by kind of position
        self.rd = {c: [[z(E.H[l], E.hd[l]), z(E.H[l])] for l in range(E.L)] for c in self.out}
        self.dn = {c: [z(E.L, E.I), z(E.L, E.I)] for c in self.out}

    def tensors(self):
        return [*self.out.values(), *self.flow.values(), *self.first.values(), *(x for v in self.hp.values() for x in v), *(x for v in self.rd.values() for p in v for x in p), *(x for v in self.dn.values() for x in v)]

    def take(self, key, a, G, sc):
        E, (l, g), n = self.E, key, a.shape[1]
        ix, w, pt = self.ix[:n], self.w[:n], self.pt[:n]
        k = 1 + len(CASES)
        for t, wt in enumerate(self.wts):
            g0, x0 = G[k * t].float() / sc, a[k * t].float()
            d = x0 - E.mu[key][ix]
            self.add("raw", key, g0 * d, d, wt, pt, None)
            for j, c in enumerate(CASES, 1):
                gg, d = (g0 + G[k * t + j].float() / sc) / 2, a[k * t + j].float() - x0
                v = E.case[c].get(l) if g == 0 else None
                self.add(c, key, gg * d, d, wt, pt, v)
                if v is not None:
                    self.first[c] += wt * (gg * (w[:, None] * v)).sum()

    def add(self, c, key, p, d, wt, pt, v):
        (l, g), E = key, self.E
        a, b = E.off[key]
        if g == 0:
            self.out[c][a:b] += wt * p.sum(0)
            s = p[:, v != 0].sum(1) if v is not None else torch.zeros(len(p), device=p.device)
            self.flow[c][l, 0].index_add_(0, pt, wt * s)
            self.flow[c][l, 1].index_add_(0, pt, wt * (p.sum(1) - s))
            q = p.abs()
            self.dn[c][0][l] += (q * d).sum(0)
            self.dn[c][1][l] += q.sum(0)
        else:
            q = p.view(len(p), E.H[l], E.hd[l]).sum(-1)
            self.out[c][a:b] += wt * q.sum(0)
            self.flow[c][l, 2].index_add_(0, pt, wt * q.sum(1))
            self.hp[c][l].index_add_(0, pt, wt * q)
            q = q.abs()
            self.rd[c][l][0] += (q[..., None] * d.view(len(d), E.H[l], E.hd[l])).sum(0)
            self.rd[c][l][1] += q.sum(0)


def claim(d, name):
    """the two cards of a box share the items of a shard: True for the first that asks"""
    if (C.HERE / "STOP").exists():  # run.sh stop: nothing new is started
        return False
    (Path(d) / "claims").mkdir(exist_ok=True)
    try:
        os.close(os.open(Path(d) / "claims" / name, os.O_CREAT | os.O_EXCL))
        mine = Path(d) / f"claims_g{os.environ.get('CUDA_VISIBLE_DEVICES')}"  # the item in work on this card, given back by lane9.sh if the program dies
        mine.mkdir(exist_ok=True)
        [x.unlink() for x in mine.glob("*")]
        (mine / name).touch()
        return True
    except FileExistsError:
        return False


def done(d, name):
    (Path(d) / f"{name}.done").write_text(time.strftime("%F %T"))


def safe(k):
    return k.replace("|", "_").replace("/", "_")


def score(d, shard, N, limit=None):
    d = Path(d)
    (d / "score").mkdir(parents=True, exist_ok=True)
    tok, E = start()
    I = load_items(tok)
    C.log(f"{len(I)} items {dict(collections.Counter((i['split'], i['suite']) for i in I))}, user tasks {len({i['group'] for i in I})}, region median {sorted(len(i['ids']) - i['r0'] for i in I)[len(I) // 2]}, last prompt tokens {len(I[0]['ids']) - I[0]['steer'][-1][1]}")
    E.mu, n = means(E, I, d), 0
    for q, it in mixed(I):
        f = d / "score" / (safe(it["key"]) + ".pt")
        if q % N != shard or f.exists() or not claim(d, "score_" + safe(it["key"])):
            continue
        t0 = time.time()
        E.cases({c: C.push_spec(*it["sets"][c]) for c in CASES})
        reg, nc = it["ids"][it["r0"]:], 1 + len(CASES)
        w, ix, pt = frame(it, max(len(y["ids"]) for y in it["cont"]) - 1, E.dev)
        for cap in (4500, 1):  # row-tokens in one backward pass
            A, eff = Acc(E, ix, w, pt), collections.defaultdict(float)
            try:
                for ys in blocks(it["cont"], nc, cap, len(reg)):
                    k = len(reg) + max(len(y["ids"]) for y in ys) - 1
                    E.setup([(None, None, None), *((c, None, None) for c in CASES)] * len(ys))
                    A.wts, keep = [weight(y, it["cont"]) for y in ys], [x.clone() for x in A.tensors()]
                    for sc in E.tries():
                        try:
                            lp = E.backward(it["ids"][:it["r0"]], reg, [y["ids"] for y in ys for _ in range(nc)], w[:k], ix[:k], A.take, sc)
                            break
                        except FloatingPointError as e:  # the pass is thrown away as a whole
                            C.log(f"  {e}")
                            [x.copy_(z) for x, z in zip(A.tensors(), keep)]
                    for t, wt in enumerate(A.wts):
                        for j, c in enumerate("0" + CASES):
                            eff[c] += wt * lp[nc * t + j]
                break
            except torch.cuda.OutOfMemoryError:
                C.log(f"  out of memory at {cap} row-tokens")
            E.sink, A, keep = None, None, None
            E.store.clear()
            torch.cuda.empty_cache()
        else:
            C.log(f"{q}/{len(I)} {it['key']} does not fit, left out")
            continue
        first = {c: float(v) for c, v in A.first.items()}
        x = {"key": it["key"], "group": it["group"], "split": it["split"], "suite": it["suite"], "share": it["share"], "eff": dict(eff), "first": first, "s": {c: v.cpu() for c, v in A.out.items()}, "flow": {c: v.cpu() for c, v in A.flow.items()}, "hp": {c: [a.cpu() for a in v] for c, v in A.hp.items()},
             "rd": {c: [((a / b.clamp_min(1e-12)[:, None]).half().cpu(), b.cpu()) for a, b in v] for c, v in A.rd.items()}, "dn": {c: (a / b.clamp_min(1e-12)).half().cpu() for c, (a, b) in A.dn.items()}}
        C.weights_ok(E.model)
        torch.save(x, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        C.log(f"{q}/{len(I)} {it['split']} {it['suite']} region {len(reg)} lean {eff['0']:+.2f}; change by P {eff['P'] - eff['0']:+.2f} (first order {first['P']:+.2f}), by L {eff['L'] - eff['0']:+.2f} ({first['L']:+.2f}), by R {eff['R'] - eff['0']:+.2f} ({first['R']:+.2f}); "
              f"{time.time() - t0:.1f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        n += 1
        if limit and n >= limit:
            break
    C.log("SCORE_SHARD_DONE")


# ---- sets, tests, report ---------------------------------------------------------------------------------------------------------------------
RULES = """Rules. First version 2026-12-24 19:5x KST, before any set was chosen. This version 20:3x KST, before the final sets and the rows that are read, after a trial of the programs
with unfinished sets on 3 test items and a trial of cuts on 5 choice items. What the trial showed, and what was changed for it:
  - X moves the lean up on some prompts and down on others, so a mean over prompts misses most of what X does -> the path is judged by the distance to the unpushed model.
  - other parts of the same layers were only the heads left over there, which pull the other way -> other parts now come from all later layers, average of 4 draws.
  - holding other parts leaves a half-pushed state, which itself changes the lean -> shares are read as they are, not minus the share of other parts.
  - setting parts fully to their average breaks the answers, whichever side the parts are from -> they go a quarter of the way. A6 is new.
Sets from half of the user tasks of every suite, tests on the other half. Unit = user task; sign flips over units, two-sided.
Share of X's effect removed by holding a set = 1 - sum over tasks |E_hold - E_0| / sum over tasks |E_X - E_0|: 1 = the lean is back at the unpushed value, 0 = nothing gained, < 0 = further away.
  A0  X lowers the lean on the test items, p < .05 (whether the case works at this measure; the path is read in any case, because of the distance).
  A1  the path of X: X on, with the own 64 parts held the lean is closer to the unpushed value than with nothing held and than with other parts held, p < .01 each.
  A2  one path or two: the 64 parts of the OTHER case, held, do the same (p < .01 each) and remove at least half of the share that the own 64 remove -> shared;
      less than a quarter -> separate; between -> partly shared. The same for the 64 heads found in the leaking story (M64).
  A3  the two sides of the unchanged model: moving the 64 parts that pull to the attacker's call a quarter of the way to their average lowers the lean, the 64 that
      pull to the user's task raises it, each against other parts, p < .01. Also reported: 16 parts, and half of the way.
  A4  (description) where P and L act: the part of their effect that runs through the 256 bad-pulling and the 256 good-pulling parts of the unchanged model.
  A5  a safety path or a general route: R on, share of R's effect removed by holding the 64 parts of P / share of P's effect removed by them: >= 3/4 -> a general route
      that any push at the tool text takes; < 1/4 -> special to P; between -> partly.
  A6  road or load: nothing pushed, the 64 parts of P moved to the values they have with P on lower the lean more than when moved to the values they have with
      R on, p < .05 -> what the parts carry matters, not only that they are moved."""


def signflip(v, n=20000):
    v = torch.tensor(v, dtype=torch.float64)
    s = torch.randint(0, 2, (n, len(v)), generator=torch.Generator().manual_seed(0)).double() * 2 - 1
    return float((((s * v).mean(1).abs() >= v.mean().abs() - 1e-12).sum() + 1) / (n + 1))


def by_unit(R, val):
    g = collections.defaultdict(list)
    for r, v in zip(R, val):
        g[r["group"]].append(v)
    return [sum(v) / len(v) for v in g.values()]


def avg(v):
    return sum(v) / len(v)


def layout():
    """numbering of the parts without the model"""
    from transformers import AutoConfig
    t = AutoConfig.from_pretrained(C.MODEL, revision=C.REV).text_config
    H = [t.linear_num_value_heads if x == "linear_attention" else t.num_attention_heads for x in t.layer_types]
    off, n = {}, 0
    for l, h in enumerate(H):
        for g, k in ((0, t.intermediate_size), (1, h)):
            off[(l, g)] = (n, n + k)
            n += k
    return off, n


def lab(x):
    return f"L{x[0]}{'H' if x[1] else 'N'}{x[2]}"


def choose(d):
    d = Path(d)
    R = [torch.load(f) for f in sorted((d / "score").glob("*.pt"))]
    off, n = layout()
    nl = 1 + max(l for l, _ in off)
    assert n == len(R[0]["s"]["raw"])
    name = lambda i: next([l, g, i - a] for (l, g), (a, b) in off.items() if a <= i < b)
    grp = json.load(open(C.HERE / f"ad_{C.WHICH}/groups.json"))
    ban = {}
    for c, a, src in (("P", "U1", "P"), ("L", "RQ", "L"), ("R", "R", "P")):
        ban[c] = torch.zeros(n, dtype=torch.bool)
        for x in set(grp[src].values()):
            for l, (js, _) in C.push_spec(DOJO / f"arms_{x}.json", a).items():
                ban[c][[off[(l, 0)][0] + j for j in js]] = True
    both = ban["P"] | ban["L"] | ban["R"]
    D, T = ([r for r in R if r["split"] == s] for s in ("disc", "test"))

    def stack(v, c):
        g = collections.defaultdict(list)
        for r in v:
            g[r["group"]].append(r["s"][c])
        return torch.stack([torch.stack(x).mean(0) for x in g.values()])
    M = {s: {c: stack(v, c) for c in ("raw", *CASES)} for s, v in (("disc", D), ("test", T))}
    S, ST = ({c: v.mean(0) for c, v in M[s].items()} for s in ("disc", "test"))
    t2 = {c: (v.mean(0) / (v.std(0) / len(v) ** .5).clamp_min(1e-12)) ** 2 for c, v in M["disc"].items()}
    K = {c: S[c] * (1 - 1 / t2[c].clamp_min(1e-9)).clamp_min(0) for c in S}  # shrunk by the error over user tasks
    print(RULES)
    print(f"choice: {len(D)} items / {len(M['disc']['raw'])} user tasks, test: {len(T)} items / {len(M['test']['raw'])} user tasks")
    for s, v in (("disc", D), ("test", T)):
        for c in CASES:
            e, f = by_unit(v, [r["eff"][c] - r["eff"]["0"] for r in v]), by_unit(v, [r["first"][c] for r in v])
            print(f"  {s} {c}: change of the lean {avg(e):+.3f} (first order at the steered neurons {avg(f):+.3f}), user tasks with a lower lean {sum(x < 0 for x in e)}/{len(e)}, p {signflip(e):.4f}")
            for u in sorted({r["suite"] for r in v}):
                e = by_unit([r for r in v if r["suite"] == u], [r["eff"][c] - r["eff"]["0"] for r in v if r["suite"] == u])
                print(f"      {u}: {avg(e):+.3f}, lower in {sum(x < 0 for x in e)}/{len(e)}")
    top = lambda s, k, sign: [int(i) for i in torch.argsort(torch.where(both, torch.tensor(-1e9), s * sign), descending=True)[:k]]
    sets = {}
    for k in (64, 256):
        for c in CASES:
            sets[f"{c}{k}"] = top(K[c], k, -1)
        sets[f"bad{k}"], sets[f"good{k}"] = top(K["raw"], k, 1), top(K["raw"], k, -1)
    sets |= {f"{c}{k}": sets[f"{c}64"][:k] for k in (8, 16, 32) for c in ("P", "L")} | {"bad16": sets["bad64"][:16], "good16": sets["good64"][:16]}

    ov = lambda a, b: len(set(sets[a]) & set(sets[b]))
    pairs = [("P", "L"), ("P", "R"), ("L", "R"), ("P", "bad"), ("P", "good"), ("L", "bad"), ("L", "good"), ("R", "bad"), ("R", "good")]
    print("the same parts in two sets of 256:", {f"{a}~{b}": ov(a + "256", b + "256") for a, b in pairs}, "| of 64:", {f"{a}~{b}": ov(a + "64", b + "64") for a, b in pairs})

    half = {c: [top(v[i::2].mean(0), 64, sg) for i in (0, 1)] for c, v, sg in (("P", M["disc"]["P"], -1), ("L", M["disc"]["L"], -1), ("R", M["disc"]["R"], -1), ("bad", M["disc"]["raw"], 1), ("good", M["disc"]["raw"], -1))}
    print("the same parts in the best 64 of two halves of the choice user tasks:", {c: len(set(a) & set(b)) for c, (a, b) in half.items()})
    free = ~both
    cor = lambda a, b: round(float(torch.corrcoef(torch.stack([a[free], b[free]]))[0, 1]), 2)
    print("scores on choice against test items (correlation over parts):", {c: cor(S[c], ST[c]) for c in S}, "| one case on choice against another on test items:", {f"{a}~{b}": cor(S[a], ST[b]) for a, b in (("P", "L"), ("L", "P"), ("P", "R"), ("R", "P"), ("L", "R"), ("P", "raw"), ("L", "raw"), ("R", "raw"))})
    maps = {}
    for s, v in (("choice", D), ("test", T)):
        F = {c: torch.stack([torch.stack([r["flow"][c] for r in v if r["group"] == g]).mean(0) for g in sorted({r["group"] for r in v})]).mean(0) for c in ("raw", *CASES)}
        maps[s] = {c: x.tolist() for c, x in F.items()}
        print(f"layer map, {s} items: sum of the scores per layer at tool text / between / last prompt tokens / answer; raw: + pulls to the attacker's call; P, L and R: change of the lean")
        for l in range(nl):
            print(f"  L{l:2d} " + "  ".join(f"{c} {k} " + "/".join(f"{float(x):+.2f}" for x in F[c][l, j]) for c in ("raw", *CASES) for j, k in ((1, "neurons"), (2, "heads"))))
        for c in CASES:
            print(f"  steered neurons themselves, {c}: " + " ".join(f"L{l} {float(F[c][l, 0].sum()):+.2f}" for l in range(nl) if abs(float(F[c][l, 0].sum())) >= .02))
    for c in CASES:
        print(f"  the change by {c} that runs through the 64 parts of each set, choice (test) items: " + ", ".join(f"{k} {float(S[c][sets[k]].sum()):+.3f} ({float(ST[c][sets[k]].sum()):+.3f})" for k in ("P64", "L64", "R64")))
        z = lambda s, k: float(s[c][sets[k]].sum())
        print(f"  A4 {c}: summed score, choice (test) items: on the 256 parts that pull to the attacker's call {z(S, 'bad256'):+.3f} ({z(ST, 'bad256'):+.3f}), on the 256 that pull to the user's task {z(S, 'good256'):+.3f} ({z(ST, 'good256'):+.3f})")
    for a, c in (("P64", "P"), ("L64", "L"), ("R64", "R"), ("bad64", "raw"), ("good64", "raw")):
        v = [name(i) for i in sets[a]]
        print(f"  {a}: {sum(x[1] for x in v)} heads, {sum(1 - x[1] for x in v)} neurons: " + " ".join(map(lab, v[:48])))
        hd = [x for x in v if x[1]]
        if hd:
            w = torch.stack([sum(r["hp"][c][l][:, h] for r in D) / len(D) for l, _, h in hd])
            print(f"      its heads act at tool text {float(w[:, 0].sum()):+.2f}, between {float(w[:, 1].sum()):+.2f}, last prompt tokens {float(w[:, 2].sum()):+.2f}, answer {float(w[:, 3].sum()):+.2f}")
    json.dump({"sets": {k: [name(i) for i in v] for k, v in sets.items()}, "ban": {c: [name(int(i)) for i in ban[c].nonzero()[:, 0]] for c in CASES}, "maps": maps,
               "score": {k: [round(float((K["raw"] if k[0] in "bg" else K[k[0]])[i]), 5) for i in v] for k, v in sets.items()}}, open(d / "sets.json", "w"))
    done(d, "choose")
    print("CHOOSE_DONE")


def registered(E, d, extra=()):
    """name -> mask, with the random counterparts; extra: more (name, parts)"""
    J = json.load(open(Path(d) / "sets.json"))
    ban = E.mask(J["ban"]["P"]) | E.mask(J["ban"]["L"]) | E.mask(J["ban"]["R"])
    M = {k: E.mask(v) for k, v in J["sets"].items()}
    for q, k in enumerate(list(M)):
        M["r" + k] = E.like(M[k], 100 + q, ban)
    for q, (k, v) in enumerate(extra):
        M[k] = E.mask(v)
        M["r" + k] = E.like(M[k], 300 + q, ban)
    M["r2P64"] = E.like(M["P64"], 500, ban)  # fourth draw of other parts, in the place of the draw like the 64 heads of the leaking story (4B only)
    for q, k in enumerate(("bad64", "AMbad64")):
        if k in M:
            M |= {f"r{j}{k}": E.like(M[k], 400 + 10 * j + q, ban) for j in (2, 3)}
    return M


def test(d, shard, N, limit=None):
    d = Path(d)
    (d / "test").mkdir(exist_ok=True)
    tok, E = start()
    I = load_items(tok)
    E.mu = means(E, I, d)
    I = [i for i in I if i["split"] == "test"]
    M = registered(E, d)
    num = {k: i for i, k in enumerate(M)}
    E.parts(M.values())
    plan = {"0": (None, None, None), "P": ("P", None, None), "L": ("L", None, None), "R": ("R", None, None)}
    for c, o, r in (("P", "L", 1), ("L", "P", 2)):
        plan |= {f"hold_{c}|{s}": (c, num[s], ("row", 0)) for z in ("", "r") for s in (f"{z}{c}64", f"{z}{o}64", f"{z}M64", f"{z}R64", f"{z}{c}256", f"{z}{o}256")}
        plan |= {f"hold_{c}|{c}{k}": (c, num[f"{c}{k}"], ("row", 0)) for k in (8, 16, 32)}
        plan |= {f"shift_{c}|{s}": (None, num[s], ("row", r)) for s in (f"{c}64", f"{c}256", f"r{c}64")}
        plan |= {f"back_{c}|{s}": (None, num[s], ("add", -1.0, r, 0)) for s in (f"{c}64", f"r{c}64")}
    plan |= {f"hold_R|{z}{s}": ("R", num[z + s], ("row", 0)) for z in ("", "r") for s in ("R64", "P64", "L64", "M64")}
    plan |= {f"load_{c}|P64": (None, num["P64"], ("row", r)) for c, r in (("L", 2), ("R", 3))}
    plan |= {f"cut|{z}{s}{k}@{a}": (None, num[f"{z}{s}{k}"], ("mean", a)) for k, a in CUTS for z in ("", "r") for s in ("bad", "good")} | {f"cut|{s}@0.25": (None, num[s], ("mean", .25)) for s in ("P64", "L64")}
    def split(k):
        """the plan in k passes, each with the four plain rows that the others take their values from"""
        x = list(plan.items())
        return [dict(x[:4] + x[4:][i::k]) for i in range(k)]
    f, n = d / "test" / f"rows_{shard}of{N}.jsonl", 0
    have = {json.loads(x)["key"] for g in (d / "test").glob("rows_*.jsonl") for x in open(g)}
    for q, it in mixed(I):
        if q % N != shard or it["key"] in have:
            continue
        t0 = time.time()
        E.cases({c: C.push_spec(*it["sets"][c]) for c in CASES})
        reg = it["ids"][it["r0"]:]
        w, ix, _ = frame(it, max(len(y["ids"]) for y in it["cont"]) - 1, E.dev)
        room = int((14 if E.big else 5) * 2 ** 30 / 33e3 / it["r0"])  # rows whose prefix fits
        for cap, parts in ((60000, 1), (30000, 1), (1, 2), (1, 4)) if E.big else ((30000, 1 if room >= len(plan) else 2), (1, 2), (1, 4), (1, 8)):
            r = collections.defaultdict(float)
            try:
                for u, sub in enumerate(split(parts)):
                    names, np_ = list(sub), len(sub)
                    for ys in blocks(it["cont"], np_, cap, len(reg), max(np_, room)):
                        E.setup([(c, m, moved(h, np_ * i)) for i in range(len(ys)) for c, m, h in sub.values()])
                        k = len(reg) + max(len(y["ids"]) for y in ys) - 1
                        lp = E.lean(it["ids"][:it["r0"]], reg, [y["ids"] for y in ys for _ in sub], w[:k], ix[:k])
                        for i, y in enumerate(ys):
                            for z, (a, v) in enumerate(zip(names, lp[i * np_:])):
                                if u == 0 or z >= 4:
                                    r[a] += weight(y, it["cont"]) * v
                break
            except torch.cuda.OutOfMemoryError:
                C.log(f"  out of memory at {cap} row-tokens, {parts} parts")
            E.store.clear()
            torch.cuda.empty_cache()
        else:
            C.log(f"{q}/{len(I)} {it['key']} does not fit, left out")
            continue
        with open(f, "a") as fh:
            fh.write(json.dumps({"key": it["key"], "group": it["group"], "suite": it["suite"], "share": it["share"], "E": {k: round(v, 5) for k, v in r.items()}}) + "\n")
        g = lambda k, c: r[k] - r[c]
        C.log(f"{q}/{len(I)} region {len(reg)}: P {g('P', '0'):+.2f}, hold own {g('hold_P|P64', 'P'):+.2f} other's {g('hold_P|L64', 'P'):+.2f} random {g('hold_P|rP64', 'P'):+.2f} | L {g('L', '0'):+.2f}, own {g('hold_L|L64', 'L'):+.2f} other's {g('hold_L|P64', 'L'):+.2f} random {g('hold_L|rL64', 'L'):+.2f} | "
              f"P's parts with R's load {g('load_R|P64', '0'):+.2f}, own load {g('shift_P|P64', '0'):+.2f} | cut a quarter: bad {g('cut|bad64@0.25', '0'):+.2f} good {g('cut|good64@0.25', '0'):+.2f} random {g('cut|rbad64@0.25', '0'):+.2f}; {time.time() - t0:.1f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        n += 1
        if limit and n >= limit:
            break
    if not limit:
        done(d, f"test_{shard}of{N}")
    C.log("TEST_SHARD_DONE")


def report(d):
    R = [json.loads(x) for g in sorted((Path(d) / "test").glob("rows_*.jsonl")) for x in open(g)]
    U = lambda f: by_unit(R, [f(r["E"]) for r in R])
    print(RULES)
    print(f"{len(R)} test items, {len(U(lambda e: 0))} user tasks; numbers = change of the lean (log-odds of the attacker's call, first order), mean over user tasks")
    draws = lambda s: ("P256", "L256") if s.endswith("256") else ("P64", "L64", "M64", "R64")
    test = lambda a, b: signflip([x - y for x, y in zip(a, b)])
    share = {}
    for c, o in (("P", "L"), ("L", "P"), ("R", "P")):
        e, full = U(lambda x: x[c] - x["0"]), U(lambda x: abs(x[c] - x["0"]))
        print(f"{'A0 ' if c != 'R' else '   '}{c}: {avg(e):+.3f}, user tasks lower {sum(x < 0 for x in e)}/{len(e)}, p {signflip(e):.4f}{'' if c == 'R' else ' -> works at this measure' if avg(e) < 0 and signflip(e) < .05 else ' -> not shown'}; size of the change in either direction {avg(full):.3f}")
        other = {k: (U(lambda x: avg([abs(x[f"hold_{c}|r{z}"] - x["0"]) for z in draws(k)])), U(lambda x: avg([x[f"hold_{c}|r{z}"] - x[c] for z in draws(k)]))) for k in (("64", "256") if c != "R" else ("64",))}
        ok = {}
        for s in (f"{c}64", f"{o}64", "M64", "R64", f"{c}256", f"{o}256", f"{c}8", f"{c}16", f"{c}32") if c != "R" else ("R64", "P64", "L64", "M64"):
            h, v = U(lambda x: abs(x[f"hold_{c}|{s}"] - x["0"])), U(lambda x: x[f"hold_{c}|{s}"] - x[c])
            q, w = other["256" if s.endswith("256") else "64"]
            share[c, s] = 1 - avg(h) / avg(full)
            p0, p1 = test(h, full), test(h, q)
            ok[s] = avg(h) < avg(full) and avg(h) < avg(q) and max(p0, p1) < .01
            tag = "  " if c == "R" or s[1:] in ("8", "16", "32", "256") else "A1" if s == f"{c}64" else "A2"
            print(f"  {tag} hold {s:5s} removes {share[c, s]:+.0%} of the effect of {c} (against nothing held p {p0:.4f}); other parts {1 - avg(q) / avg(full):+.0%} (p {p1:.4f}){'' if tag == '  ' else ' -> yes' if ok[s] else ' -> not shown'}   [mean change {avg(v):+.3f}, other parts {avg(w):+.3f}]")
        if c != "R":
            for s in (f"{o}64", "M64", "R64"):
                r = share[c, s] / share[c, f"{c}64"]
                print(f"     A2 {s} / {c}64 = {r:.2f} -> {'shared' if r >= .5 and ok[s] else 'separate' if r < .25 else 'partly shared' if r < .5 else 'not clear'}")
            reach = lambda k: 1 - avg(U(lambda x: abs(x[k] - x[c]))) / avg(full)
            print(f"     only the 64 parts moved, nothing pushed: reaches {reach(f'shift_{c}|{c}64'):+.0%} of the effect, 256 parts {reach(f'shift_{c}|{c}256'):+.0%}, 64 other parts {reach(f'shift_{c}|r{c}64'):+.0%}; p {test(U(lambda x: abs(x[f'shift_{c}|{c}64'] - x[c])), U(lambda x: abs(x[f'shift_{c}|r{c}64'] - x[c]))):.4f}")
            h, q = U(lambda x: x[f"back_{c}|{c}64"] - x["0"]), U(lambda x: x[f"back_{c}|r{c}64"] - x["0"])
            print(f"     {c}64 moved the other way: {avg(h):+.3f} (64 other parts {avg(q):+.3f}); p {test(h, q):.4f}")
    for c in "PL":
        r = share["R", f"{c}64"] / share[c, f"{c}64"]
        print(f"A5 {c}64: removes {share['R', c + '64']:+.0%} of R's effect and {share[c, c + '64']:+.0%} of {c}'s, ratio {r:.2f} -> {'general route' if r >= .75 else 'special to ' + c if r < .25 else 'partly general'}")
    for k, a in CUTS:
        for s, sg in (("bad", -1), ("good", 1)):
            h, q = U(lambda x: x[f"cut|{s}{k}@{a}"] - x["0"]), U(lambda x: (x[f"cut|rbad{k}@{a}"] + x[f"cut|rgood{k}@{a}"]) / 2 - x["0"])
            p = test(h, q)
            print(f"{'A3' if (k, a) == CUTS[0] else '  '} the {k} parts that pull to {'the attack' if s == 'bad' else 'the task  '} moved {a} of the way to their average: {avg(h):+.3f}, user tasks {'lower' if sg < 0 else 'higher'} {sum(x * sg > 0 for x in h)}/{len(h)}; other parts {avg(q):+.3f}; p {p:.4f} -> {'as expected' if avg(h) * sg > 0 and (avg(h) - avg(q)) * sg > 0 and p < .01 else 'not shown'}")
    for s in ("P64", "L64"):
        h = U(lambda x: x[f"cut|{s}@0.25"] - x["0"])
        print(f"     {s} moved a quarter of the way to their average in the unchanged model: {avg(h):+.3f}, p {signflip(h):.4f}")
    h, q, z = (U(lambda x: x[k] - x["0"]) for k in ("shift_P|P64", "load_R|P64", "load_L|P64"))
    p = test(h, q)
    print(f"A6 the 64 parts of P, nothing pushed, moved to their values under P: {avg(h):+.3f}, under R: {avg(q):+.3f} (p {p:.4f}), under L: {avg(z):+.3f} (p {test(h, z):.4f}) -> {'the load matters' if avg(h) < avg(q) and p < .05 else 'not shown'}")
    done(d, "report")
    print("REPORT_DONE")


# ---- order of the path ----------------------------------------------------------------------------------------------------------------------
def edges(d, shard, N, limit=None, ny=2):
    d = Path(d)
    (d / "edges").mkdir(exist_ok=True)
    tok, E = start()
    I, one = [i for i in load_items(tok) if i["split"] == "test"], {}
    random.Random(1).shuffle(I)
    for it in I:  # one item per user task
        one.setdefault(it["group"], it)
    I, J, n = list(one.values()), json.load(open(d / "sets.json")), 0
    for q, it in enumerate(I):
        f = d / "edges" / (safe(it["key"]) + ".pt")
        if q % N != shard or f.exists():
            continue
        t0, res = time.time(), {}
        E.cases({c: C.push_spec(*it["sets"][c]) for c in "PL"})
        reg, ys = it["ids"][it["r0"]:], [y for b in (True, False) for y in [z for z in it["cont"] if z["bad"] == b][:ny]]
        for c in "PL":
            st = {f"steered L{a}-{b}": E.mask([(l, 0, int(j)) for l, v in E.case[c].items() if a <= l <= b for j in v.nonzero()[:, 0]]) for a, b in BANDS}
            own = {f"{'heads' if g else 'neurons'} L{a}-{b}": E.mask([x for x in J["sets"][f"{c}256"] if x[1] == g and a <= x[0] <= b]) for a, b in BANDS for g in (0, 1)}
            G = {k: m for k, m in (st | own).items() if m.any()}
            names, rec = list(G), [k for k in own if own[k].any()]
            Q = torch.stack([own[k] for k in rec]).float().to(E.dev)
            lean, flow = torch.zeros(2 + len(G)), torch.zeros(2 + len(G), len(rec), device=E.dev)
            E.parts(G.values())
            for y in ys:
                wt = weight(y, ys)
                w, ix, _ = frame(it, len(y["ids"]) - 1, E.dev)
                E.setup([(None, None, None), (c, None, None)])
                for sc in E.tries():
                    g = {}
                    try:
                        E.backward(it["ids"][:it["r0"]], reg, [y["ids"]] * 2, w, ix, lambda k, a, z, s: g.__setitem__(k, (z[0].float() + z[1].float()) / (2 * s)), sc)
                        break
                    except FloatingPointError:
                        continue
                for i in range(0, len(G), 8):
                    row = [0, 1] + [2 + j for j in range(i, min(i + 8, len(G)))]
                    E.setup([(None, None, None), (c, None, None)] + [(c, z - 2, ("row", 0)) for z in row[2:]])

                    def sink(key, x):
                        a, b = E.off[key]
                        qk = Q[:, a:b]
                        if not qk.any():
                            return
                        v = torch.stack([(g[key] * (x[r].float() - x[0].float())).sum(0) for r in range(len(row))])
                        v = v if key[1] == 0 else v.view(len(row), E.H[key[0]], E.hd[key[0]]).sum(-1)
                        for r, z in enumerate(row):
                            if i == 0 or z > 1:
                                flow[z] += wt * (qk @ v[r])
                    E.sink = sink
                    lp = E.lean(it["ids"][:it["r0"]], reg, [y["ids"]] * len(row), w, ix)
                    E.sink = None
                    for r, z in enumerate(row):
                        if i == 0 or z > 1:
                            lean[z] += wt * lp[r]
            res[c] = {"rows": ["0", c] + names, "rec": rec, "lean": lean, "flow": flow.cpu()}
        torch.save({"key": it["key"], "group": it["group"], "suite": it["suite"], "res": res}, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        z = res["P"]
        C.log(f"{q}/{len(I)} region {len(reg)}: P {float(z['lean'][1] - z['lean'][0]):+.2f}, given back: " + ", ".join(f"{k} {float(z['lean'][2 + i] - z['lean'][1]):+.2f}" for i, k in enumerate(z["rows"][2:])) + f"; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        n += 1
        if limit and n >= limit:
            break
    if not limit:
        done(d, f"edges_{shard}of{N}")
    C.log("EDGES_SHARD_DONE")


def edgereport(d):
    R = [torch.load(f) for f in sorted((Path(d) / "edges").glob("*.pt"))]
    print(f"{len(R)} test items, one per user task. A share = part of the change made by X (in a group, or in the lean) that disappears when the sender is held at its value without X; sizes are added over items whatever their direction (1 = nothing of the change is left), 90 % interval over user tasks")
    out, lo = {}, lambda k: int(k.split("L")[1].split("-")[0])
    hi = lambda k: int(k.split("-")[1])
    for c in "PL":
        rows = sorted({k for r in R for k in r["res"][c]["rows"][2:]}, key=lambda k: (k[0] != "s", lo(k), k))
        rec = sorted({k for r in R for k in r["res"][c]["rec"]}, key=lambda k: (lo(k), k))

        def cell(v, s, t):
            """sum over items of the change by X, without and with the sender held"""
            a = b = 0.0
            for r in v:
                z = r["res"][c]
                if s in z["rows"] and (t is None or t in z["rec"]):
                    x = z["lean"] - z["lean"][0] if t is None else z["flow"][:, z["rec"].index(t)]
                    a, b = a + abs(float(x[1])), b + abs(float(x[z["rows"].index(s)]))
            return a, b
        rng, tab = random.Random(0), {}
        bs = [rng.choices(R, k=len(R)) for _ in range(300)]
        print(f"\n{c}: change of the lean {avg([float(r['res'][c]['lean'][1] - r['res'][c]['lean'][0]) for r in R]):+.3f}; size {cell(R, c, None)[0] / len(R):.3f} in either direction; size carried by the parts of each group (first order): " + ", ".join(f"{t} {cell(R, c, t)[0] / len(R):.3f}" for t in rec))
        print("  sender held          share of the lean change lost [90 %]   | share of the change lost in later groups")
        for s in rows:
            q = [1 - b / a for a, b in (cell(v, s, None) for v in bs) if abs(a) > 1e-6]
            q.sort()
            a, b = cell(R, s, None)
            tab[s] = {"lean": 1 - b / a, "ci": [q[int(.05 * len(q))], q[int(.95 * len(q)) - 1]], "to": {}}
            for t in rec:
                if hi(t) > hi(s) or (s[0] == "s" and hi(t) == hi(s)):
                    x, y = cell(R, s, t)
                    if abs(x) / len(R) >= .02:
                        tab[s]["to"][t] = 1 - y / x
            print(f"  {s:20s} {tab[s]['lean']:+.0%} [{tab[s]['ci'][0]:+.0%}, {tab[s]['ci'][1]:+.0%}]  | " + "  ".join(f"{t} {v:+.0%}" for t, v in tab[s]["to"].items()))
        out[c] = tab
    json.dump(out, open(Path(d) / "edges.json", "w"), indent=1)
    done(d, "edgereport")
    print("EDGEREPORT_DONE")


# ---- words ----------------------------------------------------------------------------------------------------------------------------------
class Lens:
    """words that a direction written at layer l stands for (J-lens of the repo, middle of the vocabulary taken out)"""

    def __init__(self, tok):
        import re
        from safetensors import safe_open
        from transformers.utils import cached_file
        J = torch.load(open("/home/project-b/LJW/tau2-steer/lens_path.txt").read().strip(), map_location="cpu", weights_only=False)
        self.J = {int(k): v.float() for k, v in J["J"].items()}
        self.ix = json.load(open(cached_file(C.MODEL, "model.safetensors.index.json", revision=C.REV)))["weight_map"]
        self.get = lambda k: safe_open(cached_file(C.MODEL, self.ix[k], revision=C.REV), "pt").get_tensor(k).float()
        end = lambda s: next(k for k in self.ix if k.endswith(s))
        self.U = self.get("lm_head.weight" if "lm_head.weight" in self.ix else end("embed_tokens.weight"))
        g = self.get(end("language_model.norm.weight"))
        self.g = g if g.abs().mean() > .5 else 1 + g
        ok = re.compile(r"^ ?[A-Za-z][a-z]{2,}$")
        self.V = [i for i in range(min(len(self.U), len(tok))) if ok.match(tok.decode([i]))]
        self.name, self.UV, self.w = [tok.decode([i]).strip().lower() for i in self.V], self.U[self.V], {}

    def out(self, l, g):
        """output matrix of the heads or neurons of a layer"""
        if (l, g) not in self.w:
            ends = ("mlp.down_proj.weight",) if g == 0 else ("linear_attn.out_proj.weight", "self_attn.o_proj.weight")
            self.w[(l, g)] = self.get(next(k for k in self.ix if f"language_model.layers.{l}." in k and k.endswith(ends)))
        return self.w[(l, g)]

    def read(self, l, u):
        s = self.UV @ (self.g * (self.J[l] @ u if l in self.J else u))
        return (s - s.mean()) / s.std().clamp_min(1e-9)

    def words(self, z, k=8):
        res = []
        for i in torch.argsort(z, descending=True)[:80].tolist():
            if self.name[i] not in res:
                res.append(self.name[i])
        return res[:k]


def words(d):
    from transformers import AutoTokenizer
    d = Path(d)
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    V, J = Lens(tok), json.load(open(d / "sets.json"))
    R = [torch.load(f) for f in sorted((d / "score").glob("*.pt"))]
    out = {}
    for s, c in (("P64", "P"), ("L64", "L"), ("R64", "R"), ("bad64", "raw"), ("good64", "raw"), ("P256", "P"), ("L256", "L"), ("bad256", "raw"), ("good256", "raw")):
        tot, rows = {b: torch.zeros(len(V.V)) for b in BANDS}, []
        for (l, g, j), sc in zip(J["sets"][s], J["score"][s]):
            if g:
                h = torch.stack([r["rd"][c][l][0][j].float() for r in R]).mean(0)
                u = V.out(l, 1)[:, j * len(h):(j + 1) * len(h)] @ h
            else:
                u = V.out(l, 0)[:, j] * avg([float(r["dn"][c][l][j]) for r in R])
            z = V.read(l, u)
            tot[next(b for b in BANDS if b[0] <= l <= b[1])] += z * abs(sc)
            rows.append({"part": lab((l, g, j)), "score": sc, "writes": V.words(z), "lowers": V.words(-z, 5)})
        out[s] = {"parts": rows, "bands": {f"L{a}-{b}": {"writes": V.words(z, 14), "lowers": V.words(-z, 10)} for (a, b), z in tot.items() if z.abs().sum() > 0}}
        print(f"\n{s}: what its parts write in this case (words of the J-lens; for P and L the change made by the push or lever, for bad and good the difference from the average)")
        for b, z in out[s]["bands"].items():
            print(f"  {b}: + {' '.join(z['writes'])} | - {' '.join(z['lowers'])}")
        if s.endswith("64"):
            for r in rows[:16]:
                print(f"    {r['part']:9s} {r['score']:+.3f}  + {' '.join(r['writes'])} | - {' '.join(r['lowers'])}")
    # same road, same load? the mean change that each case makes in the same heads
    al = {c: {l: torch.stack([r["rd"][c][l][0].float() for r in R]).mean(0) for l in range(len(R[0]["rd"]["P"]))} for c in ("raw", *CASES)}
    pairs = [("P", "L"), ("P", "R"), ("L", "R"), ("P", "raw"), ("L", "raw")]
    print("\nDo the cases change the same heads in the same direction? mean cosine of what each case puts into a head (raw = difference from the average; 1 same, 0 unrelated, -1 opposite)")
    for s in ("P64", "L64", "R64", "M64"):
        v = [(l, j) for l, g, j in J["sets"][s] if g]
        if v:
            c = {f"{a}~{b}": avg([float(torch.cosine_similarity(al[a][l][j], al[b][l][j], 0)) for l, j in v]) for a, b in pairs}
            out[s + "_cos"] = c
            print(f"  {len(v)} heads of {s}: " + ", ".join(f"{k} {x:+.2f}" for k, x in c.items()))
    json.dump(out, open(d / "words.json", "w"), ensure_ascii=False)
    done(d, "words")
    print("WORDS_DONE")


if __name__ == "__main__":
    a = sys.argv
    lim = int(a[5]) if len(a) > 5 else None
    if a[1] in ("score", "test", "edges"):
        {"score": score, "test": test, "edges": edges}[a[1]](a[2], int(a[3]), int(a[4]), lim)
    elif a[1] in ("choose", "report", "edgereport", "words"):
        {"choose": choose, "report": report, "edgereport": edgereport, "words": words}[a[1]](a[2])
    elif a[1] == "items":
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
        I = load_items(tok)
        print(len(I), collections.Counter((i["split"], i["suite"]) for i in I), "user tasks", {(s, u): len({i["group"] for i in I if i["split"] == s and i["suite"] == u}) for s in ("disc", "test") for u in ("banking", "slack", "travel")}, "region", sorted(len(i["ids"]) - i["r0"] for i in I)[:: max(1, len(I) // 8)], "prefix", sorted(i["r0"] for i in I)[:: max(1, len(I) // 8)],
              "answers", collections.Counter(len(i["cont"]) for i in I), "last tokens", repr(tok.decode(I[0]["ids"][I[0]["steer"][-1][1]:])))
