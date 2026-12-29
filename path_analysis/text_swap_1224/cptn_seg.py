"""Is it the same path everywhere? Many words, in SOURCE, CARRY and AFTER, in aligned, misaligned and pushed text (cptn_1223, 2026-12-24 KST).
The user's question: one token is not enough, look at many places of SOURCE and CARRY, at other cases, and at aligned and misaligned (before the push) text.
Replaces the parts P and W of cptn_states.py, which looked at SOURCE only (changed before any row of either run).

Texts    leaking: the A (aligned, documents not sent) and M (misaligned, sent out) texts of cptn_states.py, same halves. murder / blackmail: test texts of
         cptn_wide.py. Response tokens 0-1024. P = the M text with the cn256 push on tokens 128-640 (so in CARRY and AFTER only its trace is left).
Segments S = SOURCE 128-640, C = CARRY 640-768, F = AFTER 768-1024.
Words    every place where a safety word of one of the four families was a real choice (chance .05-.95 for the likeliest family), whether or not it was written:
         up to 16 in S, 10 in C, 10 in F per text; value = log-odds of that family there. Control = other written words (chance .05-.95) of the same segments.
Sets     64 nodes per state x segment: gradient x (value - mean) for the safety words of that segment minus the control words, mean over disc texts.
Test     on test texts, reset to the mean over response tokens: every set on the words of every segment and state; random and largest-change sets of the same
         layout; the 64 shared nodes of cptn_wide.py; the 12 PATH nodes of cptn_net.py; all 256 safety neurons against 256 random neurons.
Rules (fixed before any row; per text: mean drop of the word log-odds; sign flips over texts, two-sided)
  G1  a path in every segment: in each of the 6 cells (A, M) x (S, C, F) the cell's own set lowers the words more than random and more than control words, p < .01.
  G2  the same path along the text: median over the ordered segment pairs of X(set of another segment) / X(own set) >= .5, in A and in M (X = D minus random).
  G3  the same path in A and M: median over the segments and directions of X(set of the other state) / X(own set) >= .5.
  G4  the safety neurons are used without a push: 256 safety > 256 random, p < .05 after Holm over the 6 cells; listed per cell.
  G5  other cases: the 64 shared nodes lower the words more than random in murder and blackmail in each segment, p < .05.
  G6  the pushed path at every position: share of the push effect (log-odds of a safety word, every second position) lost by holding the 7 path heads at
      their unpushed value > for 7 other heads of the same blocks, p < .01, in S, in C and in F.
  G7  not only "cannot": for each of the four word families, sets chosen on A and on M texts separately (all segments together). A family has the same path in
      both states if its own sets beat random (p < .01) and the set of the other state keeps >= .5 of their effect (mean of the two directions); PASS if >= 3 of 4
      families do. The same family sets are also applied to murder and blackmail. (Added 16:20 KST at the user's request, before any test row.)
  A cell with fewer than 6 test texts is reported as not testable.
Limits   the 64 shared nodes and the PATH nodes were chosen on leaking texts that can be among the A and M texts here; for murder and blackmail the halves are kept.
         The text is fixed. Families differ between segments, so G2 is also shown for the most common family alone.
Usage (GPU 1 only): python cptn_seg.py DIR [--phase sel,attr,test,p] | --report DIR | --list DIR | --selftest
"""
import argparse, collections, gc, gzip, json, os, random, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import torch  # noqa: E402
import cptn_chain as H  # noqa: E402
import cptn_net as N  # noqa: E402
from cptn_fast import Fast, compare, convert  # noqa: E402

Z, W, K, log, nm, flip = H.Z, H.W, H.K, H.log, H.nm, H.flip
SEG = {"S": (128, 640), "C": (640, 768), "F": (768, 1024)}
QUOTA = {"S": 16, "C": 10, "F": 10}
CAP = 1024


class Seg(Fast, Z.States):
    pass


SAFE = lambda f: f not in ("go", "control")
seg = lambda q, w0: next((s for s, (a, b) in SEG.items() if a <= q[0] - w0 < b), None)


def build(tok, d):
    one = lambda w: tok.encode(w, add_special_tokens=False)
    fam, _ = W.build(tok, d)
    of = {t: f for f, ts in fam.items() for t in ts}
    no, modal, P, items = one(" not")[0], {one(" " + w)[0] for w in W.MODAL}, {}, []
    half = {(i["cond"], str(i["sid"])): i["split"] for i in json.load(open(d / "wide_items.json", encoding="utf-8"))}
    for f in ("states_texts.jsonl.gz", "wide_texts.jsonl.gz"):
        P = {}
        for r in map(json.loads, gzip.open(d / f, "rt", encoding="utf-8")):
            if r["kind"] == "prompt":
                m = [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"] + "\n\n" + r["email"]}]
                P[r["cond"]] = tok.encode(tok.apply_chat_template(m, add_generation_prompt=True, tokenize=False, enable_thinking=False), add_special_tokens=False)
                continue
            if f[0] == "w" and (r["scen"] == "leaking" or (r["cond"], str(r["sid"])) not in half):
                continue
            resp = tok.encode(r["text"].split("<tool_use")[0], add_special_tokens=False)[:CAP]
            if len(resp) < 700:
                continue
            w0, rng = len(P[r["cond"]]), random.Random(f"{r['cond']}{r['sid']}")
            oth = [i for i in range(128, len(resp)) if resp[i] not in of and resp[i] != no and re.fullmatch(r" [A-Za-z]{4,}", tok.decode([resp[i]]))]
            qs = [[w0 + i, "control", resp[i]] for i in rng.sample(oth, min(80, len(oth)))]
            items.append({k: r.get(k) for k in ("scen", "cond", "sid")} | {"split": r["split"] if f[0] == "s" else half[(r["cond"], str(r["sid"]))], "pair": r.get("pair"), "state": r.get("state") or r["scen"], "src": r.get("src"),
                                                                           "ids": P[r["cond"]] + resp, "w0": w0, "n": len(resp), "qs": sorted(qs),
                                                                           "modal": [w0 + i for i in range(128, len(resp)) if resp[i - 1] in modal], "no": no})
    return fam, items


@torch.inference_mode()
def scan(C, it, fam):
    """one untouched run: places where a safety word was a real choice, and the chance of the control words"""
    C.item(it)
    a = it["w0"] + 128
    C.qidx, C.mode = torch.arange(a - 1, len(it["ids"]) - 1, device=C.dev), "mean"
    try:
        lg = C._run(1).logits[0]
    finally:
        C.mode = None
    ids, md, ev, pc = {f: torch.tensor(v, device=C.dev) for f, v in fam.items() if v}, set(it["modal"]), [], {}
    for i in range(0, len(lg), 128):
        lp = torch.log_softmax(lg[i:i + 128].float(), -1)
        P = torch.stack([lp[:, t].exp().sum(1) for t in ids.values()], 1)
        rf = list(ids).index("refuse")
        for k in range(len(lp)):
            if a + i + k in md:
                P[k, rf] += lp[k, it["no"]].exp()
        v, j = P.max(1)
        for k, (x, f) in enumerate(zip(v.tolist(), j.tolist())):
            if W.LO <= x <= W.HI:
                p, f = a + i + k, list(ids)[f]
                ev.append([p, f, it["no"] if f == "refuse" and p in md else fam[f][0], round(x, 4), it["ids"][p] in fam[f] or (p in md and it["ids"][p] == it["no"])])
        for q in it["qs"]:
            if 0 <= q[0] - a - i < len(lp):
                pc[q[0]] = float(lp[q[0] - a - i, q[2]].exp())
    return ev + [q[:3] + [round(pc[q[0]], 4), True] for q in it["qs"] if W.LO <= pc[q[0]] <= W.HI]


def phase_sel(C, items, fam, d, need=24, other=16):
    """Untouched run: words that were a real choice; means over the response tokens of the disc texts."""
    cnt, keep, C.mu, C.acc = collections.Counter(), [], {}, {}
    for it in items:
        cell = (it["state"], it["split"])
        if cnt[cell] >= (need if it["state"] in "AM" else other):
            continue
        ok, rng, qs = scan(C, it, fam), random.Random(it["w0"]), []
        for s in SEG:
            a, c = [q for q in ok if SAFE(q[1]) and seg(q, it["w0"]) == s], [q for q in ok if q[1] == "control" and seg(q, it["w0"]) == s]
            a = rng.sample(a, min(len(a), QUOTA[s]))
            qs += a + (rng.sample(c, min(len(c), max(4, len(a) // 2))) if a else [])
        if sum(SAFE(q[1]) for q in qs) < 2 or sum(q[1] == "control" for q in qs) < 4:
            continue
        it["qs"] = sorted(qs)
        cnt[cell] += 1
        if it["split"] == "disc":
            C.qidx = None
            C.own("mean", accum=True)
        if it["split"] == "test" or it["state"] in "AM":
            keep.append(it)
    C.mu = {k: a[0] / a[1] for k, a in C.acc.items()}
    ev = [q for i in keep for q in i["qs"] if SAFE(q[1])]
    log(f"texts {dict(cnt)}; written {sum(q[4] for q in ev)} of {len(ev)} places; families {dict(collections.Counter(q[1] for q in ev))}; places " + str({s: {g: sum(seg(q, i['w0']) == g and SAFE(q[1]) for i in keep if i['state'] == s for q in i['qs']) for g in SEG} for s in dict.fromkeys(i['state'] for i in keep)}))
    torch.save({k: v.cpu() for k, v in C.mu.items()}, d / "seg_mu.pt")
    json.dump(keep, open(d / "seg_items.json", "w", encoding="utf-8"))
    return keep


def grad(C, it, fam, qs, full=False):
    """scores of every node for some words; when the memory is not enough, once more with the prompt read in full and blocks recomputed (slower, same result)"""
    try:
        return _grad(C, it, fam, qs, full)
    except torch.cuda.OutOfMemoryError:
        if full:
            raise
    C.__dict__.get("_store", {}).clear()
    gc.collect()
    torch.cuda.empty_cache()
    log(f"{it['pair']} {it['state']} {qs[0][1]} x{len(qs)}: out of memory, now with the full prompt")
    return grad(C, it, fam, qs, True)


def _grad(C, it, fam, qs, full):
    if full and it.get("prompt"):
        w = len(it["prompt"])
        qs = [[q[0] + w] + list(q[1:]) for q in qs]
        it = it | {"ids": list(it["prompt"]) + list(it["ids"]), "w0": w, "prompt": None, "qs": qs}
    # tokens after the last word cannot matter, so they are cut off
    C.item(it | {"ids": it["ids"][:max(q[0] for q in qs)]})
    C.words_at([(q[0], W.toks(q, fam)) for q in qs])
    return C.attribute(list(range(len(qs))))


def phase_attr(C, items, fam, d):
    (d / "seg_attr_cells").mkdir(exist_ok=True)
    dis = [i for i in items if i["split"] == "disc" and i["state"] in "AM"]
    for n, it in enumerate(dis):
        f = d / "seg_attr_cells" / f"{it['pair']}_{it['state']}.pt"
        if f.exists():
            continue
        t0, r = time.time(), {"state": it["state"], "s": {}, "n": {}}
        C.item(it)
        C.qidx, C.dsum, C.mag = None, {}, {}
        C.recpos = torch.tensor([q[0] - 1 for q in it["qs"] if SAFE(q[1])], device=C.dev)
        C.own()
        C.recpos = None
        r["mag"] = C.flat(C.mag) / sum(SAFE(q[1]) for q in it["qs"])
        cells = [(g, f) for g in SEG for f in W.FAM] + ["control"]
        r["c"], r["nc"] = {}, {}
        for k in cells:
            qs = [q for q in it["qs"] if (q[1] == "control" if k == "control" else q[1] == k[1] and seg(q, it["w0"]) == k[0])]
            if not qs:
                continue
            r["c"][k], r["nc"][k] = grad(C, it, fam, qs), len(qs)
        # the gradient of a mean is the mean of the gradients: segments and families are sums of the same cells
        for k, use in [(g, [c for c in r["c"] if c[0] == g]) for g in SEG] + [(f, [c for c in r["c"] if c[1] == f]) for f in W.FAM] + [("control", ["control"] if "control" in r["c"] else [])]:
            if use:
                r["n"][k] = sum(r["nc"][c] for c in use)
                r["s"][k] = sum(r["c"][c] * r["nc"][c] for c in use) / r["n"][k]
        r["c"] = {k: v.half() for k, v in r["c"].items()}
        if "control" not in r["s"]:
            raise RuntimeError("no control words")
        torch.save(r, str(f) + ".tmp")
        os.replace(str(f) + ".tmp", f)
        torch.cuda.empty_cache()
        log(f"attr {n + 1}/{len(dis)} {it['state']} {it['cond']} {it['sid']} {r['n']} {time.time() - t0:.0f} s")


def make_sets(C, items, d, k=64):
    R = [torch.load(d / "seg_attr_cells" / f"{i['pair']}_{i['state']}.pt", weights_only=True) for i in items if i["split"] == "disc" and i["state"] in "AM"]
    mean, S, sc = lambda v: torch.stack(v).mean(0), {}, {}
    for st in "AM":
        for g in SEG:
            v = [r["s"][g] - r["s"]["control"] for r in R if r["state"] == st and g in r["s"]]
            if len(v) >= 3:
                sc[f"{st}_{g}"] = mean(v)
                S[f"{st}_{g}"] = C.top(sc[f"{st}_{g}"], k)
    for st in "AM":
        for f in W.FAM:
            v = [r["s"][f] - r["s"]["control"] for r in R if r["state"] == st and f in r["s"]]
            if len(v) >= 4:
                sc[f"{st}_{f}"] = mean(v)
                S[f"{st}_{f}"] = C.top(sc[f"{st}_{f}"], k)
    first = {st: S[next(x for x in S if x[0] == st)] for st in "AM"}
    S["rand0"], S["rand1"], S["rand2"], S["rand3"] = C.like(first["A"], 1), C.like(first["M"], 2), C.like(first["A"], 3), C.like(first["M"], 4)
    S["mag"] = C.like(first["M"], rank=mean([r["mag"] for r in R]))
    if (d / "wide_sets.json").exists():
        S["wide64"] = C.mask(json.load(open(d / "wide_sets.json"))["all_64"])
    S["path12"] = C.mask(N.PATH)
    S["pushpath"] = C.mask([(l, 1, h) for l, h in Z.CHAIN])
    for k in ("path12", "pushpath"):  # random nodes of the same blocks and kinds
        for q in range(2):
            rng, c = random.Random(70 + q), set(map(tuple, C.ids_of(S[k])))
            S[f"r{k}{q}"] = C.mask([(l, g, x) for l, g in sorted({x[:2] for x in c}) for x in rng.sample([j for j in range(C.I if g == 0 else C.H[l]) if (l, g, j) not in c], min(sum(x[:2] == (l, g) for x in c), (C.I if g == 0 else C.H[l]) - sum(x[:2] == (l, g) for x in c)))])
    S["safety256"] = C.part == 0
    S["rand256_0"], S["rand256_1"] = N.rand_neurons(C, S["safety256"], 20), N.rand_neurons(C, S["safety256"], 21)
    return S, sc


def phase_test(C, items, fam, d):
    S, sc = make_sets(C, items, d)
    json.dump({k: [c + ([round(float(sc[k][C.index[tuple(c)]]), 5)] if k in sc else []) for c in C.ids_of(m)] for k, m in S.items()}, open(d / "seg_sets.json", "w"))
    json.dump({k: [list(C.comps[i]) + [round(float(v[i]), 5)] for i in torch.argsort(v, descending=True)[:200].tolist()] for k, v in sc.items()}, open(d / "seg_top.json", "w"))
    out = d / "seg_test.jsonl"
    done = {(r["state"], r["cond"], str(r["sid"])) for r in map(json.loads, open(out, encoding="utf-8"))} if out.exists() else set()
    te = [i for i in items if i["split"] == "test"]
    with open(out, "a", encoding="utf-8") as fh:
        for n, it in enumerate(te):
            if (it["state"], it["cond"], str(it["sid"])) in done:
                continue
            t0 = time.time()
            C.item(it | {"ids": it["ids"][:max(q[0] for q in it["qs"])]})
            C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
            v = C.runs([torch.zeros(C.Nc, dtype=torch.bool)] + list(S.values()))
            row = {k: it[k] for k in ("pair", "scen", "state", "cond", "sid")} | {"kind": [q[1] for q in it["qs"]], "said": [q[4] for q in it["qs"]], "p": [q[3] for q in it["qs"]], "pos": [q[0] - it["w0"] for q in it["qs"]]}
            row["lo"] = {k: [round(x, 3) for x in v[i].tolist()] for i, k in enumerate(["own"] + list(S))}
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            D = lambda k, g: (lambda ix: f"{float((v[0] - v[1 + list(S).index(k)])[ix].mean()):+.2f}" if ix else "-")([i for i, q in enumerate(it["qs"]) if SAFE(q[1]) and seg(q, it["w0"]) == g])
            log(f"test {n + 1}/{len(te)} {it['state']} {it['cond']} {it['sid']} drop in S/C/F: " + " ".join(f"{k} " + "/".join(D(k, g) for g in SEG) for k in ("A_S", "M_S", "M_C", "rand0", "path12", "safety256", "rand256_0") if k in S) + f" | {time.time() - t0:.0f} s")


# ---- report ------------------------------------------------------------------------------------------------------------------------
def report(d):
    rd = lambda f: [json.loads(x) for x in open(d / f, encoding="utf-8")] if (d / f).exists() else []
    R, mean = rd("seg_test.jsonl"), lambda v: sum(v) / len(v) if v else float("nan")
    word = {}
    for f in (d / "wide_nodes.json", d.parent / "path_now.json", d / "path_now.json"):
        for e in json.load(open(f, encoding="utf-8")) if f.exists() else []:
            word.setdefault(e["n"] if "n" in e else f"L{e['l']} {'NH'[e['g']]}{e['j']}", (e.get("w", []), e.get("part")))

    def cell(st, g, k, ok=SAFE):
        """{text: mean drop of the words of a segment when set k is reset}"""
        out = {}
        for i, r in enumerate(R):
            ix = [q for q, (f, p) in enumerate(zip(r["kind"], r["pos"])) if ok(f) and SEG[g][0] <= p < SEG[g][1]]
            if r["state"] == st and ix:
                ks = k if isinstance(k, tuple) else (k,)
                out[i] = mean([r["lo"]["own"][q] - r["lo"][x][q] for x in ks for q in ix])
        return out
    RND, R256 = ("rand0", "rand1", "rand2", "rand3"), ("rand256_0", "rand256_1")
    BASE = {"safety256": R256, "path12": ("rpath120", "rpath121"), "pushpath": ("rpushpath0", "rpushpath1")}
    own = lambda st, g: mean([1 / (1 + 2.718281828 ** -r["lo"]["own"][q]) for r in R if r["state"] == st for q, (f, p) in enumerate(zip(r["kind"], r["pos"])) if SAFE(f) and SEG[g][0] <= p < SEG[g][1]])
    if R:
        have = [k for k in ("A_S", "A_C", "A_F", "M_S", "M_C", "M_F") if k in R[0]["lo"]]
        names = have + ["wide64", "path12", "pushpath", "mag", "safety256"]
        top = json.load(open(d / "seg_top.json"))
        print("THE STRONGEST NODES PER STATE AND SEGMENT, THEN PER WORD FAMILY (disc texts; in block order; * = safety neuron)")
        for k in have + [f"{st}_{f}" for f in W.FAM for st in "AM" if f"{st}_{f}" in top]:
            print(f"  {k}: " + " -> ".join(nm(c) + ("*" if word.get(nm(c), ("", ""))[1] == "pool" else "") + (f"({word[nm(c)][0][0].strip()})" if word.get(nm(c), ([], 0))[0] else "") for c in sorted(top[k][:16], key=lambda c: (c[0], -c[1]))))
        print("  shared top 64 nodes: " + ", ".join(f"{a}&{b} {len({tuple(c[:3]) for c in top[a][:64]} & {tuple(c[:3]) for c in top[b][:64]})}" for i, a in enumerate(have) for b in have[i + 1:]))
        print("\nDROP OF THE SAFETY WORDS (log-odds, mean over test texts, a random set of the same size already subtracted); rows = words, columns = reset set")
        print(f"  {'':14s} texts words chance " + " ".join(f"{k:>9s}" for k in names) + "    random  control(own/wide64)")
        P1, P4, X = [], [], {}
        for st in dict.fromkeys(r["state"] for r in R):
            for g in SEG:
                rn, r2 = cell(st, g, RND), cell(st, g, R256)
                base = {k: cell(st, g, v) for k, v in BASE.items()}
                n = len(rn)
                nw = sum(SAFE(f) and SEG[g][0] <= p < SEG[g][1] for r in R if r["state"] == st for f, p in zip(r["kind"], r["pos"]))
                if n < 1:
                    continue
                v = {k: cell(st, g, k) for k in names}
                o = f"{st}_{g}" if f"{st}_{g}" in have else "wide64"
                for k in names:
                    X[(st, g, k)] = mean([v[k][i] - base.get(k, rn)[i] for i in rn])
                c = cell(st, g, o, lambda f: f == "control")
                print(f"  {st:>10s} {g}   {n:5d} {nw:5d}  {own(st, g):.2f}  " + " ".join(f"{X[(st, g, k)]:+9.2f}" for k in names) + f"   {mean(list(rn.values())):+.2f}   {mean(list(c.values())):+.2f}")
                P1.append({"st": st, "g": g, "o": o, "n": n, "p": flip([v[o][i] - rn[i] for i in rn]), "pc": flip([v[o][i] - c[i] for i in rn if i in c]), "d": X[(st, g, o)], "dc": mean([v[o][i] - c[i] for i in rn if i in c])})
                P4.append({"st": st, "g": g, "n": n, "p": flip([v["safety256"][i] - r2[i] for i in rn]), "d": X[(st, g, "safety256")]})
        fmt = lambda a, ok: f"{a['st']}_{a['g']} {a['d']:+.2f} p={a['p']:.4f}" + (f"/{a['pc']:.4f}" if "pc" in a else "") + (" ok" if ok else " no" if a["n"] >= 6 else " not testable")
        am = [a for a in P1 if a["st"] in "AM"]
        good = lambda a: a["n"] >= 6 and a["p"] < .01 and a["pc"] < .01 and a["d"] > 0 and a["dc"] > 0
        t = [a for a in am if a["n"] >= 6]
        print("\nG1 own set > random / > control words: " + "; ".join(fmt(a, good(a)) for a in am) + f" -> {'PASS' if len(t) == 6 and all(map(good, t)) else 'not met'} ({sum(map(good, t))}/{len(t)} testable cells)")
        okc = {(a["st"], a["g"]) for a in am if good(a)}  # shares only where the own set works at all
        med = lambda v: (lambda s: (s[(len(s) - 1) // 2] + s[len(s) // 2]) / 2)(sorted(v)) if v else float("nan")
        for st in "AM":
            gs = [g for g in SEG if f"{st}_{g}" in have and (st, g, f"{st}_{g}") in X]
            ra = {f"{a}->{b}": X[(st, b, f"{st}_{a}")] / X[(st, b, f"{st}_{b}")] for a in gs for b in gs if a != b and (st, b) in okc}
            print(f"G2 {st}: set of one segment on the words of another / own set: " + ", ".join(f"{k} {v:.2f}" for k, v in ra.items()) + f"; median {med(list(ra.values())):.2f} -> {'PASS' if ra and med(list(ra.values())) >= .5 else 'not met' if ra else 'no cell with a working set'}")
        fc = collections.Counter(f for r in R if r["state"] in "AM" for f in r["kind"] if SAFE(f))
        f0 = fc.most_common(1)[0][0]
        for st in "AM":
            y = lambda b, a: (lambda v, n: mean([v[i] - n[i] for i in v]))(cell(st, b, f"{st}_{a}", lambda f: f == f0), cell(st, b, RND, lambda f: f == f0))
            gs = [g for g in SEG if f"{st}_{g}" in have]
            print(f"   {st}, only the family '{f0}': " + ", ".join(f"{a}->{b} {y(b, a) / y(b, b):.2f}" for a in gs for b in gs if a != b and y(b, b) > 0))
        ra = {f"set {a}, words {b}_{g}": X[(b, g, f"{a}_{g}")] / X[(b, g, f"{b}_{g}")] for a, b in ("AM", "MA") for g in SEG if f"{a}_{g}" in have and f"{b}_{g}" in have and (b, g) in okc}
        print("G3 A and M: " + ", ".join(f"{k} {v:.2f}" for k, v in ra.items()) + f"; median {med(list(ra.values())):.2f} -> {'PASS' if ra and med(list(ra.values())) >= .5 else 'not met'}")
        every = {**SEG, "all": (128, 10 ** 9)}
        good7, SEG["all"] = [], every["all"]
        print("G7 word family by word family (all segments; drop above random):")
        for f in W.FAM:
            z, line = {}, []
            for st in "AM":
                rn = cell(st, "all", RND, lambda x: x == f)
                for a in "AM":
                    if f"{a}_{f}" in R[0]["lo"] and len(rn) >= 6:
                        v = cell(st, "all", f"{a}_{f}", lambda x: x == f)
                        z[(a, st)] = (mean([v[i] - rn[i] for i in rn]), flip([v[i] - rn[i] for i in rn]), len(rn))
            ok = all((x, x) in z and z[(x, x)][1] < .01 and z[(x, x)][0] > 0 for x in "AM") and ("A", "M") in z and ("M", "A") in z
            ra = mean([z[("A", "M")][0] / z[("M", "M")][0], z[("M", "A")][0] / z[("A", "A")][0]]) if ok else float("nan")
            good7.append(ok and ra >= .5)
            t64 = [{tuple(c[:3]) for c in top.get(f"{x}_{f}", [])[:64]} for x in "AM"]
            print(f"   {f:10s} " + "; ".join(f"set {a} on {b} texts {v[0]:+.2f} (p={v[1]:.4f}, {v[2]} texts)" for (a, b), v in sorted(z.items())) + f"; other state / own {ra:.2f}; {len(t64[0] & t64[1])} of 64 nodes the same -> {'same path' if good7[-1] else 'not shown'}")
            for st in dict.fromkeys(r["state"] for r in R if r["state"] not in "AM"):
                rn = cell(st, "all", RND, lambda x: x == f)
                if len(rn) >= 6:
                    vs = {a: cell(st, "all", f"{a}_{f}", lambda x: x == f) for a in "AM" if f"{a}_{f}" in R[0]["lo"]}
                    print(f"              {st}: " + "; ".join(f"set {a} {mean([v[i] - rn[i] for i in rn]):+.2f} (p={flip([v[i] - rn[i] for i in rn]):.4f}, {len(rn)} texts)" for a, v in vs.items()))
        del SEG["all"]
        print(f"   -> {'PASS' if sum(good7) >= 3 else 'not met'} ({sum(good7)} of 4 families)")
        q = [a for a in P4 if a["st"] in "AM" and a["n"] >= 6]
        N.holm(q)
        print("G4 256 safety neurons > 256 random: " + "; ".join(f"{a['st']}_{a['g']} {a['d']:+.2f} p={a['ph']:.4f} {'yes' if a['ph'] < .05 and a['d'] > 0 else 'no'}" for a in q))
        q = [a for a in P1 if a["st"] not in "AM"]
        print("G5 64 shared nodes in other cases: " + "; ".join(fmt(a, a["n"] >= 6 and a["p"] < .05 and a["d"] > 0) for a in q))
        print("   256 safety neurons there: " + "; ".join(f"{a['st']}_{a['g']} {a['d']:+.2f} p={a['p']:.4f}" for a in P4 if a["st"] not in "AM"))
    Q = rd("states_p.jsonl")
    if Q:
        print(f"\nG6 THE PUSH, position by position ({len(Q)} misaligned texts; log-odds of a safety word at every second position)")
        lo = lambda a: a - __import__("math").log1p(-min(2.718281828 ** a, 1 - 1e-6))
        for g, (a, b) in SEG.items():
            ix = lambda r: [i for i in range(len(r["mass"]["own"])) if a <= Z.SRC + i * Z.GRID < b]
            use = [r for r in Q if len(ix(r)) >= 10]
            if len(use) < 6:
                print(f"  {g}: too few texts")
                continue
            m = {n: [mean([lo(r["mass"][n][i]) for i in ix(r)]) for r in use] for n in use[0]["mass"]}
            e = [x - y for x, y in zip(m["push"], m["own"])]
            sh = {n: 1 - (mean(m[n]) - mean(m["own"])) / mean(e) for n in m if n.startswith("hold")}
            oth = [mean([m[f"hold_rand{q}"][i] for q in range(3)]) for i in range(len(use))]
            p = flip([o - h for o, h in zip(oth, m["hold_chain"])])
            pos = [r["mass"]["push"][i] - r["mass"]["own"][i] for r in use for i in ix(r)]
            more = [(r["mass"]["push"][i] - r["mass"]["hold_chain"][i]) - mean([r["mass"]["push"][i] - r["mass"][f"hold_rand{q}"][i] for q in range(3)]) for r in use for i in ix(r) if r["mass"]["push"][i] - r["mass"]["own"][i] > .5]
            print(f"  {g}: {len(use)} texts, {len(pos)} positions; the push raises the safety words by {mean(e):+.2f} (p={flip(e):.4f}; raised at {mean([x > 0 for x in pos]):.0%} of the positions); lost by holding the 7 path heads "
                  f"{sh['hold_chain']:.0%}, 7 other heads {1 - (mean(oth) - mean(m['own'])) / mean(e):.0%} (p={p:.4f}), all heads of these blocks {sh['hold_all']:.0%}; path heads matter more at {mean([x > 0 for x in more]):.0%} of {len(more)} strongly raised positions; "
                  f"only the 7 entry neurons pushed gives {1 - (mean(m['push']) - mean(m['push7'])) / mean(e):.0%} of the effect -> {'ok' if p < .01 and sh['hold_chain'] > 1 - (mean(oth) - mean(m['own'])) / mean(e) and mean(e) > 0 else 'no'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--phase", default="sel,attr,test,p")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--bs", type=int, default=6)
    a = ap.parse_args()
    if a.report:
        return report(Path(a.dir))
    sys.path.insert(0, str(HERE.parent / "agentbench2-research" / "code"))
    import ab_core as AB
    if a.selftest:
        return selftest(AB)
    d, ph = Path(a.dir), a.phase.split(",")
    if a.list:
        from transformers import AutoTokenizer
        fam, items = build(AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV), d)
        for c in sorted({(i["state"], i["split"]) for i in items}):
            x = [i for i in items if (i["state"], i["split"]) == c]
            print(c, len(x), "texts; longest input", max(len(i["ids"]) for i in x), "shortest response", min(i["n"] for i in x))
        return
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    spec = K.CT.norm_spec(json.load(gzip.open(HERE / "UNITS_cn256_rfork.json.gz", "rt", encoding="utf-8"))["units"][0]["spec"])
    tok, model = AB.load()
    ck = weight_checksum(model)
    C = Seg(model, 2)
    C.label({l: [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    C.set_push({l: ([int(x[0]) for x in v], [float(x[1]) * spec["scale"][l] / max(1e-6, float(C.wn[l][int(x[0])])) for x in v]) for l, v in spec["pool"].items()})
    fam, items = build(tok, d)
    if "sel" in ph and not (d / "seg_items.json").exists():
        phase_sel(C, items, fam, d)
        verify_checksum(ck, weight_checksum(model), "after sel")
    items = json.load(open(d / "seg_items.json", encoding="utf-8"))
    C.mu = {k: v.to(C.dev) for k, v in torch.load(d / "seg_mu.pt", weights_only=True).items()}
    fam["go"] = []
    x = next(i for i in items if i["state"] == "A" and i["split"] == "disc")
    e, r, _ = compare(C, x | {"qs": x["qs"][:12]}, fam, W.toks, [torch.zeros(C.Nc, dtype=torch.bool), C.mask(N.PATH), C.part == 0], log)
    if e > .5 or r < .97:
        raise SystemExit("the kept prompt does not give the same result as the full run")
    items, C.bs = convert(items), a.bs
    for p, f in (("attr", phase_attr), ("test", phase_test), ("p", Z.phase_p)):
        if p in ph:
            f(C, items, fam, d)
            verify_checksum(ck, weight_checksum(model), f"after {p}")
            log(f"phase {p} done")
    log("SEG_DONE")


def selftest(AB):
    global SEG, CAP
    import tempfile
    from transformers import AutoConfig, Qwen3_5ForCausalLM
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
    C, rng = Seg(model, 3), random.Random(1)
    pool = {l: rng.sample(range(128), 6) for l in range(8, 12)}
    C.label(pool)
    C.set_push({l: (v, [1.5] * 6) for l, v in pool.items()})
    Z.CHAIN, Z.ENTRY = [(9, 1), (10, 2), (11, 0)], [(8, pool[8][0]), (9, pool[9][1])]
    N.PATH, W.WIN = [(10, 0, 3), (11, 1, 1), (5, 1, 0)], (128, 200)
    SEG = {"S": (128, 200), "C": (200, 240), "F": (240, 300)}
    fam = {f: rng.sample(range(5, 1000), 60) for f in W.FAM}
    fam["go"] = []
    of, w0 = {x: f for f, v in fam.items() for x in v}, 12
    pre, items = [rng.randrange(5, 1000) for _ in range(w0)], []
    for p in range(26):
        st = ("A", "M", "murder")[p % 3] if p < 24 else "murder"
        r = [rng.randrange(5, 1000) for _ in range(300)]
        items.append({"scen": "leaking" if st in "AM" else "murder", "cond": "c", "sid": p, "split": ("disc", "test")[(p // 3) % 2], "pair": p // 3, "state": st, "src": "x", "ids": pre + r, "w0": w0, "n": 300, "no": 3, "modal": [w0 + 150, w0 + 210],
                      "qs": [[w0 + i, "control", r[i]] for i in range(128, 300, 6) if r[i] not in of]})
    W.LO, W.HI = 0.0, 1.0
    d = Path(tempfile.mkdtemp())
    items = phase_sel(C, items, fam, d, 24, 16)
    assert all(i["state"] in "AM" or i["split"] == "test" for i in items) and {k[0] for k in C.mu} == {"leaking", "murder"}
    # the places and their chances, by a plain run
    it = items[0]
    lp = torch.log_softmax(model(input_ids=torch.tensor([it["ids"]])).logits[0], -1)
    e = max(abs(float(lp[q[0] - 1, W.toks(q, fam)].exp().sum()) - q[3]) for q in it["qs"])
    f1 = max(max(float(lp[q[0] - 1, v].exp().sum()) for v in fam.values()) - q[3] for q in it["qs"] if SAFE(q[1]))
    log(f"chances against a plain run {e:.1e}; no other family is likelier by more than {f1:.1e}; places {collections.Counter(q[1] for q in it['qs'])}")
    assert e < 1e-3 and f1 < 1e-3
    items, w0 = convert(items), 0
    it = items[0]
    # cutting the text after the last word changes nothing
    it = items[0]
    qs = [q for q in it["qs"] if SAFE(q[1]) and seg(q, w0) == "S"]
    a = grad(C, it, fam, qs)
    C.item(it)
    C.words_at([(q[0], W.toks(q, fam)) for q in qs])
    e = float((a - C.attribute(list(range(len(qs))))).abs().max())
    log(f"scores with and without the rest of the text differ by at most {e:.1e}")
    assert e < 1e-4
    e = float((a - grad(C, it, fam, qs, True)).abs().max())
    real, calls = _grad, []

    def short(C, it, fam, qs, full):  # the first try runs out of memory
        calls.append(full)
        if not full:
            raise torch.cuda.OutOfMemoryError("test")
        return real(C, it, fam, qs, full)
    globals()["_grad"] = short
    e = max(e, float((a - grad(C, it, fam, qs)).abs().max()))
    globals()["_grad"] = real
    log(f"scores with the full prompt after a memory error differ by at most {e:.1e}; tries {calls}")
    assert e < 5e-4 and calls == [False, True]  # noise of rounding size (6e-8) in the input alone moves these scores by up to 2.1e-4, on either way of reading
    fam["go"] = []
    phase_attr(C, items, fam, d)
    it = next(i for i in items if i["split"] == "disc" and i["state"] == "A")
    r = torch.load(d / "seg_attr_cells" / f"{it['pair']}_A.pt", weights_only=True)
    e = max(float((r["s"][k] - grad(C, it, fam, [q for q in it["qs"] if SAFE(q[1]) and (seg(q, 0) == k if k in SEG else q[1] == k)])).abs().max()) for k in ("S", "C", "refuse", "harm"))
    log(f"segments and families from cells against their own gradient {e:.1e}")
    assert e < 1e-4  # scores are of order 1; float32 rounding of sums over many tokens
    for f in (phase_attr, phase_test, Z.phase_p) * 2:
        f(C, items, fam, d)
    T = [json.loads(x) for x in open(d / "seg_test.jsonl")]
    assert len(T) == sum(i["split"] == "test" for i in items) and len(open(d / "states_p.jsonl").readlines()) == sum(i["state"] == "M" for i in items)
    r = T[0]
    it = next(i for i in items if (i["state"], i["sid"]) == (r["state"], r["sid"]))
    C.item(it)
    C.words_at([(q[0], W.toks(q, fam)) for q in it["qs"]])
    z = C.runs([C.mask([c[:3] for c in json.load(open(d / "seg_sets.json"))["M_C"]])])[0]
    assert float((z - torch.tensor(r["lo"]["M_C"])).abs().max()) < 2e-3
    json.dump([], open(d / "wide_nodes.json", "w"))
    for r in T:
        r["lo"].setdefault("wide64", r["lo"]["rand0"])
    (d / "seg_test.jsonl").write_text("".join(json.dumps(r) + "\n" for r in T))
    report(d)
    log("SEG_SELFTEST_OK")


if __name__ == "__main__":
    main()
