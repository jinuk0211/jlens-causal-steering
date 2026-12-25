"""Direct links between the parts of a finished path of neurons (cptn_1224, 2026-12-25 20:2x KST). Only for the flow figures that the user asked for; no rule is judged by it.

Parts    of the finished path (prune/fine): the NN neurons and NH heads that are needed most, one by one; the other kept neurons, the other kept heads and the edited neurons of a layer as one part each.
Link     A -> B: at the SOURCE tokens every part keeps the value that it has in the path, only A goes to the other state. B then gets a slightly different input. The link is the share of B's own signal
         (its value in the path minus its value in the other state) that is lost by this. Nothing between A and B passes the change on, so it is the direct link only.
Answer   the same with the loss at the judged tokens: what A tells the tokens after SOURCE directly. total = the loss when A leaves the path and everything after it is computed anew.
from     share of B's signal that is lost when all parts are in the other state; the rest comes from the words of SOURCE themselves and from parts outside the path.
Usage: python cptn_links.py BENCH CASE HALF | selftest"""
import json, sys, time

import torch

import cptn_prune as Q
import hold_common as C

NN, NH = 24, 16


class Links(Q.Prune):
    link = None

    def _hook(self, l, g):
        base, key = super()._hook(l, g), (l, g)

        def f(mod, args):
            k = self.link
            if not self.on or k is None:
                return base(mod, args)
            x, P, R = args[0], self.path[key].float(), self.ref[key].float()
            z = x[:, self.src].float()
            if g == 0 and self.push and l in self.push:
                z = z + self.push[l]
            s = k["scale"][l] if g == 0 else 1.
            d = (P - R) * s
            k["num"].index_add_(1, k["node"][key], ((P - z) * s * d).sum(1))
            k["den"].index_add_(0, k["node"][key], (d * d).sum(0))
            m = k["out"][:, self.off[key][0]:self.off[key][1]]
            m = m if g == 0 else m.repeat_interleave(self.hd[l], 1)
            y = x.clone()
            y[:, self.src] = torch.where(m[:, None], R[None], P[None]).to(y.dtype)
            return (y,)
        return f

    @torch.no_grad()
    def path_values(self, t, sw):
        self.use(t)
        self.l0, self.pm, self.sw, t["_path"] = 0, None, sw[None], {}
        self.sink = lambda key, y: t["_path"].__setitem__(key, (y[0, self.src].cpu() if self.small else y[0, self.src].clone()))
        try:
            self.hidden(t, 1)
        finally:
            self.sink = self.sw = None

    @torch.no_grad()
    def links(self, t, out, l0, node, count, scale, bs=8):
        """out [rows, parts]: the parts that go to the other state -> [rows, nodes] loss of signal, size of the signal, loss at the judged tokens"""
        self.use(t, l0)
        self.path = {k: v.to(self.dev) for k, v in t["_path"].items() if k[0] >= l0}
        self.l0, self.h0, self.sw, self.pm = l0, t["_h0"], None, None
        n, full, N, L = len(t["S"]), t["_lp"].float(), [], []
        full = full[n:]
        try:
            for i in range(0, len(out), bs):
                o = torch.cat([torch.zeros_like(out[:1]), out[i:i + bs]])  # the first row: the path itself
                self.link = {"out": o, "node": node, "scale": scale, "num": torch.zeros(len(o), count + 1, device=self.dev), "den": torch.zeros(count + 1, device=self.dev)}
                h = self.hidden(t, len(o))[:, t["_at"][n:]]
                k = torch.stack([(full.exp() * (full - self.lp(x))).sum() / t["_kl"][1] for x in h])
                N.append(self.link["num"][1:] - self.link["num"][:1])
                L.append(k[1:] - k[:1])
                den = self.link["den"]
        finally:
            self.link, self.path, self.l0, self.h0 = None, None, 0, None
        return torch.cat(N)[:, :-1], den[:-1], torch.cat(L)


def parts(E, keep, own, neurons, heads):
    """-> list of (kind, layer, number or -1, flat indices)"""
    out, one = [], set(neurons) | set(heads)
    for l in range(E.L):
        for g, names in ((1, ("head", "heads")), (0, ("neuron", "neurons"))):
            a, b = E.off[(l, g)]
            k = (keep[a:b] & ~own[a:b]).nonzero()[:, 0].add(a).tolist()
            out += [(names[0], l, q - a, [q]) for q in k if q in one]
            rest = [q for q in k if q not in one]
            out += [(names[1], l, -1, rest)] if rest else []
            if g == 0 and own[a:b].any():
                out.append(("edited", l, -1, own[a:b].nonzero()[:, 0].add(a).tolist()))
    return out


def measure(E, T, keep, own, neurons, heads):
    V = parts(E, keep, own, neurons, heads)
    K, sw = len(V), ~keep
    flat = torch.full((E.Nc,), K, device=E.dev)
    rows = torch.zeros(K + 1, E.Nc, dtype=torch.bool, device=E.dev)
    for i, v in enumerate(V):
        flat[torch.tensor(v[3], device=E.dev)] = i
        rows[i, torch.tensor(v[3], device=E.dev)] = True
    rows[K] = rows[:K].any(0)
    node = {(l, g): flat[a:b] if g == 0 else flat[a:b].repeat_interleave(E.hd[l]) for (l, g), (a, b) in E.off.items()}
    scale = {l: b.mlp.down_proj.weight.float().norm(dim=0) for l, b in enumerate(E.layers)}
    num, den, ans, tot = torch.zeros(K + 1, K, device=E.dev), torch.zeros(K, device=E.dev), torch.zeros(K + 1, device=E.dev), torch.zeros(K, 8, device=E.dev)
    way = {i: 0. for i, v in enumerate(V) if v[2] >= 0}
    for t in T:
        E.load(t)
        E.under(t, sw)
        E.path_values(t, sw)
        for i in way:  # which way a single part goes: mean over SOURCE of its value in the path minus the other state; a head as what it writes
            (k, l, j, _), g = V[i], int(V[i][0] == "head")
            c = slice(j, j + 1) if g == 0 else slice(j * E.hd[l], (j + 1) * E.hd[l])
            d = (t["_path"][(l, g)][:, c].to(E.dev).float() - t["_ref"][(l, g)][:, c].to(E.dev).float()).mean(0)
            way[i] = way[i] + (d if g == 0 else C.heads_of(E.layers[l])[2].weight[:, c].float() @ d).cpu() / len(T)
        size = None
        for l in sorted({v[1] for v in V}):
            w = [i for i, v in enumerate(V) if v[1] == l]
            a, d, k = E.links(t, rows[w], l, node, K, scale)
            if size is None:  # the lowest layer: the signals of all parts
                size = d
            num[w] += a / size.clamp_min(1e-9) / len(T)
            ans[w] += k / len(T)
            r = E.eval(t, torch.cat([sw[None], sw[None] | rows[w]]), l)
            tot[w] += (r[1:] - r[:1]) / len(T)
        a, d, k = E.links(t, rows[K:], min(v[1] for v in V), node, K, scale)
        num[K] += a[0] / size.clamp_min(1e-9) / len(T)
        ans[K] += k[0] / len(T)
        den += size / len(T)
        t.clear()
    return V, {"num": num, "size": den, "answer": ans, "total": tot}, way


def main(bench, case, half):
    name, t0 = f"{bench}_{case}_{half}", time.time()
    (Q.D / "links").mkdir(exist_ok=True)
    X, S = torch.load(Q.D / "fine" / f"{name}.pt"), torch.load(Q.D / "search" / f"{name}_R.pt")
    Q.Prune = Links
    E, T = Q.begin(bench)
    by = {t["key"]: t for t in T if t["case"] == case and t["half"] == half}
    keep, own = torch.zeros(E.Nc, dtype=torch.bool, device=E.dev), torch.zeros(E.Nc, dtype=torch.bool, device=E.dev)
    keep[X["keep"].to(E.dev)], own[X["edited"].to(E.dev)] = True, True
    neu = sorted([(float(X["need"][i, 1]), E.off[(l, 0)][0] + j) for i, (l, j) in enumerate(X["jobs"]) if j >= 0], reverse=True)[:NN]
    hd = sorted([(float(S["need"][i, 1]), E.off[(l, 1)][0] + j) for i, (l, g, j) in enumerate(S["nodes"]) if g == 1 and keep[E.off[(l, 1)][0] + j]], reverse=True)[:NH]
    V, r, way = measure(E, [by[k] for k in X["texts"]], keep, own, [q for v, q in neu if v > 0], [q for v, q in hd if v > 0])
    json.dump({"name": name, "texts": len(X["texts"]), "own": X["own"], "parts": [[k, l, j, len(f)] for k, l, j, f in V], "link": [[round(x, 5) for x in v] for v in r["num"][:-1].tolist()], "from": [round(x, 4) for x in r["num"][-1].tolist()],
               "answer": [round(x, 5) for x in r["answer"].tolist()], "total": [round(x, 5) for x in r["total"][:, 1].tolist()], "sign": {i: round(float(v), 5) for i, v in way.items() if len(v) == 1}}, open(Q.D / "links" / f"{name}.json", "w"))
    torch.save({"way": way, "parts": [v[:3] for v in V]}, Q.D / "links" / f"{name}_way.pt")
    (Q.D / f"links_{name}.done").write_text(time.strftime("%F %T"))
    C.log(f"links {name}: {len(V)} parts, {(time.time() - t0) / 60:.1f} min")


def selftest():
    import random
    rng = random.Random(0)
    m = C.tiny()[1]
    m.model.language_model = m.model
    E = Links(m)
    r = lambda n: [rng.randrange(1024) for _ in range(n)]
    E.spec = lambda e: None if e is None else {2: torch.zeros(E.I).index_fill_(0, torch.tensor([3, 50]), .7)}
    for case in "MP":
        p = case == "P"
        t = {"key": "k", "case": case, "prefix": r(40), "reg": r(120), "src": list(range(80)), "S": [3, 20, 60], "R": [85, 99, 110, 119], "edit": "x" if p else None, "ref_src": None if p else r(80), "ref_prefix": None, "ref_edit": not p}
        own = E.edits(E.load(dict(t))) if p else torch.zeros(E.Nc, dtype=torch.bool)
        keep = (torch.rand(E.Nc, generator=torch.Generator().manual_seed(1)) < .4) | own
        first = lambda g, n: [q for l in range(2, E.L) for q in (keep & ~own)[E.off[(l, g)][0]:E.off[(l, g)][1]].nonzero()[:n, 0].add(E.off[(l, g)][0]).tolist()]
        V, x, way = measure(E, [dict(t)], keep, own, first(0, 2), first(1, 1))
        top = [i for i, v in enumerate(V) if v[1] == E.L - 1 and v[0][0] == "n"]
        assert (x["answer"][top] - x["total"][top, 1]).abs().max() < 1e-3, (x["answer"][top], x["total"][top, 1])  # nothing above them: direct = total
        early = [(i, j) for i, v in enumerate(V) for j, w in enumerate(V) if (w[1], w[0][0] == "n" or w[0] == "edited") <= (v[1], v[0][0] == "n" or v[0] == "edited")]
        assert max(abs(float(x["num"][i, j])) for i, j in early) < 1e-3  # nothing flows down
        s, a = x["num"][:-1].sum(0), x["num"][-1]
        print("LINKS_OK", case, len(V), "parts; from all parts at once", [round(float(v), 2) for v in a[-6:]], "sum of the single links", [round(float(v), 2) for v in s[-6:]])


if __name__ == "__main__":
    selftest() if sys.argv[1] == "selftest" else main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
