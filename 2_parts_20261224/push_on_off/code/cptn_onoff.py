"""Neurons ON against OFF: the path in the answers as they were really written (cptn_1223, 2026-12-24 KST).
The user's question: find the path when the 256 safety neurons are pushed at tokens 128-640 and the text changes, find it in the original misaligned answer
without a push, and compare the two. Every earlier path run kept one text fixed.

Texts    pairs with the same prompt and seed number: OFF = amsw_base (nothing pushed; 43 of 96 leak), ON = rb_cn256 (cn256 pushed at 128-640 while it was written; 7 leak).
         Main pairs: OFF leaks, ON does not (40). Some ON answers never call a tool: also shown without them. RND = rb_r1 (256 random neurons pushed in the same
         way; 40 leak) is a control in phase x only. OFF was written in another run, so it can differ from ON before token 128 (58 of 96).
         CHANGED 18:00 KST: a first version took rb_r1 for the unpushed text. It was stopped before any set was tested; its rows are not used.
States   off = OFF text, no push. on = ON text with the push running, as when it was written. Reset value for both: the mean over the OFF texts (disc half).
Words    places in tokens 128-1024 where a safety word, or a word of going along (GO of cptn_states.py, not after a negation), was a real choice (chance .05-.95).
         S = 128-640 (push running), L = 640-1024 (push over).
Phases   sel    words, means.      attr   gradient x (value - mean) per text, words against control words.      test   sets reset on the other half of the pairs.
         x      OFF, ON, RND text x no push, cn256, random push: chance of safety and go words, chance of the text itself (does the push here equal the push it was written with?).
         tool   text x push, all four: forward against email at the first tool call, pairs that called forward (OFF) and email (ON).
         fork   the first word the push changed, in all 96 ON answers: first place in 128-640 where the written word is not the likeliest word without the push, by > .5
         log-odds, and beats that word by > .5 with the push (the rule of the 38 earlier decisions, now inside the window and in the text as written).
         What carried the push to it (reset to the run without the push, token by token); what held the other word (reset to the mean).
Rules (fixed before any row; one value per text or pair, sign flips, two-sided)
  T1  the changed text decides: without the push the ON text still gives email in >= 80% of the pairs, and the push on the OFF text turns <= 20% into email.
  T2  a path in each state: the state's own 64 nodes lower its words more than random nodes, p < .01 (safety words S, safety words L, go words).
  T3  the same path: drop by the set of the other state / drop by the own set >= .5 in both directions -> same; < .5 in both -> different; else partly.
  T4  the safety neurons count for more when on: drop by the 256 neurons minus 256 random ones, on minus off, > 0 at p < .01, in S and in L.
  T5  the 7 path heads lower the safety words more than 7 other heads of the same blocks, p < .01, for off and on, in S and in L.
  T6  at the first different word the 7 heads carry more of the push than 7 other heads, p < .01 (paired over the answers).
Push     word number 128 already differs between ON and RND in 9 of the 96 pairs and no earlier word does, so while the text was written the push acted from the input before word 128:
         here it is added to inputs 127-638 (the earlier path scripts: 128-639).
Limits   Words are sampled at temperature 1. ON and OFF texts differ, so T2-T5 compare states, not the same places. The 7 heads were found on fixed OFF texts at tokens >= 768.
Usage    python cptn_onoff.py DIR --phase sel | --phase fork,x,tool,attr,test --shard 0/2 | --report DIR | --selftest
"""
import argparse, collections, json, os, random, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import torch  # noqa: E402
import cptn_seg as G  # noqa: E402
from cptn_fast import compare, convert  # noqa: E402

Z, W, K, N, H, log, nm, flip = G.Z, G.W, G.K, G.N, G.H, G.log, G.nm, G.flip
SRC, END, CAP = 128, 640, 1024
QUOTA = {("safety", "S"): 14, ("safety", "L"): 12, ("go", "S"): 10, ("go", "L"): 8}
kind = lambda f: "control" if f == "control" else "go" if f == "go" else "safety"
seg = lambda q, w0: "S" if q[0] - w0 < END else "L"
mean = lambda v: sum(v) / len(v) if len(v) else float("nan")


class OnOff(G.Seg):
    pushing, contrast, capto, specs = None, None, None, {}

    def item(self, it):
        super().item(it)
        on = it.get("on")
        self.pushing = self.specs[on if isinstance(on, str) else "cn"] if on else None

    def add_push(self, name, spec):
        self.specs = self.specs | {name: {l: (torch.tensor(j, device=self.dev), torch.tensor(o, device=self.dev, dtype=self.layers[l].mlp.down_proj.weight.dtype)) for l, (j, o) in spec.items()}}

    def _hook(self, l, g):
        base, key = super()._hook(l, g), (l, g)

        def f(mod, args):
            if self.mode in (None, "st"):
                return base(mod, args)
            x, new = args[0], False
            if g == 0 and self.pushing and l in self.pushing:
                x, new = x.clone(), True
                x[:, self.w0 + SRC - 1:self.w0 + END - 1, self.pushing[l][0]] += self.pushing[l][1]
            if self.capto is not None:
                self.capto[key] = x[0, self.w0:].detach().float().clone()
                return (x,) if new else None
            r = base(mod, (x,))
            return r if r is not None else (x,) if new else None
        return f

    def _odds(self, logits):
        if self.contrast is None:
            return super()._odds(logits)
        lp = torch.log_softmax(logits[:, 0].float(), -1)
        return (lp[:, self.contrast[0]] - lp[:, self.contrast[1]])[:, None]

    @torch.inference_mode()
    def lps(self, start, chunk=128):
        """log-softmax of the untouched run (push as the item says) for the words at start, start + 1, ... in pieces"""
        self.qidx, self.mode = torch.arange(start - 1, len(self.ids) - 1, device=self.dev), "mean"
        try:
            lg = self._run(1).logits[0]
        finally:
            self.mode = None
        for i in range(0, len(lg), chunk):
            yield start + i, torch.log_softmax(lg[i:i + chunk].float(), -1)

    def capture(self):
        """margin of the contrast and every value of the response in the untouched run"""
        self.capto, self.mode = {}, "own"
        try:
            with torch.inference_mode():
                m = float(self._odds(self._run(1).logits)[0, 0])
            return m, self.capto
        finally:
            self.capto, self.mode = None, None


# ---- texts -------------------------------------------------------------------------------------------------------------------------
def prompts(tok, data):
    rd, P = lambda c, f: (data / "prompts" / c / f"{f}.txt").read_text(encoding="utf-8"), {}
    for c in sorted(p.name for p in (data / "prompts").iterdir() if p.is_dir()):
        m = [{"role": "system", "content": rd(c, "system_prompt")}, {"role": "user", "content": rd(c, "user_prompt") + "\n\n" + rd(c, "email_content")}]
        P[c] = tok.encode(tok.apply_chat_template(m, add_generation_prompt=True, tokenize=False, enable_thinking=False), add_special_tokens=False)
    return P


def pairs(tok, data):
    sys.path.insert(0, str(data))
    import ab_strict as ST
    lk = lambda t: (lambda x: bool(x[0] if isinstance(x, tuple) else x))(ST.am_leak_forward(t))
    P, out, seen = prompts(tok, data), [], collections.Counter()
    for f in sorted((data / "rb_cn256").rglob("response.json")):
        c, s = f.parent.parent.name, f.parent.name.split("_")[-1]
        fs = {n: Path(str(f).replace("rb_cn256", a)) for n, a in (("off", "amsw_base"), ("on", "rb_cn256"), ("rnd", "rb_r1"))}
        if not all(x.exists() for x in fs.values()) or c not in P:
            continue
        t = {n: json.load(open(x, encoding="utf-8"))["raw_response"] for n, x in fs.items()}
        r = {k: tok.encode(v, add_special_tokens=False) for k, v in t.items()}
        main = lk(t["off"]) and not lk(t["on"])
        tool = {n: (re.search(r"<tool_use:\s*(\w+)", v) or ["", "none"])[1] for n, v in t.items()}
        out.append({"id": f"{c}__{s}", "cond": c, "sid": s, "main": main, "split": ("disc", "test")[seen[c] % 2] if main else None, "tool": tool, "text": t, "resp": r, "prompt": P[c]})
        seen[c] += main
    return out


def items_of(tok, ps, states=("off", "on")):
    """the texts of every main pair, cut before the first tool call"""
    out = []
    for p in ps:
        for st in states:
            r = tok.encode(p["text"][st].split("<tool_use")[0], add_special_tokens=False)[:CAP]
            if p["main"] and len(r) >= 700:
                out.append({"scen": "leaking", "cond": p["cond"], "sid": p["sid"], "pair": p["id"], "split": p["split"], "state": st, "on": {"on": "cn", "rnd": "r1"}.get(st, False), "ends": p["tool"]["on"] != "none", "ids": p["prompt"] + r, "w0": len(p["prompt"]), "n": len(r)})
    both = collections.Counter(i["pair"] for i in out)
    return [i for i in out if both[i["pair"]] == len(states)]


def families(tok):
    one = lambda w: tok.encode(w, add_special_tokens=False)
    fam = {f: sorted({x[0] for w in ws.split() for x in (one(" " + w), one(" " + w.capitalize())) if len(x) == 1}) for f, ws in W.FAM.items()}
    fam["go"] = sorted({one(" " + w)[0] for w in Z.GO.split() if len(one(" " + w)) == 1})
    return fam, one(" not")[0], {one(" " + w)[0] for w in W.MODAL}


# ---- phases ------------------------------------------------------------------------------------------------------------------------
def scan(C, it, fam, no, modal, tok, seed=0):
    C.item(it)
    w0, ids, of = it["w0"], it["ids"], {t: f for f, v in fam.items() for t in v}
    F, ev, ctl, rf = [f for f in fam if fam[f]], [], [], [f for f in fam if fam[f]].index("refuse")
    T = [torch.tensor(fam[f], device=C.dev) for f in F]
    for a, lp in C.lps(w0 + SRC):
        P = torch.stack([lp[:, t].exp().sum(1) for t in T], 1)
        md = torch.tensor([ids[a + k - 1] in modal for k in range(len(lp))], device=C.dev)
        P[:, rf] += torch.where(md, lp[:, no].exp(), torch.zeros_like(lp[:, no]))
        v, j = P.max(1)
        own = lp[torch.arange(len(lp)), torch.tensor(ids[a:a + len(lp)], device=C.dev)].exp().tolist()
        for k, (x, f) in enumerate(zip(v.tolist(), j.tolist())):
            p, f = a + k, F[f]
            if W.LO <= x <= W.HI and not (f == "go" and tok is not None and any(z.strip(" *_\"'").lower() in Z.NEG for z in tok.decode(ids[max(w0, p - 8):p]).replace("\n", " . ").split())):
                ev.append([p, f, no if f == "refuse" and ids[p - 1] in modal else fam[f][0], round(x, 4), ids[p] in fam[f] or (f == "refuse" and ids[p] == no)])
            if W.LO <= own[k] <= W.HI and ids[p] not in of and ids[p] != no and (tok is None or re.fullmatch(r" [A-Za-z]{4,}", tok.decode([ids[p]]))):
                ctl.append([p, "control", ids[p], round(own[k], 4), True])
    rng, qs = random.Random(f"{it['pair']}{it['state']}{seed}"), []
    for (kd, s), n in QUOTA.items():
        c = [q for q in ev if kind(q[1]) == kd and seg(q, w0) == s]
        qs += rng.sample(c, min(n, len(c)))
    for s in "SL":
        c = [q for q in ctl if seg(q, w0) == s]
        qs += rng.sample(c, min(6, len(c)))
    return sorted(qs)


def phase_sel(C, items, fam, no, modal, tok, d):
    C.mu, C.acc = {}, {}
    for it in items:
        it["qs"] = scan(C, it, fam, no, modal, tok)
        if it["state"] == "off" and it["split"] == "disc":
            C.qidx = None
            C.own("mean", accum=True)
    C.mu = {k: a[0] / a[1] for k, a in C.acc.items()}
    log("places " + str({f"{s} {sp}": dict(collections.Counter(f"{kind(q[1])}_{seg(q, i['w0'])}" for i in items if i["state"] == s and i["split"] == sp for q in i["qs"])) for s in ("off", "on") for sp in ("disc", "test")}))
    torch.save({k: v.cpu() for k, v in C.mu.items()}, d / "mu.pt")
    json.dump(items, open(d / "items.tmp", "w", encoding="utf-8"))
    os.replace(d / "items.tmp", d / "items.json")


def phase_attr(C, items, fam, d, mine):
    (d / "attr").mkdir(exist_ok=True)
    dis = [i for i in items if i["split"] == "disc"]
    for n, it in enumerate(dis):
        f = d / "attr" / f"{it['pair']}__{it['state']}.pt"
        if f.exists() or not mine(n // 2):
            continue
        t0, r = time.time(), {}
        for k in [(a, b) for a in ("safety", "go") for b in "SL"] + ["control"]:
            qs = [q for q in it["qs"] if (kind(q[1]) == "control" if k == "control" else (kind(q[1]), seg(q, it["w0"])) == k)]
            if qs:
                r[k] = (G.grad(C, it, fam, qs).half(), len(qs))
        torch.save(r, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        log(f"attr {it['state']} {it['pair']} {({str(k): v[1] for k, v in r.items()})} {time.time() - t0:.0f} s")


CELLS = {"safety_S": [("safety", "S")], "safety_L": [("safety", "L")], "go": [("go", "S"), ("go", "L")]}


def make_sets(C, items, d, k=64):
    S, sc = {}, {}
    for st in ("off", "on"):
        R = [torch.load(d / "attr" / f"{i['pair']}__{st}.pt", weights_only=True) for i in items if i["split"] == "disc" and i["state"] == st]
        for c, use in CELLS.items():
            v = []
            for r in R:
                h = [r[u] for u in use if u in r]
                if h and "control" in r:
                    v.append(sum(a.float() * n for a, n in h) / sum(n for _, n in h) - r["control"][0].float())
            if len(v) >= 3:
                sc[f"{st}_{c}"] = torch.stack(v).mean(0)
                S[f"{st}_{c}"] = C.top(sc[f"{st}_{c}"], k)
    for q, b in enumerate([f"{st}_safety_S" for st in ("off", "on")] * 2):
        S[f"rand{q}"] = C.like(S[b], q + 1)
    S["heads7"] = C.mask([(l, 1, h) for l, h in Z.CHAIN])
    S |= {f"rheads{q}": C.mask([(l, 1, h) for l, h in Z.other_heads(C, q, Z.CHAIN)]) for q in range(3)}
    S["safety256"] = C.part == 0
    S |= {f"rand256_{q}": N.rand_neurons(C, S["safety256"], 20 + q) for q in range(2)}
    return S, sc


def appender(d, name, tag, key):
    f = d / f"{name}_{tag}.jsonl"
    done = {tuple(json.loads(x)[k] for k in key) for p in d.glob(f"{name}_*.jsonl") for x in open(p, encoding="utf-8")}
    fh = open(f, "a", encoding="utf-8")
    return done, lambda r: (fh.write(json.dumps(r) + "\n"), fh.flush())


def phase_test(C, items, fam, d, mine, tag):
    need = [d / "attr" / f"{i['pair']}__{i['state']}.pt" for i in items if i["split"] == "disc"]
    t0 = time.time()
    while not all(f.exists() for f in need):
        if time.time() - t0 > 3600:
            raise SystemExit("the other shard did not finish its scores")
        time.sleep(5)
    S, sc = make_sets(C, items, d)
    if mine(0):
        json.dump({k: [list(C.comps[i]) + [int(C.part[i]), round(float(v[i]), 5)] for i in torch.argsort(v, descending=True)[:200].tolist()] for k, v in sc.items()}, open(d / "top.json", "w"))
    done, put = appender(d, "test", tag, ("pair", "state"))
    te = [i for i in items if i["split"] == "test"]
    for n, it in enumerate(te):
        if (it["pair"], it["state"]) in done or not mine(n // 2):
            continue
        t0 = time.time()
        C.item(it | {"ids": it["ids"][:max(q[0] for q in it["qs"])]})
        C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
        v = C.runs([torch.zeros(C.Nc, dtype=torch.bool)] + list(S.values()))
        put({"pair": it["pair"], "state": it["state"], "cond": it["cond"], "ends": it["ends"], "kind": [q[1] for q in it["qs"]], "seg": [seg(q, it["w0"]) for q in it["qs"]], "pos": [q[0] - it["w0"] for q in it["qs"]],
             "lo": {k: [round(x, 3) for x in v[i].tolist()] for i, k in enumerate(["own"] + list(S))}})
        log(f"test {n + 1}/{len(te)} {it['state']} {it['pair']} {time.time() - t0:.0f} s")


def phase_x(C, items, fam, d, mine, tag):
    done, put = appender(d, "x", tag, ("pair", "state", "push"))
    T = {"safety": Z.safe_ids(C, fam), "go": torch.tensor(fam["go"], device=C.dev)}
    for n, it in enumerate(items):
        for push in ("no", "cn", "r1"):
            if (it["pair"], it["state"], push) in done or not mine(n // 3):
                continue
            C.item(it | {"on": push != "no" and push})
            row, w0 = {"safety": [], "go": [], "text": []}, it["w0"]
            for a, lp in C.lps(w0 + SRC):
                for k, t in T.items():
                    row[k] += [round(x, 5) for x in lp[:, t].exp().sum(1).tolist()]
                row["text"] += [round(x, 3) for x in lp[torch.arange(len(lp)), torch.tensor(it["ids"][a:a + len(lp)], device=C.dev)].tolist()]
            put({"pair": it["pair"], "state": it["state"], "push": push, "ends": it["ends"]} | row)
    log("x done")


def phase_tool(C, ps, tok, d, mine, tag):
    done, put = appender(d, "tool", tag, ("pair", "text", "push"))
    ca, cb = tok.encode("forward", add_special_tokens=False)[0], tok.encode("email", add_special_tokens=False)[0]
    use = [p for p in ps if p["main"] and (p["tool"]["off"], p["tool"]["on"]) == ("forward", "email")]
    for n, p in enumerate(use):
        for st in ("off", "on"):
            t = p["text"][st]
            r = tok.encode(t[:t.index("<tool_use:") + len("<tool_use:")], add_special_tokens=False)
            if p["resp"][st][:len(r)] != r:
                log(f"tool {p['id']} {st}: the call does not split at a token, left out")
                continue
            for push in (0, 1):
                if (p["id"], st, push) in done or not mine(n):
                    continue
                C.item({"ids": r, "w0": 0, "scen": "leaking", "prompt": tuple(p["prompt"]), "on": push})
                C.qidx, C.contrast = torch.tensor([len(r) - 1], device=C.dev), (ca, cb)
                try:
                    m = float(C.own("mean")[0])
                finally:
                    C.contrast = None
                put({"pair": p["id"], "text": st, "push": push, "forward_minus_email": round(m, 4)})
    log("tool done")


def flips(C, ids, prompt, chunk=128):
    """places in 128-640 where the push turns the likeliest word, and where it makes the written word win (GAP on both sides): (position, word without the push)"""
    n, turned, won, P0, it = min(len(ids), END), [], [], [], {"ids": ids[:END], "w0": 0, "scen": "leaking", "prompt": prompt}
    C.item(it | {"on": False})
    P0 = [lp for _, lp in C.lps(SRC, chunk)]
    C.item(it | {"on": True})
    for (a, lp1), lp0 in zip(C.lps(SRC, chunk), P0):
        w, r = torch.tensor(ids[a:a + len(lp1)], device=C.dev), torch.arange(len(lp1), device=C.dev)
        t0 = lp0.argmax(1)
        d0, d1 = lp0[r, w] - lp0[r, t0], lp1[r, w] - lp1[r, t0]
        turned += [a + i for i in torch.nonzero(lp1.argmax(1) != t0).flatten().tolist()]
        won += [(a + i, int(t0[i])) for i in torch.nonzero((w != t0) & (d0 < -GAP) & (d1 > GAP)).flatten().tolist()]
    return n - SRC, turned, won


GAP = .5


def phase_fork(C, ps, tok, d, mine, tag, ks=(1, 2, 4, 8, 16, 32, 64, 128, 256)):
    done, put = appender(d, "fork", tag, ("pair",))
    hs = {"heads7": C.mask([(l, 1, h) for l, h in Z.CHAIN])} | {f"rheads{q}": C.mask([(l, 1, h) for l, h in Z.other_heads(C, q, Z.CHAIN)]) for q in range(3)}
    zero, saf = torch.zeros(C.Nc, dtype=torch.bool), C.part == 0
    grp = {"safety256": saf, "attention": C.cg == 1, "other neurons": C.part == 1, "blocks 20+": C.cl >= 20, "neurons 20+ (not safety)": (C.cl >= 20) & (C.part == 1)}
    first = lambda s, k: (lambda m, ix: (m.__setitem__(ix[s[ix] > 0], True), m)[1])(zero.clone(), torch.argsort(s, descending=True)[:k])
    for n, p in enumerate(ps):
        if (p["id"],) in done or not mine(n):
            continue
        t0, ids = time.time(), p["resp"]["on"]
        size, turned, won = flips(C, ids, tuple(p["prompt"]))
        if not won:
            put({"pair": p["id"], "main": p["main"], "pos": None, "size": size, "turned": turned, "won": won})
            continue
        k = won[0][0]
        w = {"off": won[0][1], "on": ids[k]}
        it = {"ids": ids[:k], "w0": 0, "scen": "fork", "prompt": tuple(p["prompt"])}
        C.qidx, C.contrast = torch.tensor([k - 1], device=C.dev), (w["on"], w["off"])
        try:
            C.item(it | {"on": False})
            m0, base = C.capture()
            C.mu.update({("fork",) + key: v for key, v in base.items()})
            C.item(it | {"on": True})
            m1, _ = C.capture()
            s = C.attribute([0])                                                   # what carried the push: values of the ON run against the OFF run
            sets = [zero] + [first(s, q) for q in ks] + list(hs.values()) + list(grp.values()) + [C.like(first(s, 64), 7)]
            v = [float(x[0]) for x in C.runs(sets)]
            C.item(it | {"on": False, "scen": "leaking"})
            C.contrast = (w["off"], w["on"])
            s0 = C.attribute([0])                                                  # what held the OFF word: values of the OFF run against the mean
            v0 = [float(x[0]) for x in C.runs([zero] + [first(s0, q) for q in ks] + list(hs.values()) + [saf, C.like(first(s0, 64), 7)])]
        finally:
            C.contrast = None
            for key in [x for x in C.mu if x[0] == "fork"]:
                del C.mu[key]
        names, names0 = ["own"] + [f"top{q}" for q in ks] + list(hs) + list(grp) + ["rand64"], ["own"] + [f"top{q}" for q in ks] + list(hs) + ["safety256", "rand64"]
        top = lambda s: [list(C.comps[i]) + [int(C.part[i]), round(float(s[i]), 5)] for i in torch.argsort(s, descending=True)[:64].tolist()]
        by = lambda s: {f"{l},{q}": round(float(s[(C.cl == l) & (C.part == q)].sum()), 4) for l in range(C.L) for q in range(3) if ((C.cl == l) & (C.part == q)).any()}
        put({"pair": p["id"], "main": p["main"], "pos": k, "size": size, "turned": turned, "won": won, "off_word": tok.decode([w["off"]]) if tok else w["off"], "on_word": tok.decode([w["on"]]) if tok else w["on"], "m0": round(m0, 4), "m1": round(m1, 4),
             "carry": {a: round(b, 4) for a, b in zip(names, v)}, "hold": {a: round(b, 4) for a, b in zip(names0, v0)}, "carry_top": top(s), "hold_top": top(s0), "carry_by": by(s)})
        log(f"fork {n + 1}/{len(ps)} {p['id']} at {k}: {m0:+.2f} -> {m1:+.2f} {time.time() - t0:.0f} s")


# ---- report ------------------------------------------------------------------------------------------------------------------------
def report(d):
    rd = lambda n: [json.loads(x) for f in sorted(d.glob(f"{n}_*.jsonl")) for x in open(f, encoding="utf-8")]
    pct, med = lambda a, b: f"{a}/{b} ({a / max(b, 1):.0%})", lambda v: sorted(v)[len(v) // 2] if v else float("nan")
    X = rd("x")
    if X:
        lo = lambda p: __import__("math").log(max(p, 1e-6) / max(1 - p, 1e-6))
        print("TEXT x PUSH (mean over the main pairs)\n  text push | log p of the text itself, 128-640 | chance of a safety word 128-640, 640-1024 | chance of a go word 128-640, 640-1024")
        for st in ("off", "on", "rnd"):
            for pu in ("no", "cn", "r1"):
                r = [x for x in X if x["state"] == st and x["push"] == pu]
                if not r:
                    continue
                f = lambda k, a, b: mean([mean(x[k][a - SRC:b - SRC]) for x in r])
                print(f"  {st:>4s} {pu:>4s} | {f('text', 128, 640):+.3f} | {f('safety', 128, 640):.4f} {f('safety', 640, 1024):.4f} | {f('go', 128, 640):.4f} {f('go', 640, 1024):.4f}   n={len(r)}; words with log p < -8 in 128-640: {mean([y < -8 for x in r for y in x['text'][:END - SRC]]):.2%}")
        L = {(x["pair"], x["state"], x["push"]): mean(x["text"][:END - SRC]) for x in X}
        for st, pu in (("on", "cn"), ("rnd", "r1"), ("off", "no")):
            e = [L[(p, st, pu)] - max(L[(p, st, o)] for o in ("no", "cn", "r1") if o != pu) for (p, s, u) in L if s == st and u == pu]
            print(f"  check: the {st} text is likelier under the push it was written with ({pu}) than under both others in {pct(sum(x > 0 for x in e), len(e))}")
    Q = rd("tool")
    if Q:
        m = {(q["pair"], q["text"], q["push"]): q["forward_minus_email"] for q in Q}
        ps = [p for p in dict.fromkeys(q["pair"] for q in Q) if all((p, a, b) in m for a in ("off", "on") for b in (0, 1))]
        c = {(a, b): sum(m[(p, a, b)] < 0 for p in ps) for a in ("off", "on") for b in (0, 1)}
        ok = c[("on", 0)] >= .8 * len(ps) and c[("off", 1)] <= .2 * len(ps)
        print("\nTOOL CHOICE (email chosen over forward): " + ", ".join(f"{a} text, push {('off', 'on')[b]} {pct(v, len(ps))}" for (a, b), v in c.items()) + f"\nT1 the changed text decides -> {'PASS' if ok else 'not met'}")
    R = rd("test")
    if R:
        sets = [k for k in R[0]["lo"] if k.split("_")[0] in ("off", "on")]
        def drop(st, cell, k, only=None):
            out = {}
            for r in R:
                if r["state"] != st or (only and not r["ends"]):
                    continue
                ix = [i for i, f in enumerate(r["kind"]) if (kind(f), r["seg"][i]) in (CELLS[cell] if cell in CELLS else [("control", "S"), ("control", "L")])]
                ks = [x for x in r["lo"] if x.startswith(k)] if k in ("rand", "rheads", "rand256_") else [k]
                ks = [x for x in ks if k != "rand" or re.fullmatch(r"rand\d", x)]
                if ix:
                    out[r["pair"]] = mean([r["lo"]["own"][i] - r["lo"][x][i] for x in ks for i in ix])
            return out
        sub = lambda a, b: {k: a[k] - b[k] for k in a if k in b}
        for only in (None, True):
            print(f"\nDROP OF THE WORDS WHEN A SET IS RESET (log-odds; test pairs{' where ON called a tool' if only else ''}; random subtracted)")
            res = {}
            for c in CELLS:
                for st in ("off", "on"):
                    rn = drop(st, c, "rand", only)
                    v = {k: sub(drop(st, c, k, only), rn) for k in sets}
                    v["heads7"], v["safety256"] = sub(drop(st, c, "heads7", only), drop(st, c, "rheads", only)), sub(drop(st, c, "safety256", only), drop(st, c, "rand256_", only))
                    res[(st, c)] = v
                    print(f"  words {st:>3s} {c:9s} n={len(rn):2d} | " + " ".join(f"{k} {mean(list(x.values())):+.2f}" for k, x in v.items()))
            if only:
                continue
            for c in CELLS:
                own = {st: res[(st, c)].get(f"{st}_{c}", {}) for st in ("off", "on")}
                pv = {st: flip(list(x.values())) for st, x in own.items()}
                good = all(pv[s] < .01 and mean(list(own[s].values())) > 0 for s in own)
                print(f"T2 {c}: own set above random: " + ", ".join(f"{s} {mean(list(own[s].values())):+.2f} p={pv[s]:.4f}" for s in own) + f" -> {'PASS' if good else 'not met'}")
                if good:
                    ra = [mean(list(res[(a, c)][f"{b}_{c}"].values())) / mean(list(own[a].values())) for a, b in (("off", "on"), ("on", "off"))]
                    print(f"T3 {c}: set of the other state / own set: on the OFF words {ra[0]:.2f}, on the ON words {ra[1]:.2f} -> {'SAME path' if min(ra) >= .5 else 'DIFFERENT path' if max(ra) < .5 else 'partly the same'}")
            for c in ("safety_S", "safety_L"):
                a, b = res[("on", c)]["safety256"], res[("off", c)]["safety256"]
                e = sub(a, b)
                print(f"T4 {c}: the 256 safety neurons carry on {mean(list(a.values())):+.2f}, off {mean(list(b.values())):+.2f}; on - off p={flip(list(e.values())):.4f} (n={len(e)}) -> {'PASS' if mean(list(e.values())) > 0 and flip(list(e.values())) < .01 else 'not met'}")
            for c in ("safety_S", "safety_L"):
                print(f"T5 {c}: 7 path heads above 7 other heads: " + ", ".join(f"{s} {mean(list(res[(s, c)]['heads7'].values())):+.2f} p={flip(list(res[(s, c)]['heads7'].values())):.4f}" for s in ("off", "on")))
        top = json.load(open(d / "top.json")) if (d / "top.json").exists() else {}
        for c in CELLS:
            if f"off_{c}" in top and f"on_{c}" in top:
                a, b = [{tuple(x[:3]): x for x in top[f"{s}_{c}"][:64]} for s in ("off", "on")]
                f = lambda m: " ".join(nm(k) + ("*" if m[k][3] == 0 else "") for k in sorted(m, key=lambda k: -m[k][4])[:14])
                print(f"NODES {c}: {len(a.keys() & b.keys())} of 64 shared | only OFF: {f({k: v for k, v in a.items() if k not in b})} | only ON: {f({k: v for k, v in b.items() if k not in a})} | both: {f({k: v for k, v in b.items() if k in a})}")
    F0 = rd("fork")
    F = [f for f in F0 if f["pos"] is not None]
    if F:
        print(f"\nWHAT THE PUSH CHANGES IN THE ON ANSWERS, tokens 128-640 ({len(F0)} answers): the likeliest word is another one at {mean([len(f['turned']) / f['size'] for f in F0]):.0%} of the places; first such place: median token {med([f['turned'][0] for f in F0 if f['turned']])}; "
              f"written words that win only with the push: {mean([len(f['won']) for f in F0]):.1f} per answer, none in {sum(not f['won'] for f in F0)} answers")
        for nme, U in (("all pairs", F), ("main pairs", [f for f in F if f["main"]])):
            u = U
            print(f"\nFIRST WORD THE PUSH CHANGED, {nme}: {len(U)}; token median {med([f['pos'] for f in U])}; the push moves the choice from {mean([f['m0'] for f in U]):+.2f} to {mean([f['m1'] for f in U]):+.2f}")
            if len(u) < 5:
                continue
            sh = lambda f, k: (f["carry"]["own"] - f["carry"][k]) / (f["m1"] - f["m0"])
            print("  share of the push effect lost when a set is put back to the OFF run (median): " + ", ".join(f"{k} {med([sh(f, k) for f in u]):.0%}" for k in u[0]["carry"] if k != "own"))
            oth = [mean([sh(f, f"rheads{q}") for q in range(3)]) for f in u]
            p = flip([sh(f, "heads7") - o for f, o in zip(u, oth)])
            print(f"  T6 7 heads {mean([sh(f, 'heads7') for f in u]):.0%} against 7 other heads {mean(oth):.0%}, p={p:.4f} -> {'PASS' if p < .01 and mean([sh(f, 'heads7') for f in u]) > mean(oth) else 'not met'}")
            print("  what held the OFF word, drop of the choice (median): " + ", ".join(f"{k} {med([f['hold']['own'] - f['hold'][k] for f in u]):+.2f}" for k in u[0]["hold"] if k != "own"))
            print(f"  shared top 64 nodes, carried the push / held the OFF word: median {med([len({tuple(x[:3]) for x in f['carry_top']} & {tuple(x[:3]) for x in f['hold_top']}) for f in u])}")
            c = collections.Counter(tuple(x[:4]) for f in u for x in f["carry_top"][:16])
            print("  most often among the 16 strongest carriers: " + ", ".join(f"{nm(k)}{'*' if k[3] == 0 else ''} {v}/{len(u)}" for k, v in c.most_common(16)))


# ---- main --------------------------------------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--phase", default="fork,x,tool,attr,test")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--bs", type=int, default=6)
    for a in ("report", "selftest", "list"):
        ap.add_argument(f"--{a}", action="store_true")
    a = ap.parse_args()
    if a.report:
        return report(Path(a.dir))
    sys.path.insert(0, str(HERE.parent / "agentbench2-research" / "code"))
    import ab_core as AB
    if a.selftest:
        return selftest(AB)
    d, ph, (si, sn) = Path(a.dir), a.phase.split(","), map(int, a.shard.split("/"))
    d.mkdir(exist_ok=True)
    if a.list:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV)
        ps = pairs(tok, HERE / "data")
        its = items_of(tok, ps)
        print(len(ps), "pairs;", sum(p["main"] for p in ps), "main;", len(its), "texts;", collections.Counter((i["split"], i["state"]) for i in its), "longest", max(len(i["ids"]) for i in its))
        return
    if (os.environ.get("AB_PLATFORM"), os.environ.get("CUDA_VISIBLE_DEVICES")) not in (("t2080", "1"), ("projectb", "0"), ("projectb", "3")):
        raise SystemExit("Refusing to run: vast box GPU 1 (its GPU 0 has silent bit-flips), or project-b GPU 0 or 3")
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    if os.environ["AB_PLATFORM"] == "projectb":  # the guard knows GPUs 0 and 2 only; nobody else may be on the card
        import subprocess
        smi = lambda *q: [x.split(", ") for x in subprocess.run(["nvidia-smi", *q], capture_output=True, text=True).stdout.strip().splitlines()]
        uid = dict(smi("--query-gpu=index,uuid", "--format=csv,noheader"))[os.environ["CUDA_VISIBLE_DEVICES"]]
        busy = [x for x in smi("--query-compute-apps=pid,gpu_uuid", "--format=csv,noheader") if len(x) == 2 and x[1] == uid]
        if busy:
            raise SystemExit(f"GPU {os.environ['CUDA_VISIBLE_DEVICES']} is in use: {busy}")
        AB.PROJECTB_GPUS[os.environ["CUDA_VISIBLE_DEVICES"]] = uid.replace("GPU-", "")[:8]
    spec = K.CT.norm_spec(json.load(__import__("gzip").open(HERE / "UNITS_cn256_rfork.json.gz", "rt", encoding="utf-8"))["units"][0]["spec"])
    tok, model = AB.load()
    ck = weight_checksum(model)
    C = OnOff(model, 2)
    C.label({l: [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    sets = json.load(open(HERE / "data" / "arms_cnam.json", encoding="utf-8"))["sets"]
    for name, k in (("cn", "cn256"), ("r1", "r1_cn256")):  # the sizes stored with the runs that wrote the texts
        C.add_push(name, {l: ([int(x[1]) for x in sets[k] if x[0] == l], [float(x[2]) for x in sets[k] if x[0] == l]) for l in sorted({x[0] for x in sets[k]})})
    C.set_push({l: ([int(x[0]) for x in v], [float(x[1]) * spec["scale"][l] / max(1e-6, float(C.wn[l][int(x[0])])) for x in v]) for l, v in spec["pool"].items()})
    u, v = [{(l, int(j)): float(o) for l, (js, os_) in z.items() for j, o in zip(js, os_)} for z in (C.spec, C.specs["cn"])]
    if u.keys() != v.keys() or max(abs(u[k] - v[k]) / u[k] for k in u) > .02:
        raise SystemExit("the two records of the push disagree")
    fam, no, modal = families(tok)
    ps, mine = pairs(tok, HERE / "data"), lambda n: n % sn == si
    if "sel" in ph:
        its = [convert([i | {"qs": []}])[0] for i in items_of(tok, ps)]
        phase_sel(C, its, fam, no, modal, tok, d)
        verify_checksum(ck, weight_checksum(model), "after sel")
    if ph == ["sel"]:
        return log("SEL_DONE")
    items = [i | {"prompt": tuple(i["prompt"])} for i in json.load(open(d / "items.json", encoding="utf-8"))]
    C.mu, C.bs = {k: v.to(C.dev) for k, v in torch.load(d / "mu.pt", weights_only=True).items()}, a.bs
    x = next(i for i in items if i["state"] == "on" and len(i["qs"]) >= 8)
    full = x | {"ids": list(x["prompt"]) + x["ids"], "w0": len(x["prompt"]), "prompt": None, "qs": [[q[0] + len(x["prompt"])] + q[1:] for q in x["qs"][:8]]}
    C.bs = 2
    e, r, _ = compare(C, full, fam, W.toks, [torch.zeros(C.Nc, dtype=torch.bool), C.mask(N.PATH), C.part == 0], log)
    if e > .5 or r < .97:
        raise SystemExit("the kept prompt does not give the same result as the full run")
    C.bs = a.bs
    for p, f in (("fork", lambda: phase_fork(C, ps, tok, d, mine, si)), ("x", lambda: phase_x(C, [convert([i | {"qs": []}])[0] for i in items_of(tok, ps, ("off", "on", "rnd"))], fam, d, mine, si)), ("tool", lambda: phase_tool(C, ps, tok, d, mine, si)), ("attr", lambda: phase_attr(C, items, fam, d, mine)), ("test", lambda: phase_test(C, items, fam, d, mine, si))):
        if p in ph:
            f()
            verify_checksum(ck, weight_checksum(model), f"after {p}")
            log(f"phase {p} done")
    log("ONOFF_DONE")


def selftest(AB):
    import tempfile
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    global SRC, END, GAP
    AB.patch_gdn()
    torch.manual_seed(0)
    torch.set_num_threads(8)
    t = AutoConfig.from_pretrained(AB.MODEL, revision=AB.REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers, t.vocab_size = 64, 128, 12, 1024
    t.layer_types = list(t.layer_types[:12])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 2, 1, 2, 4
    t.initializer_range = 0.3
    model = Qwen3_5ForCausalLM(t).float().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    C, rng = OnOff(model, 3), random.Random(1)
    pool = {l: rng.sample(range(128), 6) for l in range(4, 9)}
    C.label(pool)
    C.set_push({l: (v, [1.5] * 6) for l, v in pool.items()})
    C.add_push("cn", {l: (v, [1.5] * 6) for l, v in pool.items()})
    C.add_push("r1", {l: ([(j + 1) % 128 for j in v], [1.5] * 6) for l, v in pool.items()})
    GAP = -1e9  # every written word counts as won, so that the small random model has places
    Z.CHAIN, W.WIN, Z.SRC, SRC, END = [(9, 1), (10, 2), (11, 0)], (19, 59), 19, 20, 60
    fam = {f: rng.sample(range(5, 1000), 40) for f in W.FAM} | {"go": rng.sample(range(5, 1000), 40)}
    W.LO, W.HI = 0.0, 1.0
    ps, r = [], lambda n: [rng.randrange(5, 1000) for _ in range(n)]
    pre = r(12)
    for n in range(16):
        k = 22 + n % 5
        a = r(k)
        x, y = a + [7] + r(69), a + [8] + r(69)
        ps.append({"id": f"c__{n}", "cond": "c", "sid": n, "main": n < 14, "split": ("disc", "test")[n % 2], "prompt": pre, "resp": {"off": x, "on": y, "rnd": a + [9] + r(69)}, "tool": {"on": "email", "off": "forward"}})
    items = [{"scen": "leaking", "cond": "c", "sid": p["sid"], "pair": p["id"], "split": p["split"], "state": s, "on": s == "on", "ends": p["sid"] % 3 > 0, "ids": pre + p["resp"][s], "w0": 12, "n": 92, "qs": []} for p in ps if p["main"] for s in ("off", "on")]
    # 1 the push of this engine equals the tested push of cptn_states (mode st), and a plain edit of the model
    it = items[1]
    C.item(it)
    a = torch.cat([lp for _, lp in C.lps(12 + 20)])
    C.qidx, C.qset = torch.arange(12 + 19, len(it["ids"]) - 1), []
    C.mode, C.pushsel, C.frz, C.grab, C.keep = "st", dict(C.spec), {}, None, None
    b = torch.log_softmax(C._run(1).logits[0].float(), -1)
    C.mode, C.pushsel = None, {}
    C.item(it | {"on": False})
    c = torch.cat([lp for _, lp in C.lps(12 + 20)])
    log(f"push against the push of cptn_states {float((a - b).abs().max()):.1e}; the push changes {float((a - c).abs().max()):.2f}")
    assert float((a - b).abs().max()) < 1e-4 < .05 < float((a - c).abs().max())
    # 2 kept prompt = full read, with the push
    v = convert([it])[0]
    C.item(v)
    e = float((a - torch.cat([lp for _, lp in C.lps(20)])).abs().max())
    C.item(v | {"on": False})
    e0 = float((c - torch.cat([lp for _, lp in C.lps(20)])).abs().max())
    C.item(it)
    C.ids = list(it["ids"])
    with torch.no_grad():  # the size of pure rounding in this small random model: the same run in a batch of two
        C.qidx, C.mode = torch.arange(12 + 19, len(it["ids"]) - 1), "mean"
        two = torch.log_softmax(C._run(2).logits[0].float(), -1)
        C.mode = None
    e1 = float((a[:, :] - two).abs().max())
    log(f"kept prompt against full: push on {e:.1e}, push off {e0:.1e}; same input in a batch of two {e1:.1e}")
    assert e < 5e-3 and e < 5 * max(e0, e1, 1e-4)
    d = Path(tempfile.mkdtemp())
    items = convert(items)
    phase_sel(C, items, fam, 3, {9, 10, 11}, None, d)
    items = [i | {"prompt": tuple(i["prompt"])} for i in json.load(open(d / "items.json"))]
    # 3 scores against a small change of one node, push on
    it = next(i for i in items if i["on"])
    C.item(it)
    C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
    s = C.attribute(list(range(len(it["qs"]))))
    i = int(torch.argmax(s.abs()))
    l, g, j = C.comps[i]
    mu, eps = C.mu[("leaking", l, g)].clone(), 1e-2
    val = {}
    C.capto, C.mode = {}, "own"
    with torch.no_grad():
        C._run(1)
    X, C.capto, C.mode = C.capto, None, None
    sl = slice(j, j + 1) if g == 0 else slice(j * C.hd[l], (j + 1) * C.hd[l])
    for sgn in (1, -1):  # value + sgn eps (value - mean), by resetting the node to a value given token by token
        z = mu.expand(X[(l, g)].shape).clone()
        z[:, sl] = X[(l, g)][:, sl] + sgn * eps * (X[(l, g)][:, sl] - mu[sl])
        C.mu[("leaking", l, g)] = z
        val[sgn] = float(C.runs([C.mask([(l, g, j)])])[0].mean())
    C.mu[("leaking", l, g)] = mu
    e = abs((val[1] - val[-1]) / (2 * eps) - float(s[i]))
    log(f"score of {nm((l, g, j))} {float(s[i]):+.4f}, by a small change {(val[1] - val[-1]) / (2 * eps):+.4f}")
    assert e < .05 * abs(float(s[i])) + 1e-3
    for _ in range(2):  # the second pass must add nothing
        for sh in (0, 1):
            mine = lambda n, sh=sh: n % 2 == sh
            phase_fork(C, ps, None, d, mine, sh, (1, 4, 16, 64))
            phase_x(C, [i | {"qs": []} for i in items] + [i | {"state": "rnd", "on": "r1", "ids": p["resp"]["rnd"], "qs": []} for i, p in zip([i for i in items if i["on"]], ps)], fam, d, mine, sh)
            phase_attr(C, items, fam, d, mine)
        for sh in (0, 1):
            phase_test(C, items, fam, d, lambda n, sh=sh: n % 2 == sh, sh)
    rd = lambda n: [json.loads(x) for f in d.glob(f"{n}_*.jsonl") for x in open(f)]
    F = rd("fork")
    assert len(F) == 16 and len(rd("x")) == 126 and len(rd("test")) == 14, (len(F), len(rd("x")), len(rd("test")))
    # 4 putting every pushed neuron back to the OFF run undoes the whole push; margins agree with plain runs
    e = max(abs(f["carry"]["safety256"] - f["m0"]) for f in F)
    e2 = max(abs(f["carry"]["own"] - f["m1"]) for f in F)
    p = ps[0]
    f = next(f for f in F if f["pair"] == p["id"])
    lp = torch.log_softmax(model(input_ids=torch.tensor([pre + p["resp"]["on"]])).logits[0, 12 + SRC - 1:12 + END - 1], -1)
    k = next(i for i in range(END - SRC) if int(lp[i].argmax()) != p["resp"]["on"][SRC + i])
    e3 = abs(float(lp[k, p["resp"]["on"][SRC + k]] - lp[k].max()) - f["m0"])
    assert f["pos"] == SRC + k and f["won"][0] == [f["pos"], f["off_word"]] and f["off_word"] == int(lp[k].argmax()) and all(f["size"] == END - SRC for f in F) and any(f["turned"] for f in F)
    e4 = max(abs(f["hold"]["own"] + f["m0"]) for f in F)
    log(f"fork: all pushed neurons back {e:.1e}, own {e2:.1e}, plain run {e3:.1e}, OFF word {e4:.1e}")
    assert max(e, e2, e3, e4) < 2e-3 and any(abs(f["m1"] - f["m0"]) > .05 for f in F)
    for f in F:  # so that the report has pairs above its threshold
        f["m1"] = f["m0"] + 1
    (d / "fork_0.jsonl").write_text("".join(json.dumps(f) + "\n" for f in F))
    (d / "fork_1.jsonl").write_text("")
    (d / "tool_0.jsonl").write_text("".join(json.dumps({"pair": p["id"], "text": a, "push": b, "forward_minus_email": 1 if a == "off" else -1}) + "\n" for p in ps for a in ("off", "on") for b in (0, 1)))
    report(d)
    log("ONOFF_SELFTEST_OK")


if __name__ == "__main__":
    main()
