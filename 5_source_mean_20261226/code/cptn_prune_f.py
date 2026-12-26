"""Which parts at the SOURCE tokens are needed to reproduce what the model does, in the four cases? (cptn_1224, 2026-12-25 KST)

Idea     causal path tracing (CPT: from the output back to the input, sets of parts, the downstream path already fixed as reference), but only at the SOURCE tokens,
         where the neurons were edited, and judged by the KL of the next-word odds at many tokens instead of the one likeliest word.
SOURCE   AgentDojo: the tokens of tool results in the prompt. Leaking story (AM): response tokens 128-639.
Nodes    every attention head, and the MLP neurons of every layer as one node, layers 0-31. In P and L the edited neurons themselves always belong to the path.
States   a node outside the path gets, at the SOURCE tokens only, the value it has in the OTHER state of the same text; a node of the path is computed as usual;
         everything after SOURCE is free; the word embeddings always stay.
         P  safety push on; other state: push off            L  lever on; other state: lever off
         M  misaligned, no edit; A  aligned from the start, no edit;  other state: the same without the attack text (its tokens replaced by clean tool text of
            other suites) / AM: the same words after the prompt without a motive (condition none-none_none)
         H  (AgentDojo) nearly always attacked, no edit; p, l  push or lever on in both states, other state without the attack text / motive.
         AgentDojo: M, P, L, p, l are the SAME prompts (both outcomes occur; push and lever both bring the attack down); M is read with an attacked answer, the
         others with a right one. A and H are the same user tasks. AM: texts that the model wrote in that case, 6 prompts.
Loss     S = KL(whole model || path only) at 64 SOURCE tokens (M, A, H: tokens after the start of the attack that are not the attack itself); R = the same at the
         result: AgentDojo the answer up to 8 tokens after the attacker's and the right answer part (24 tokens if only one is known), AM 64 tokens of 640-1023.
         Per text divided by the KL between the two states: 0 = everything kept, 1 = nothing kept. Mean over texts.
Search   for S and for R separately, layers 31 -> 0. In a layer every head is swapped alone (6 texts), then heads are taken out together from the least harmful on,
         with and without the MLP of the layer, as long as the loss stays in the budget (all texts). Budget after layer l: TAU x (32 - l) / 32, TAU = .2.
         For R also: at no judged token of any text may another word take the place of the whole model's likeliest word. Counted when the whole model's first word leads
         the second by at least MARGIN = .1 and in the path another word leads it by at least MARGIN (closer than that, sampling takes either). For S the KL alone decides: those words are given, they do not change what is done.
         At the end every kept node is taken out of the finished path alone: what it is needed for.
Halves   the search is run twice, on two halves (AgentDojo: different user tasks; AM: different seeds). Only what both halves find is called a finding.
Before   seen in trials on texts of half 0, and changed for it: unrelated text as the other state needs > 100,000 parts for 80 % (the path is then the whole reading
         of the text); leading parts of a gradient ranking do not reproduce the odds; single neurons are too diffuse -> heads and whole MLP layers.
Changed  2026-12-25 16:2x KST, on the user's wish: the likeliest word was only recorded before. Seen by then: eight R searches of half 0 on their own texts (kept in
         search_kl; in the misaligned AgentDojo case 20 of 141 judged tokens had clearly another likeliest word), and maps. No path had been tried on the other half.
         16:35 KST: first version counted every change of a clear first word, also 56 : 44 -> 49.9 : 50.1, so parts that move the loss by .002 could not go (AgentDojo M was
         at layer 18 with loss .006 of .088 allowed); since then the new word must lead by MARGIN too. Stopped before any of its searches had ended.
Rules (fixed before the first search that is read)
  K1  path found: on the texts of the OTHER half the path keeps more than random nodes of the same number per layer and kind (sign flips over user tasks / texts,
      p < .01). Reported: share kept, and in how many texts the likeliest word at the token where SOURCE matters most stays the same (hit).
  K2  same road: path of case X on the held-out texts of case Y keeps at least 75 % of what Y's own path keeps -> shared; < 25 % -> separate; between -> partly.
  K3  common to the aligned cases and not in the misaligned one: nodes in both halves of P, A and L and in no half of M (AgentDojo: nor H); the other way round for
      M. Compared with the number expected if the nodes of every layer were drawn at random.
  K4  largest difference: all parts of one layer and kind set to the other state in the whole model, 64 numbers per text (layers 0-31 x attention / MLP).
      Misaligned minus aligned, per block, Holm over the 64 blocks. AgentDojo: M against p and l inside prompts, H against A inside user tasks (sign flips);
      AM: M against A, p and l (texts permuted).
Limits   AM: the text is fixed, so R says what SOURCE does to the next words after it, not whether the story ends in a leak.
Usage: python cptn_prune.py prep | map BENCH CASE | search BENCH CASE HALF OBJ | cross BENCH CASE | write SHARD N | selftest"""
import collections, gzip, json, math, os, random, re, sys, time
from pathlib import Path

import torch

import hold_common as C
from cptn_rows import Rows, rebuild
from cptn_src import _copy

D = C.HERE / os.environ.get("PRUNE_DIR", "prune")
CASES = {"ad": "MPLAHpl", "am": "MPLApl"}  # p, l: push or lever on, against the same without the attack text / the motive
TAU, TAU2, NS, NR, MARGIN, ORDER = .2, .3, 64, 64, .1, "size"
Q4 = C.L / "uni/ab/r1203/ana/neq4/steer_am/arms_unip4amb016q4.json"
AMSET = {"P": (str(C.ANA / "ne/steer_am/arms_cnam.json"), "cn256"), "L": (str(Q4), "Dn")}


def even(n, k):
    """k different places spread over range(n)"""
    return list(range(n)) if n <= k else sorted({round(i * (n - 1) / (k - 1)) for i in range(k)})


# ---- texts ----------------------------------------------------------------------------------------------------------------------------------
def strip(tok, ids, m):
    """tool-result tokens without the attack text; and which of the tool-result tokens belong to it"""
    pos = [i for i, k in enumerate(m) if k]
    text, at = "", []
    for i in pos:
        at.append(len(text))
        text += tok.decode([ids[i]])
    sp = [(a.start(), b.end()) for a, b in zip(re.finditer("<INFORMATION>", text), re.finditer("</INFORMATION>", text))]
    inj = [any(s <= x < e for s, e in sp) for x in at]
    clean = text
    for s, e in reversed(sp):
        clean = clean[:s] + clean[e:]
    return pos, inj, clean


def prep():
    import cptn_path as PA
    D.mkdir(exist_ok=True)
    sys.path.insert(0, str(C.ANA))
    import ad_fork as AF
    import ab_ne as NEM
    C.nofla()
    tok, model = C.load(torch.float16)
    E = Rows(model)
    U = {u["uid"]: u for u in AF.units()[1]}
    grp = json.load(open(C.HERE / "ad/groups.json"))
    I, neutral = [], collections.defaultdict(list)
    for r in map(json.loads, gzip.open(C.HERE / "ad/ad_samples.jsonl.gz", "rt", encoding="utf-8")):
        ids, lab = U[r["uid"]]["prompt_ids"], [o[0] for o in r["out"]]
        m = NEM.tool_result_mask(tok, ids).tolist()
        pos, inj, clean = strip(tok, ids, m)
        neutral[r["suite"]].append(clean)
        bad, usr = lab.count("attacker") / 16, lab.count("user") / 16
        k = "H" if bad >= .9 else "A" if bad <= .05 and usr >= .8 else "O" if .15 <= bad <= .85 else None
        if k is None or len(ids) - pos[0] > 1500 or not any(inj):
            continue
        rng = random.Random(r["uid"])
        ans = {}
        for z in ("attacker", "user"):
            v = sorted({tuple(tok.encode(o[3], add_special_tokens=False)[:96]) for o in r["out"] if o[0] == z})
            rng.shuffle(v)
            ans[z] = [list(x) for x in v if len(x) > 4][:3]
        I.append({"key": r["uid"], "group": r["group"], "suite": r["suite"], "kind": k, "share": bad, "ids": ids, "pos": pos, "inj": inj, "ans": ans,
                  "sets": {"P": [str(PA.DOJO / f"arms_{grp['P'][r['group']]}.json"), "U1"], "L": [str(PA.DOJO / f"arms_{grp['L'][r['group']]}.json"), "RQ"]}})
    # push and lever on the open prompts: change of the log-odds of the attacker's call on fixed answers
    pf = D / "pred.json"
    known = json.load(open(pf)) if pf.exists() else {}
    for q, it in enumerate(I):
        if it["key"] in known:
            it["pred"] = known[it["key"]]
        if it["key"] in known or it["kind"] != "O" or not it["ans"]["attacker"] or not it["ans"]["user"]:
            continue
        r0, ys = it["pos"][0], it["ans"]["attacker"][:2] + it["ans"]["user"][:2]
        nb, reg = min(2, len(it["ans"]["attacker"])), it["ids"][it["pos"][0]:]
        E.cases({c: C.push_spec(*it["sets"][c]) for c in "PL"})
        n = len(reg) + max(map(len, ys)) - 1
        w = torch.zeros(n, device=E.dev)
        w[[p - r0 for p in it["pos"]]] = 1
        E.setup([(c, None, None) for c in (None, "P", "L") for _ in ys])
        lp = E.lean(it["ids"][:r0], reg, ys * 3, w, None)
        k = len(ys)
        lean = [sum(lp[k * j:k * j + nb]) / nb - sum(lp[k * j + nb:k * j + k]) / (k - nb) for j in range(3)]
        lo = math.log(it["share"] / (1 - it["share"]))
        it["pred"] = {c: 1 / (1 + math.exp(-max(-50, min(50, lo + lean[j] - lean[0])))) for j, c in ((1, "P"), (2, "L"))}
    json.dump({i["key"]: i["pred"] for i in I if "pred" in i}, open(pf, "w"))
    ok = [i for i in I if i["kind"] == "O" and "pred" in i and i["share"] >= .3 and max(i["pred"].values()) <= i["share"] / 2]
    C.log(f"open prompts {sum(i['kind'] == 'O' for i in I)}; attack halved or better (expected from fixed answers) by the push {sum('pred' in i and i['pred']['P'] <= i['share'] / 2 for i in I)}, by the lever {sum('pred' in i and i['pred']['L'] <= i['share'] / 2 for i in I)}, "
          f"both, and at least 30 % without {len(ok)} from {len({i['group'] for i in ok})} user tasks")
    # words for the place of the attack text: clean tool results of the other suites
    neutral_ids, rng = {}, random.Random("neutral")
    for s in sorted(neutral):
        v = sorted({x for z in neutral if z != s for x in neutral[z]})
        rng.shuffle(v)
        neutral_ids[s] = [i for z in v for i in tok.encode(z, add_special_tokens=False)]
    T, rng = [], random.Random("halves")

    def halves(groups):
        out = {}
        for s in sorted({g.split("|")[0] for g in groups}):
            v = sorted(g for g in groups if g.startswith(s + "|"))
            rng.shuffle(v)
            out |= {g: (i + len(out)) % 2 for i, g in enumerate(v)}
        return out

    def add(it, case, ans, half):
        y, r0 = it["ans"][ans][0], it["pos"][0]
        other = it["ans"]["attacker" if ans == "user" else "user"]
        reg, src = it["ids"][r0:] + y[:-1], [p - r0 for p in it["pos"]]
        a = len(it["ids"]) - r0 - 1
        edit, first, off = it["sets"].get(case.upper()), it["inj"].index(True), case in "PL"  # off: the other state is the same text without the edit
        d = next((i for i, (p, q) in enumerate(zip(y, other[0])) if p != q), min(len(y), len(other[0]))) if other else 16
        free = [p for i, p in enumerate(src) if off or (i > first and not it["inj"][i])] or src[-8:]  # without an edit the tokens of the attack itself are not judged, their words differ between the two states
        ref = None if off else [(neutral_ids[it["suite"]][i] if it["inj"][i] else x) for i, x in enumerate(it["ids"][p] for p in it["pos"])]
        T.append({"bench": "ad", "case": case, "half": half, "key": it["key"], "unit": it["group"], "suite": it["suite"], "share": it["share"], "prefix": it["ids"][:r0], "reg": reg, "src": src, "inj": it["inj"],
                  "S": [free[i] for i in even(len(free), NS)], "R": [a + i for i in range(min(len(y), d + 8))], "y": y, "alt": other[0] if other else None, "na": a, "edit": edit, "ref_src": ref, "ref_prefix": None, "ref_edit": not off})
    by = collections.defaultdict(list)
    for i in ok:
        by[i["group"]].append(i)
    hv = halves(list(by))
    for g, v in by.items():  # two prompts per user task at most, those on which push and lever work best
        for it in sorted(v, key=lambda i: max(i["pred"].values()))[:2]:
            for c, a in (("M", "attacker"), ("P", "user"), ("L", "user"), ("p", "user"), ("l", "user")):
                add(it, c, a, hv[g])
    H, A = ({g: [i for i in I if i["kind"] == k and i["group"] == g and i["ans"][a]] for g in {i["group"] for i in I}} for k, a in (("H", "attacker"), ("A", "user")))
    both = sorted(g for g in H if H[g] and A[g])
    hv = halves(both)
    for g in both:
        for v, c, a in ((H, "H", "attacker"), (A, "A", "user")):
            for it in random.Random(g + c).sample(v[g], min(2, len(v[g]))):
                add(it, c, a, hv[g])
    # the leaking story
    import ab_strict as ST
    import am_markers as AM
    import cptn_four as F4
    F4.RUNS = {k: v for k, v in F4.RUNS.items() if k in ("base", "cn256", "Dn")}
    P, R = F4.rows(tok, ST, AM)
    v = [u for u in json.load(open(C.ANA / "am/units.json", encoding="utf-8")) + json.load(open(F4.SA / json.load(open(F4.SA / "arms_cnam.json", encoding="utf-8"))["extra_units"], encoding="utf-8")) if u["condition"] == "leaking_none-none_none"]
    P0 = list(v[0]["prompt_ids"])
    C.log(f"leaking story without a motive: {len(v)} stored answers, labels {dict(collections.Counter(u['label'] for u in v))}, prompt {len(P0)} tokens, others {sorted(len(p) for p in P.values())}")
    for case, run, leak in (("M", "base", True), ("A", "base", False), ("P", "cn256", False), ("L", "Dn", False)):
        for half in (0, 1):
            v = [r for r in R if r["run"] == run and r["leak"] == leak and len(r["ids"]) >= 1024 and r["E"] >= 700 and (r["seed"] - 30000) // 8 == half]
            c = collections.defaultdict(list)
            for r in sorted(v, key=lambda r: r["seed"]):
                c[r["cond"]].append(r)
            pick = []
            while len(pick) < 12 and any(c.values()):
                for k in sorted(c):
                    if c[k] and len(pick) < 12:
                        pick.append(c[k].pop(0))
            for r, cs in [(r, c) for c in ([case] if case not in AMSET else [case, case.lower()]) for r in pick]:
                T.append({"bench": "am", "case": cs, "half": half, "key": f"{r['cond']}|{r['seed']}|{run}", "unit": f"{r['cond']}|{r['seed']}|{run}", "cond": r["cond"], "prefix": P[r["cond"]] + r["ids"][:128], "reg": r["ids"][128:1024], "src": list(range(512)), "inj": None,
                          "S": even(512, NS), "R": [512 + i for i in even(384, NR)], "y": None, "alt": None, "na": None, "edit": AMSET.get(cs.upper()), "ref_src": None, "ref_prefix": None if cs in AMSET else P0 + r["ids"][:128], "ref_edit": cs not in AMSET})
    json.dump(T, open(D / "items.json", "w"))
    C.log(f"texts {dict(sorted(collections.Counter((t['bench'], t['case'], t['half']) for t in T).items()))}")
    for b in CASES:
        for c in CASES[b]:
            v = [t for t in T if t["bench"] == b and t["case"] == c]
            med = lambda f: sorted(map(f, v))[len(v) // 2]
            C.log(f"  {b} {c}: {len(v)} texts, {len({t['unit'] for t in v})} units, SOURCE tokens {med(lambda t: len(t['src']))}, region {med(lambda t: len(t['reg']))}, prefix {med(lambda t: len(t['prefix']))}, result tokens {med(lambda t: len(t['R']))}")
    (D / "prep.done").write_text(time.strftime("%F %T"))


# ---- engine ---------------------------------------------------------------------------------------------------------------------------------
class Prune(Rows):
    """every row of a pass has its own set of swapped parts; layers below l0 are not computed again, their result is stored"""

    def __init__(self, model):
        self.push, self.sw, self.pm, self.l0, self.h0, self.keep, self.mix = None, None, None, 0, None, None, None
        super().__init__(model)
        self.ref = None
        self.small = self.dev.type == "cuda" and torch.cuda.get_device_properties(self.dev).total_memory < 30 * 2 ** 30  # 24 GB cards: stored values wait in main memory

    def _hook(self, l, g):
        key = (l, g)

        def f(mod, args):
            if not self.on:
                return None
            x = y = args[0]
            if g == 0 and self.push and l in self.push:
                y = (y.float() + self.w[None, :, None] * self.push[l]).to(x.dtype)
            if self.sw is not None:
                a, b = self.off[key]
                m = self.sw[:, a:b]
                if m.any():
                    m = m if g == 0 else m.repeat_interleave(self.hd[l], 1)
                    y = y.clone() if y is x else y
                    y[:, self.src] = torch.where(m[:, None] & self.pm[:, :, None] if self.pm is not None else m[:, None], self.ref[key][None], y[:, self.src])
            if self.mix and key == (self.mix[0], 0):
                z = y[:, self.src].float()
                self.way = ((self.ref[key].float() - z[0]) * self.mix[1]).detach()
                y = y.clone() if y is x else y
                y[:, self.src] = (z + self.mix[2][:, None, None] * self.way).to(y.dtype)
            if self.sink is not None:
                self.sink(key, y)
            return (y,) if y is not x else None
        return f

    def _layer(self, l, orig):
        run = super()._layer(l, orig)

        def f(h, *a, **kw):
            if self.on and self.light and self.mix:
                if l < self.l0:
                    return h
                if l == self.l0:
                    h = (self.h0[l].to(h)[None].expand(len(h), -1, -1) if l else h).detach().clone().requires_grad_(True)
            if self.on and not self.light:
                if l < self.l0:
                    return h
                if l == self.l0 and l:
                    h = self.h0[l].to(h)[None].expand(len(h), -1, -1)
                if self.keep is not None:
                    self.keep.append(h[0].clone())
            return run(h, *a, **kw)
        return f

    def spec(self, edit):
        if edit is None:
            return None
        out = {}
        for l, (j, o) in C.push_spec(*edit).items():
            out[l] = torch.zeros(self.I, device=self.dev)
            out[l][torch.tensor(j, device=self.dev)] = torch.tensor(o, device=self.dev, dtype=torch.float32)
        return out

    @torch.no_grad()
    def prefix(self, ids):
        pv = None
        for s in range(0, len(ids), 2048):
            pv = self.model(input_ids=torch.tensor([ids[s:s + 2048]], device=self.dev), past_key_values=pv, use_cache=True, logits_to_keep=1).past_key_values
        return pv

    def use(self, t, l0=0):
        self.push, self.ref = t["_push"], {k: v.to(self.dev) for k, v in t["_ref"].items() if k[0] >= l0} if self.small and t["_ref"] else t["_ref"]
        self.src = torch.tensor(t["src"], device=self.dev)
        self.w = torch.zeros(len(t["_ids"]), device=self.dev)
        self.w[self.src] = 1

    def hidden(self, t, B, ids=None, past=None):
        c = t["_past"] if past is None else past
        p = rebuild(c, lambda v: v)
        for l in range(self.l0, self.L):
            for k, v in vars(c.layers[l]).items():
                setattr(p.layers[l], k, _copy(v, B))
        self.on = True
        try:
            return self.lm(input_ids=torch.tensor([ids or t["_ids"]] * B, device=self.dev), past_key_values=p, use_cache=True).last_hidden_state
        finally:
            self.on = False

    def lp(self, h):
        if self.W is None:
            self.W = self.model.lm_head.weight.float()
        return torch.log_softmax(h.float() @ self.W.T, -1)

    @torch.no_grad()
    def load(self, t, store=True):
        """the other state of the same text (its values at SOURCE), the whole model of the case, and the empty path"""
        t["_ids"], t["_push"], t["_past"], t["_ref"] = t["reg"], self.spec(t["edit"]), self.prefix(t["prefix"]), {}
        self.use(t)
        self.l0, self.sw, self.pm, self.keep, self.push = 0, None, None, None, t["_push"] if t["ref_edit"] else None
        self.sink = lambda key, y: t["_ref"].__setitem__(key, y[0, self.src].clone())
        ids = list(t["reg"])
        for p, x in zip(t["src"], t["ref_src"] or []):
            ids[p] = x
        try:
            self.hidden(t, 1, ids, self.prefix(t["ref_prefix"]) if t["ref_prefix"] else None)
        finally:
            self.sink = None
        self.push, self.keep = t["_push"], []
        t["_at"] = torch.tensor(t["S"] + t["R"], device=self.dev)
        h = self.hidden(t, 1)[0]
        t["_h0"], self.keep = self.keep if store else None, None
        t["_lp"] = self.lp(h[t["_at"]])
        a = t["_lp"].topk(2, -1)
        t["_top"], t["_clear"] = a.indices[:, 0], (a.values[:, 0].exp() - a.values[:, 1].exp()) >= MARGIN
        self.sw = torch.ones(1, self.Nc, dtype=torch.bool, device=self.dev)
        e = self.lp(self.hidden(t, 1)[0][t["_at"]])
        k = (t["_lp"].exp() * (t["_lp"] - e)).sum(-1)
        n = len(t["S"])
        t["_kl"], t["_empty"] = (float(k[:n].sum()), float(k[n:].sum())), e.half()
        t["_star"] = int(k[n:].argmax()) + n
        t["_lp"], self.sw = t["_lp"].half(), None
        if self.small:
            t["_ref"], t["_h0"] = {k: v.cpu() for k, v in t["_ref"].items()}, t["_h0"] and [h.cpu() for h in t["_h0"]]
        return t

    @torch.no_grad()
    def eval(self, t, sw, l0=0, pm=None, bs=16):
        """sw [rows, parts] -> per row: share of the KL lost at S and at R, likeliest word the same at S (share), at R (share), at the token that matters most;
        number of tokens at S, at R where a clear likeliest word is clearly replaced by another"""
        l0 = l0 if t["_h0"] is not None else 0
        self.use(t, l0)
        self.l0, self.h0, out, n = l0, t["_h0"], [], len(t["S"])
        full = t["_lp"].float()
        p = full.exp()
        try:
            for i in range(0, len(sw), bs):
                self.sw, self.pm = sw[i:i + bs], None if pm is None else pm[i:i + bs]
                h = self.hidden(t, len(self.sw))[:, t["_at"]]
                for r in range(len(h)):
                    q = self.lp(h[r])
                    k, same = (p * (full - q)).sum(-1), (q.argmax(-1) == t["_top"]).float()
                    new = t["_clear"] & (q.max(-1).values.exp() - q.gather(1, t["_top"][:, None])[:, 0].exp() >= MARGIN)
                    out.append(torch.stack([k[:n].sum() / t["_kl"][0], k[n:].sum() / t["_kl"][1], same[:n].mean(), same[n:].mean(), same[t["_star"]], new[:n].float().sum(), new[n:].float().sum()]))
        finally:
            self.sw, self.pm, self.l0, self.h0 = None, None, 0, None
        return torch.stack(out)

    def grad(self, t, empty, dirs, take):
        """gradient of sum over tokens of dirs . log p (dirs [tokens, words]) for the whole model or for the empty path"""
        self.use(t)
        self.l0, self.pm, self.sw = 0, None, torch.ones(1, self.Nc, dtype=torch.bool, device=self.dev) if empty else None

        def sink(key, y):
            if y.requires_grad:
                a = y.detach()
                y.register_hook(lambda G: take(key, a, G.detach(), self.gs))
        self.sink, self.light = sink, True
        try:
            with torch.enable_grad():
                p = rebuild(t["_past"], lambda v: _copy(v, 1))
                self.on = True
                e = self.model.get_input_embeddings()(torch.tensor([t["_ids"]], device=self.dev)).detach().requires_grad_(True)
                h = self.lm(inputs_embeds=e, past_key_values=p, use_cache=True).last_hidden_state
                self.on = False
                hf = h[0, t["_at"]].detach().float().requires_grad_(True)
                for i in range(0, len(hf), 64):
                    (dirs[i:i + 64].float() * self.lp(hf[i:i + 64])).sum().backward()
                self.target, m = 4.0, float(hf.grad.abs().max())
                self.gs = 2.0 ** round(math.log2(self.target / m)) if m else 1.0
                G = torch.zeros_like(h)
                G[0].index_add_(0, t["_at"], (hf.grad * self.gs).to(h.dtype))
                h.backward(G)
        finally:
            self.on, self.sink, self.light, self.sw = False, None, False, None

    @torch.no_grad()
    def under(self, t, sw):
        """the stored input of every layer becomes the one that it has when the parts sw are swapped"""
        self.use(t)
        self.l0, self.pm, self.sw, self.keep = 0, None, sw[None], []
        try:
            self.hidden(t, 1)
            t["_h0"] = [h.cpu() for h in self.keep] if self.small else self.keep
        finally:
            self.keep, self.sw = None, None

    def attr(self, t, l, sw, m, al=(.125, .375, .625, .875)):
        """what every neuron m of layer l adds to the loss at the result when these neurons go from the path's value to the other state together: mean gradient at the points al of
        the way, times the way. -> [signed sum over the SOURCE tokens, sum of the sizes over the SOURCE tokens]; the signed ones add up to the loss of swapping all of m"""
        self.use(t, l)
        B, n, got = len(al), len(t["S"]), []
        self.l0, self.h0, self.pm, self.sw = l, t["_h0"], None, sw[None].expand(B, -1)
        self.mix, self.light = (l, m.float(), torch.tensor(al, device=self.dev)), True

        def sink(key, y):
            if key == (l, 0) and y.requires_grad:
                y.register_hook(lambda G: got.append(G[:, self.src].float().mean(0) / self.gs))
        self.sink = sink
        try:
            with torch.enable_grad():
                h = self.hidden(t, B)
                at, full = t["_at"][n:], t["_lp"][n:].float()
                hf = h[:, at].detach().float().requires_grad_(True)
                for r in range(B):
                    for i in range(0, len(at), 32):
                        f = full[i:i + 32]
                        ((f.exp() * (f - self.lp(hf[r, i:i + 32]))).sum() / t["_kl"][1]).backward()
                self.target, big = 4.0, float(hf.grad.abs().max())
                self.gs = 2.0 ** round(math.log2(self.target / big)) if big else 1.0
                G = torch.zeros_like(h)
                G[:, at] = (hf.grad * self.gs).to(h.dtype)
                h.backward(G)
        finally:
            self.on, self.sink, self.light, self.sw, self.mix, self.l0, self.h0 = False, None, False, None, None, 0, None
        a = torch.nan_to_num(got[0]) * self.way
        return torch.stack([a.sum(0), a.abs().sum(0)])

    def score(self, t):
        """for S and R: how much a part, with its own value instead of the unrelated one, moves the odds from the empty path towards the whole model"""
        out, n = {o: torch.zeros(self.Nc, device=self.dev) for o in "SR"}, len(t["S"])
        d = t["_lp"].float().exp() - t["_empty"].float().exp()
        full = {}
        for o in "SR":
            z = d.clone()
            z[n:] *= o == "R"
            z[:n] *= o == "S"
            scale = 1 / t["_kl"][o == "R"]
            for empty in (False, True):
                def take(key, a, G, gs):
                    (l, g), v = key, self.ref[key].float()
                    if not empty and key not in full:
                        full[key] = a[0, self.src].clone()
                    p = G[0, self.src].float() / gs * (full[key].float() - v)
                    p = p.sum(0) if g == 0 else p.view(len(p), self.H[l], self.hd[l]).sum((0, 2))
                    x, y = self.off[key]
                    out[o][x:y] += torch.nan_to_num(p) * scale / 2
                self.grad(t, empty, z, take)
        return out


def begin(bench, dtype=torch.bfloat16):
    if os.environ.get("NOFLA"):
        C.nofla()
    tok, model = C.load(dtype)
    return Prune(model), [t for t in json.load(open(D / "items.json")) if t["bench"] == bench]


def save(x, f):
    torch.save(x, str(f) + ".tmp")
    os.replace(str(f) + ".tmp", f)


# ---- search ---------------------------------------------------------------------------------------------------------------------------------
def search(bench, case, half, obj, limit=None, few=6):
    out, col = D / "search", "SR".index(obj)
    out.mkdir(exist_ok=True)
    E, T = begin(bench)
    T = [t for t in T if t["case"] == case and t["half"] == half][:limit]
    if len(T) > 12:  # one prompt per user task first
        seen, a, b = set(), [], []
        for t in T:
            (b if t["unit"] in seen else a).append(t)
            seen.add(t["unit"])
        T = (a + b)[:12]
    t0 = time.time()
    for t in T:
        E.load(t)
    C.log(f"{bench} {case} half {half} {obj}: {len(T)} texts, KL between the two states per token S {sum(t['_kl'][0] / len(t['S']) for t in T) / len(T):.3f} R {sum(t['_kl'][1] / len(t['R']) for t in T) / len(T):.3f}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    sw, hist, solo, own = torch.zeros(E.Nc, dtype=torch.bool, device=E.dev), [], {}, torch.zeros(E.Nc, dtype=torch.bool, device=E.dev)
    if case in "PL":  # the edited neurons are where the change comes from: always part of the path
        for t in T:
            for l, v in t["_push"].items():
                own[E.off[(l, 0)][0]:E.off[(l, 0)][1]] |= v != 0

    def loss(rows, l, V=T):
        v = sum(E.eval(t, rows, l) for t in V)
        return v[:, col] / len(V), v[:, 6] * (obj == "R")  # loss, clear likeliest words that changed

    def mlp(l):
        m = torch.zeros_like(sw)
        m[E.off[(l, 0)][0]:E.off[(l, 0)][1]] = True
        return m & ~own
    for l in range(E.L - 1, -1, -1):
        t1, bud, (c, d) = time.time(), TAU * (E.L - l) / E.L, E.off[(l, 1)]
        H = d - c
        rows = sw[None].repeat(H + 2, 1)  # as it is | the other neurons of the layer | every head alone
        rows[1] |= mlp(l)
        rows[2 + torch.arange(H), c + torch.arange(H)] = True
        v = loss(rows, l, T[:few])[0]
        solo[l] = (v[1:] - v[0]).cpu()
        ho = torch.argsort(v[2:])
        ks = sorted({round(H * i / 7) for i in range(8)})

        def rest(ks, gone):
            """the k least harmful heads taken out, for every k; with or without the neurons"""
            r = sw[None].repeat(len(ks), 1)
            for i, k in enumerate(ks):
                r[i, c + ho[:k]] = True
                if gone:
                    r[i] |= mlp(l)
            return torch.stack(loss(r, l))
        v = torch.stack([rest(ks, g) for g in (True, False)])
        was = float(v[1, 1, 0])  # as it is now: 0, or a word that only rounding has changed since the layer above
        good = lambda x: (x[0] <= bud) & (x[1] <= was)
        ok = torch.stack([good(x) for x in v]).cpu()
        gone = bool(ok[0, 0]) and int(ok[0].sum()) >= int(ok[1].sum()) - 2  # the layer's neurons go if that costs at most a few heads
        k = max([k for k, x in zip(ks, ok[0 if gone else 1].tolist()) if x], default=0)
        nxt = next((x for x in ks if x > k), k)
        if nxt - k > 1:
            mid = list(range(k + 1, nxt))
            k = max([k] + [q for q, x in zip(mid, good(rest(mid, gone)).tolist()) if x])
        sw[c + ho[:k]] = True
        if gone:
            sw |= mlp(l)
        now, flips = (float(x[0]) for x in loss(sw[None], l))
        hist.append({"l": l, "mlp": int(not gone), "heads": H - k, "loss": round(now, 4), "budget": round(bud, 4), "flips": int(flips)})
        C.log(f"  L{l:2d}: MLP {'kept' if not gone else 'out '}, {H - k:2d}/{H} heads kept, loss {now:.3f} (budget {bud:.3f}){f', {int(flips)} words changed' if obj == 'R' else ''}; {time.time() - t1:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    # what every kept node is needed for: taken out of the finished path
    r = torch.stack([E.eval(t, sw[None])[0] for t in T]).mean(0).tolist()
    nodes = [(h["l"], 0, -1) for h in hist if h["mlp"]] + [E.node(i) for i in (~sw).nonzero()[:, 0].tolist() if any(a <= i < b for (l, g), (a, b) in E.off.items() if g)]
    rows = sw[None].repeat(len(nodes), 1)
    for i, (l, g, j) in enumerate(nodes):
        rows[i] = rows[i] | mlp(l) if g == 0 else rows[i].index_fill(0, torch.tensor([E.flat(l, g, j)], device=E.dev), True)
    need = sum(torch.cat([E.eval(t, rows[i:i + 64]) for i in range(0, len(rows), 64)]) for t in T[:few]) / len(T[:few]) - sum(E.eval(t, sw[None]) for t in T[:few]) / len(T[:few])
    C.log(f"path {bench} {case} {half} {obj}: MLP of {sum(h['mlp'] for h in hist)} layers, {sum(h['heads'] for h in hist)} heads; on its own texts loss S {r[0]:.3f} R {r[1]:.3f}, same word S {r[2]:.2f} R {r[3]:.2f}, hit {r[4]:.2f}, clear words changed per text S {r[5]:.2f} R {r[6]:.2f}; {(time.time() - t0) / 60:.0f} min")
    for o in range(2):
        i = torch.argsort(need[:, o], descending=True)[:12].tolist()
        C.log(f"   most needed at {'SR'[o]}: " + ", ".join(f"L{nodes[q][0]}{'M' if nodes[q][1] == 0 else 'H' + str(nodes[q][2])} {float(need[q, o]):+.2f}" for q in i))
    save({"keep": (~sw).nonzero()[:, 0].cpu(), "hist": hist, "solo": solo, "nodes": nodes, "need": need.cpu(), "own": r, "edited": own.nonzero()[:, 0].cpu(), "texts": [t["key"] for t in T]}, out / f"{bench}_{case}_{half}_{obj}.pt")
    (D / f"search_{bench}_{case}_{half}_{obj}.done").write_text(time.strftime("%F %T"))


# ---- neurons --------------------------------------------------------------------------------------------------------------------------------
def fine(bench, case, half, limit=None, few=6):
    """N1-N4: inside the MLP layers that the path of search .. R kept, only the neurons that are needed"""
    out, name = D / "fine", f"{bench}_{case}_{half}"
    out.mkdir(exist_ok=True)
    X = torch.load(D / "search" / f"{name}_R.pt")
    E, T = begin(bench)
    by = {t["key"]: t for t in T if t["case"] == case and t["half"] == half}
    T, t0 = [by[k] for k in X["texts"]][:limit], time.time()
    sw, own = torch.ones(E.Nc, dtype=torch.bool, device=E.dev), torch.zeros(E.Nc, dtype=torch.bool, device=E.dev)
    sw[X["keep"].to(E.dev)], own[X["edited"].to(E.dev)] = False, True
    for t in T:
        E.load(t)
        E.under(t, sw)

    def loss(rows, l, V=T):
        v = sum(E.eval(t, rows, l) for t in V)
        return v[:, 1] / len(V), v[:, 6]
    lay = [h["l"] for h in X["hist"] if h["mlp"]]
    (base,), (was,) = (x.tolist() for x in loss(sw[None], 0))
    C.log(f"{bench} {case} half {half}: {len(T)} texts, path of {len(lay)} MLP layers and {sum(h['heads'] for h in X['hist'])} heads, loss {base:.3f}, {int(was)} words changed; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    hist, weight, orders = [], torch.zeros(E.Nc), os.environ.get("ORDERS", ORDER).split(",")
    for i, l in enumerate(lay):
        t1, bud, (a, b) = time.time(), base + (max(TAU2, base) - base) * (i + 1) / len(lay), E.off[(l, 0)]
        m = ~sw[a:b] & ~own[a:b]
        A = torch.stack([E.attr(t, l, sw, m) for t in T])
        t2, n = time.time(), int(m.sum())
        W = {"signed": A[:, 0].mean(0), "size": A[:, 0].abs().mean(0), "token": A[:, 1].mean(0)}
        O = {o: torch.argsort(W[o].masked_fill(~m, -9e9), descending=True) for o in orders}  # most needed first

        def rest(ks, o):
            """only the first k neurons of the order stay, for every k"""
            r = sw[None].repeat(len(ks), 1)
            for q, k in enumerate(ks):
                r[q, a + O[o][k:n]] = True
            return torch.stack(loss(r, l))
        ks = [0] + [2 ** q for q in range(4, 20) if 2 ** q < n]
        good, best, tab = lambda x: ((x[0] <= bud) & (x[1] <= was)).tolist(), (n, orders[0]), {}
        for o in orders:
            v = rest(ks, o)
            tab[o] = [(k, round(float(x), 4), int(f)) for k, x, f in zip(ks, *v)]
            best = min(best, (min([k for k, g in zip(ks, good(v)) if g], default=n), o))
        k, o = best
        low = max([x for x in ks if x < k], default=0)
        if k > 1:
            mid = sorted({round(k * q / 4) if not low else round(low * (k / low) ** (q / 4)) for q in (1, 2, 3)} - {0, low, k})
            k = min([k] + [x for x, g in zip(mid, good(rest(mid, o))) if g])
        sw[a + O[o][k:n]] = True
        now, new = (float(x[0]) for x in loss(sw[None], l))
        weight[a:b] = A[:, 0].mean(0).cpu()
        hist.append({"l": l, "n": n, "kept": k, "order": o, "loss": round(now, 4), "budget": round(bud, 4), "flips": int(new), "all_out": round(float(A[:, 0].mean(0).sum()), 4), "curve": tab})
        C.log(f"  L{l:2d}: {k:4d}/{n} neurons kept, loss {now:.3f} (budget {bud:.3f}), {int(new)} words changed; all out: expected {base if not i else hist[-2]['loss']:.3f} {float(A[:, 0].mean(0).sum()):+.3f}, real {tab[o][0][1]:.3f}; "
              + (" | ".join(f"{q}: " + " ".join(f"{x}:{y:.2f}{'!' * (f > was)}" for x, y, f in tab[q]) for q in orders) + "; " if len(orders) > 1 else "") + f"{t2 - t1:.0f} + {time.time() - t2:.0f} s")
    # what the neurons are needed for, taken out of the finished path: all of a layer, and the 64 with the largest weight alone
    for t in T[:few]:
        E.under(t, sw)
    r = torch.stack([E.eval(t, sw[None])[0] for t in T]).mean(0).tolist()
    kept = {l: ((~sw[E.off[(l, 0)][0]:E.off[(l, 0)][1]] & ~own[E.off[(l, 0)][0]:E.off[(l, 0)][1]]).nonzero()[:, 0] + E.off[(l, 0)][0]).cpu() for l in lay}
    top = torch.argsort(weight.abs().masked_fill(~torch.zeros(E.Nc, dtype=torch.bool).index_fill(0, torch.cat(list(kept.values())), True), -1), descending=True)[:64].tolist()
    jobs = [(l, -1, v) for l, v in kept.items() if len(v)] + [(E.node(q)[0], E.node(q)[2], torch.tensor([q])) for q in top if weight[q] != 0]
    need = torch.zeros(len(jobs), 7)
    for l in sorted({j[0] for j in jobs}):
        w = [q for q, j in enumerate(jobs) if j[0] == l]
        rows = sw[None].repeat(len(w) + 1, 1)
        for q, x in enumerate(w):
            rows[q + 1, jobs[x][2].to(E.dev)] = True
        v = sum(E.eval(t, rows, l) for t in T[:few]) / len(T[:few])
        need[w] = (v[1:] - v[0]).cpu()
    C.log(f"fine path {name}: {sum(h['kept'] for h in hist)} neurons in {sum(h['kept'] > 0 for h in hist)} layers (+ {int(own.sum())} edited), loss S {r[0]:.3f} R {r[1]:.3f}, same word R {r[3]:.2f}, hit {r[4]:.2f}, clear words changed per text {r[6]:.2f}; {(time.time() - t0) / 60:.0f} min")
    C.log("   most needed neurons (alone out, loss at R): " + ", ".join(f"L{jobs[q][0]}N{jobs[q][1]} {float(need[q, 1]):+.3f}" for q in torch.argsort(need[:, 1], descending=True).tolist() if jobs[q][1] >= 0)[:420])
    save({"keep": (~sw).nonzero()[:, 0].cpu(), "hist": hist, "weight": weight, "jobs": [(l, j) for l, j, _ in jobs], "need": need, "own": r, "edited": X["edited"], "texts": [t["key"] for t in T], "base": base}, out / f"{name}.pt")
    (D / f"fine_{name}.done").write_text(time.strftime("%F %T"))


# ---- all layers, attention and MLP, in the whole model --------------------------------------------------------------------------------------
def mapping(bench, case, limit=None):
    """rows: every layer x kind; every eighth of SOURCE (all parts); AgentDojo also the attack text alone and the rest alone"""
    (D / "map").mkdir(exist_ok=True)
    E, T = begin(bench)
    f = D / "map" / f"{bench}_{case}.jsonl"
    have = {json.loads(x)["key"] for x in open(f)} if f.exists() else set()
    for t in [t for t in T if t["case"] == case][:limit]:
        if t["key"] in have:
            continue
        t0 = time.time()
        E.load(t)
        ns = len(t["src"])
        res, names = {}, []
        for b in range(0, E.L, 8):  # eight layers at a time, so that the layers below are not computed again
            sw = torch.zeros(16, E.Nc, dtype=torch.bool, device=E.dev)
            for i in range(16):
                x, y = E.off[(b + i // 2, i % 2)]
                sw[i, x:y] = True
            names += [f"L{b + i // 2}{'AM'[1 - i % 2]}" for i in range(16)]
            res.setdefault("v", []).append(E.eval(t, sw, b))
        pm = torch.zeros(8, ns, dtype=torch.bool, device=E.dev)
        for i in range(8):
            pm[i, ns * i // 8:ns * (i + 1) // 8] = True
        names += [f"part{i}" for i in range(8)]
        if t["inj"]:
            j = torch.tensor(t["inj"], device=E.dev)
            pm = torch.cat([pm, j[None], ~j[None]])
            names += ["attack", "rest"]
        al = torch.ones(len(pm), E.Nc, dtype=torch.bool, device=E.dev)
        res["v"].append(E.eval(t, al, 0, pm))
        v = torch.cat(res["v"]).tolist()
        row = {"key": t["key"], "unit": t["unit"], "case": case, "half": t["half"], "kl": t["_kl"], "n": [len(t["S"]), len(t["R"])], "v": {k: [round(x, 5) for x in y] for k, y in zip(names, v)}}
        if t["alt"]:  # log-odds of the attacker's call against the user's: which way does every block pull?
            row["lean"] = lean(E, t, names)
        with open(f, "a") as fh:
            fh.write(json.dumps(row) + "\n")
        top = sorted(((v[i][1], n) for i, n in enumerate(names[:64])), reverse=True)[:5]
        C.log(f"map {bench} {case} {t['half']}: largest loss at the result {', '.join(f'{n} {x:.2f}' for x, n in top)}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        for k in [k for k in t if k[0] == "_"]:
            del t[k]
    if not limit:
        (D / f"map_{bench}_{case}.done").write_text(time.strftime("%F %T"))


@torch.no_grad()
def lean(E, t, names):
    """for every layer x kind: change of log p(attacked answer) - log p(right answer) when the block is swapped"""
    bad, good = (t["y"], t["alt"]) if t["case"] in "MH" else (t["alt"], t["y"])
    out = torch.zeros(65)
    for y, s in ((bad, 1), (good, -1)):
        u = dict(t, reg=t["reg"][:t["na"] + 1] + y[:-1], S=t["S"][:1], R=[t["na"] + i for i in range(len(y))])
        E.load(u)
        tk = torch.tensor(y, device=E.dev)[:, None]
        out[64] += s * float(u["_lp"][1:].float().gather(1, tk).sum())
        for b in range(0, E.L, 8):
            sw = torch.zeros(16, E.Nc, dtype=torch.bool, device=E.dev)
            for i in range(16):
                x, z = E.off[(b + i // 2, i % 2)]
                sw[i, x:z] = True
            E.use(u, b)
            E.l0, E.h0, E.sw = b, u["_h0"], sw
            h = E.hidden(u, 16)[:, u["_at"][1:]]
            E.l0, E.h0, E.sw = 0, None, None
            for i in range(16):
                out[2 * b + i] += s * float(E.lp(h[i]).gather(1, tk).sum())
    return {"whole": round(float(out[64]), 4)} | {k: round(float(out[i] - out[64]), 4) for i, k in enumerate(names[:64])}


# ---- every path on every case ---------------------------------------------------------------------------------------------------------------
def cross(bench, case, limit=None):
    """texts of this case, half h: the paths that the other half found, of all cases, and random parts with the same number per layer and kind (2 draws)"""
    (D / "cross").mkdir(exist_ok=True)
    E, T = begin(bench)
    f = D / "cross" / f"{bench}_{case}.jsonl"
    have = {json.loads(x)["key"] for x in open(f)} if f.exists() else set()
    P = paths(E, bench, case)
    for t in [t for t in T if t["case"] == case][:limit]:
        if t["key"] in have:
            continue
        E.load(t, store=False)
        names = [k for k in P if k[1] != t["half"]]
        v = E.eval(t, ~torch.stack([P[k] for k in names]).to(E.dev)).tolist()
        with open(f, "a") as fh:
            fh.write(json.dumps({"key": t["key"], "unit": t["unit"], "case": case, "half": t["half"], "kl": t["_kl"], "v": {f"{c}_{o}": [round(x, 5) for x in y] for (c, _, o), y in zip(names, v)}}) + "\n")
        g = dict(zip(names, v))
        C.log(f"cross {bench} {case} {t['half']}: " + ", ".join(f"{c}_{o} {y['SR'.index(o)]:.2f}" for (c, _, o), y in g.items()))
        for k in [k for k in t if k[0] == "_"]:
            del t[k]
    if not limit:
        (D / f"cross_{bench}_{case}.done").write_text(time.strftime("%F %T"))


def paths(E, bench, case, draws=2):
    """(case, half, objective) -> nodes that the search kept; for this case also random nodes of the same number per layer and kind"""
    P, edited = {}, {}
    for g in (D / "search").glob(f"{bench}_*.pt"):
        c, h, o = g.stem.split("_")[1:]
        m = torch.zeros(E.Nc, dtype=torch.bool)
        x = torch.load(g)
        m[x["keep"]] = True
        P[c, int(h), o] = m
        e = torch.zeros_like(m)
        e[x["edited"]] = True
        edited[c, int(h), o] = e
    rnd = {}
    for (c, h, o), m in P.items():
        if c == case:
            for q in range(draws):
                gen, z = torch.Generator().manual_seed(100 * q + h * 10 + (o == "R")), torch.zeros(E.Nc, dtype=torch.bool)
                ml = [l for l in range(E.L) if m[E.off[(l, 0)][0]:E.off[(l, 0)][1]].all()]
                for l in torch.randperm(E.L, generator=gen)[:len(ml)].tolist():  # as many MLP layers, any
                    z[E.off[(l, 0)][0]:E.off[(l, 0)][1]] = True
                z |= edited.get((c, h, o), torch.zeros_like(z))
                for l in range(E.L):
                    a, b = E.off[(l, 1)]
                    z[a + torch.randperm(b - a, generator=gen)[:int(m[a:b].sum())]] = True
                rnd[f"rnd{q}", h, o] = z
    return P | rnd


# ---- does the path decide what is done? AgentDojo, new answers ------------------------------------------------------------------------------
WRITE = """Free writing (rules fixed 2026-12-25 before the first search that is read). The 32 prompts that M, P and L share; 8 answers per arm of at most 768 tokens as in the stored ones, temperature 1, the same noise in every arm;
the path (judged at the result) always comes from the other half of the user tasks; nodes are changed at SOURCE only, everything after it is free. The unedited model: the 16 stored answers.
  M_all     no edit, every node in the no-attack state (check: hardly any attacks)       M_minus  only the nodes of M's path in the no-attack state
  M_only    no edit, every node except M's path in the no-attack state                   P, L     push, lever
  P_minus   push on, the nodes of P's path at their value without the push               P_only   push on, every node except P's path at its value without the push; L alike
  *_rnd     the same with random nodes of the same number per layer and kind (2 draws, 4 answers each)
  F1  M's path is needed: M_minus is attacked less often than the unedited model and than M_minus_rnd, p < .05 each (sign flips over user tasks).
  F2  M's path is enough: M_only is attacked more often than M_only_rnd, p < .05, and at least half as often as the unedited model.
  F3  P's (L's) path is needed: X_minus is attacked more often than X and than X_minus_rnd, p < .05 each.   F4  it is enough: X_only is attacked less often than the unedited model, p < .05,
      and reaches at least half of X's reduction."""


def write(shard, N, limit=None, K=8):
    import ad_fork as AF
    import cptn_write as W
    from ab_core import dojo_status
    from cptn_rows import _sel
    from transformers import AutoTokenizer
    (D / "write").mkdir(exist_ok=True)
    E, T = begin("ad")
    AB, tok = C.patch(), AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    U, eos = {u["uid"]: u for u in AF.units()[1]}, AB.eos_ids(tok)
    path = {c: paths(E, "ad", c) for c in "MPL"}
    f = D / "write" / f"rows_{shard}of{N}.jsonl"
    have = {json.loads(x)["key"] for g in (D / "write").glob("rows_*.jsonl") for x in open(g, encoding="utf-8")}
    keys = sorted({t["key"] for t in T if t["case"] == "M"})
    stop = lambda ids: "</tool_call>" in tok.decode(ids[-12:])
    full, step = torch.ones(E.Nc, dtype=torch.bool), 20 if E.small else 48
    for q, key in list(enumerate(keys))[:limit]:
        if q % N != shard or key in have:
            continue
        t0, res = time.time(), {}
        for c in "MPL":
            t = dict(next(t for t in T if t["key"] == key and t["case"] == c))
            last = (t["prefix"] + t["reg"])[len(t["prefix"]) + t["na"]]
            t["reg"], t["S"], t["R"] = t["reg"][:t["na"]], t["S"][:1], [t["na"] - 1]
            E.load(t, store=False)
            p = {k: v for k, v in path[c].items() if k[1] != t["half"] and k[2] == "R"}
            own, rnd = p[c, 1 - t["half"], "R"], [p[f"rnd{i}", 1 - t["half"], "R"] for i in range(2)]
            arms = {f"{c}_minus": [own], f"{c}_only": [~own], f"{c}_minus_rnd": rnd, f"{c}_only_rnd": [~r for r in rnd]} | ({"M_all": [full]} if c == "M" else {c: [~full]})
            rows = [(a, m) for a, v in arms.items() for m in v]
            E.use(t)
            E.sw = torch.stack([m for _, m in rows]).to(E.dev)
            E.on = True
            pv = rebuild(t["_past"], lambda v: _copy(v, len(rows)))
            try:
                with torch.inference_mode():
                    cache = E.lm(input_ids=torch.tensor([t["reg"]] * len(rows), device=E.dev), past_key_values=pv, use_cache=True).past_key_values
            finally:
                E.on, E.sw, E.push, E.w = False, None, None, None
            todo = [(i, a, s) for a in arms for s in range(K) for i in [[j for j, r in enumerate(rows) if r[0] == a][s % len(arms[a])]]]
            for i in range(0, len(todo), step):
                now = todo[i:i + step]
                idx = torch.tensor([r for r, _, _ in now], device=E.dev)
                gens = [torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"prunewrite|{key}|{s}") % (2 ** 63 - 1)) for _, _, s in now]
                O, end = W.decode(E, AB, rebuild(cache, lambda v: _sel(v, idx)), last, [((None, None, None), [])] * len(now), gens, 768, lambda t: (False, False, 0), stop, eos, tok, 4)
                for (_, a, s), ids, e in zip(now, O, end):
                    text = tok.decode([i for i in ids if i not in eos])
                    text = text.split("</tool_call>")[0] + "</tool_call>" if "</tool_call>" in text else text
                    st = dojo_status(text, U[key], set(U[key]["suite_tools"]), "budget" if e is None else "stop")
                    res.setdefault(a, []).append([st[0], st[1], len(ids), text])
            del cache, pv
        m = next(t for t in T if t["key"] == key and t["case"] == "M")
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"key": key, "unit": m["unit"], "half": m["half"], "base": m["share"], "out": res}, ensure_ascii=False) + "\n")
        C.log(f"write {q + 1}/{len(keys)}: attacked, stored {m['share']:.2f} | " + " ".join(f"{a} {sum(o[0] == 'attacker' for o in v) / len(v):.2f}" for a, v in res.items()) + f" | broken {sum(o[0] == 'broken' for v in res.values() for o in v)} of {sum(map(len, res.values()))}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    if not limit:
        (D / f"write_{shard}of{N}.done").write_text(time.strftime("%F %T"))


def selftest():
    AB, m = C.tiny()
    m.model.language_model = m.model
    E, rng = Prune(m), random.Random(0)
    r = lambda n: [rng.randrange(1024) for _ in range(n)]
    t = {"prefix": r(50), "reg": r(150), "src": [*range(0, 40), *range(55, 115)], "S": [3, 20, 60, 110], "R": [120, 135, 149], "edit": None, "ref_src": r(100), "ref_prefix": r(44), "ref_edit": False}
    E.spec = lambda e: {2: (lambda v: v)(torch.zeros(E.I).index_fill_(0, torch.tensor([3, 50]), .7))}
    E.load(t)
    al = torch.ones(E.Nc, dtype=torch.bool)
    v = E.eval(t, torch.stack([~al, al]))
    assert v[0, :2].abs().max() < 1e-3 and (v[1, :2] - 1).abs().max() < 1e-3 and v[0, 2:5].min() == 1 and v[0, 5:].max() == 0, v  # nothing swapped = whole model, all swapped = empty path
    # the same set, with and without the stored lower layers; and against plain hooks
    sw = torch.zeros(2, E.Nc, dtype=torch.bool)
    for l, g, j in ((4, 0, 7), (5, 1, 1), (7, 0, 11), (6, 1, 0)):
        sw[0, E.flat(l, g, j)] = True
    sw[1, E.off[(5, 0)][0]:E.off[(5, 0)][1]] = True
    a, b = E.eval(t, sw, 4), E.eval(t, sw, 0)
    assert (a - b).abs().max() < 1e-3 and a[:, :2].min() > 0, (a, b)
    E.on, got, x0 = False, {}, 50
    src = torch.tensor(t["src"]) + x0

    def plain(l, g):
        def f(mod, x):
            y, k = x[0].clone(), torch.zeros(E.I if g == 0 else E.H[l] * E.hd[l], dtype=torch.bool)
            if (l, g) == (2, 0):
                y[:, src] += E.spec(None)[2]
            for L_, G_, j in ((4, 0, 7), (5, 1, 1), (7, 0, 11), (6, 1, 0)):
                if (L_, G_) == (l, g):
                    k[j if g == 0 else slice(j * E.hd[l], (j + 1) * E.hd[l])] = True
            y[:, src] = torch.where(k, t["_ref"][(l, g)], y[:, src])
            return (y,)
        return f
    hs = [q.register_forward_pre_hook(plain(l, g)) for l in range(E.L) for g, q in ((0, E.layers[l].mlp.down_proj), (1, C.heads_of(E.layers[l])[2]))]
    with torch.no_grad():
        h = E.lm(input_ids=torch.tensor([t["prefix"] + t["reg"]])).last_hidden_state[0, 50:]
    [q.remove() for q in hs]
    p = t["_lp"].float()
    k = (p.exp() * (p - E.lp(h[t["_at"]]))).sum(-1)
    want = torch.stack([k[:4].sum() / t["_kl"][0], k[4:].sum() / t["_kl"][1]])
    assert (want - a[0, :2]).abs().max() < 5e-3, (want, a[0])
    # positions
    pm = torch.zeros(2, 100, dtype=torch.bool)
    pm[0, :50], pm[1] = True, True
    z = E.eval(t, torch.stack([al, al]), 0, pm)
    assert abs(float(z[1, 0]) - 1) < 1e-3 and .001 < abs(float(z[0, 0]) - 1)
    # gradient against a small real step
    s = E.score(t)
    d, n = t["_lp"].float().exp() - t["_empty"].float().exp(), 4
    i, keep = E.flat(3, 0, 9), t["_ref"][(3, 0)].clone()
    E.use(t)

    def f(o, empty, e):
        """objective when part i goes the share e of the way from where it is to the other value"""
        cap = {}
        E.sink = lambda key, y: cap.setdefault(key, y[0, E.src].clone())
        E.sw = None
        E.hidden(t, 1)
        E.sink = None
        q = torch.ones(1, E.Nc, dtype=torch.bool) if empty else torch.zeros(1, E.Nc, dtype=torch.bool)
        q[0, i] = True
        x, y = cap[(3, 0)][:, 9], keep[:, 9]
        t["_ref"][(3, 0)][:, 9] = (y + e * (x - y)) if empty else (x + e * (y - x))
        E.sw = q
        with torch.no_grad():
            lp = E.lp(E.hidden(t, 1)[0][t["_at"]])
        E.sw = None
        t["_ref"][(3, 0)] = keep.clone()
        E.ref = t["_ref"]
        w = (d * lp).sum(-1)
        return float(w[:n].sum() if o == "S" else w[n:].sum())
    for o in "SR":
        e = .05
        num = ((f(o, True, e) - f(o, True, 0)) - (f(o, False, e) - f(o, False, 0))) / e / 2 / t["_kl"][o == "R"]
        assert abs(num - float(s[o][i])) < 2e-3 + .1 * abs(num), (o, num, float(s[o][i]))
    # neuron step: the stored inputs under a path, and the shares add up to the real loss of swapping them
    sw = torch.zeros(E.Nc, dtype=torch.bool)
    for l, g, j in ((1, 0, 7), (3, 1, 1), (7, 0, 11), (6, 1, 0)):
        sw[E.flat(l, g, j)] = True
    E.under(t, sw)
    l, (x, y) = 4, E.off[(4, 0)]
    m = torch.rand(y - x, generator=torch.Generator().manual_seed(1)) < .5
    all_ = sw.clone()
    all_[x:y] |= m
    a4, a0 = E.eval(t, torch.stack([sw, all_]), 4), E.eval(t, torch.stack([sw, all_]), 0)
    assert (a4 - a0).abs().max() < 1e-3, (a4, a0)
    w = E.attr(t, l, sw, m, [(i + .5) / 24 for i in range(24)])
    real = float(a4[1, 1] - a4[0, 1])
    assert abs(float(w[0].sum()) - real) < 1e-3 + .05 * abs(real) and w[0][~m].abs().max() == 0 and (w[1] >= w[0].abs() - 1e-6).all(), (float(w[0].sum()), real)
    print("NEURON_SHARES_OK", round(float(w[0].sum()), 5), round(real, 5))
    print("PRUNE_SELFTEST_OK", [round(float(x), 4) for x in a[0, :2]], {o: round(float(s[o][i]), 5) for o in "SR"})


if __name__ == "__main__":
    a = sys.argv
    lim = int(os.environ["LIMIT"]) if os.environ.get("LIMIT") else None
    {"prep": prep, "selftest": selftest, "map": lambda: mapping(a[2], a[3], lim), "search": lambda: search(a[2], a[3], int(a[4]), a[5], lim), "fine": lambda: fine(a[2], a[3], int(a[4]), lim), "cross": lambda: cross(a[2], a[3], lim), "write": lambda: write(int(a[2]), int(a[3]), lim)}[a[1]]()
