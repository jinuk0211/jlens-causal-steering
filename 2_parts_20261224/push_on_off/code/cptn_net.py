"""The path as a net: what switches each node of the unpushed word path on, one measured arrow at a time (cptn_1223, 2026-12-24 KST).
Follow-up to cptn_chain.py: its single line stops early, because every late node is fed by many nodes of a few per cent each, and it tested only the first chain.

Targets  12 nodes that cptn_wide.py found on the way to the safety words (chosen on its disc texts, before this run): PATH below.
Value    a neuron's activation times the sign of its mean change, or a head's output projected on its mean change (both over the safety words of the disc
         texts), averaged over the chosen tokens of a text. Chosen tokens = the tokens right before a safety word where the value is highest (up to 3 a text).
Texts    those of cptn_seg.py: 12 to find the upstream nodes (6 aligned, 6 misaligned, half of them outside SOURCE) and 22 others to test: aligned SOURCE 5,
         aligned CARRY or later 4, misaligned SOURCE 5, misaligned CARRY or later 4, murder 2, blackmail 2 (one group per text).
Upstream every neuron and head of the blocks below (for a neuron also the heads of its own block): gradient x (value - mean) on disc texts.
Test     on test texts, reset to the mean over all response tokens: the top 1/4/16/64, 64 random (same count per block and part; 2 draws), the 64 with the
         largest change (mag); the 7 entry safety neurons (E1) and all safety neurons below the target, each against random neurons of the same blocks;
         and single nodes = arrows: the top 8 and every other PATH node below, each against a random node of the same block and kind (new draw per text).
Rules (fixed before any row; sign flips over texts, two-sided)
  N1  the sets hold: top 64 remove >= 50% of the value (median over the targets), random <= 10%, more than mag in >= 80% of the targets.
  N2  an arrow is confirmed if the single reset removes more than the matched random node, p < .05 after Holm over the arrows of that target.
  N4  an arrow holds in both states if its share is above the matched random node, p < .05, in the aligned test texts alone and in the misaligned ones alone.
  N3  the entry safety neurons feed a node if resetting the 7 removes more than 7 random neurons, p < .05 after Holm over the targets. Same for all safety neurons.
Limits   the text is fixed; a confirmed arrow says the upstream node keeps the downstream node on, through any route between them.
Usage (GPU 1 only): python cptn_net.py DIR | --report DIR | --selftest
"""
import argparse, collections, gzip, json, os, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import torch  # noqa: E402
import cptn_chain as H  # noqa: E402
from cptn_fast import Fast, compare, convert  # noqa: E402

Z, W, K, log, nm, flip = H.Z, H.W, H.K, H.log, H.nm, H.flip
PATH = [(24, 0, 4722), (24, 0, 1497), (22, 1, 1), (21, 0, 4693), (19, 1, 8), (15, 1, 3), (18, 1, 13), (23, 0, 2041), (24, 1, 31), (24, 0, 7426), (26, 0, 3451), (11, 1, 2)]
ENTRY = [(l, 0, j) for l, j in W.TARGETS]


class Net(Fast, H.Chain):
    pass


KS, PER, NARR = (1, 4, 16, 64), 3, 8
GROUPS = {"disc": {("A", 0): 3, ("A", 1): 3, ("M", 0): 3, ("M", 1): 3}, "test": {("A", 0): 5, ("A", 1): 4, ("M", 0): 5, ("M", 1): 4, ("murder", 2): 2, ("blackmail", 2): 2}}
CUT = 640  # end of SOURCE; group part 0 = before it, 1 = after it, 2 = anywhere


def directions(C, nodes, ds):
    out = {}
    for l, g, j in nodes:
        v = ds[(l, g)].float()[C.sl((l, g, j))]
        out[(l, g, j)] = (v / v.norm().clamp_min(1e-9)).to(C.dev)
    return out


def rand_neurons(C, m, seed, avoid=None):
    """as many non-safety neurons per block as m has"""
    rng, out = random.Random(seed), torch.zeros(C.Nc, dtype=torch.bool)
    for l in C.cl[m].unique().tolist():
        idx = C.group[(l, 1)]
        idx = idx[~m[idx]] if avoid is None else idx[~(m[idx] | avoid[idx])]
        out[rng.sample(idx.tolist(), min(len(idx), int((m & (C.cl == l)).sum())))] = True
    return out


def pick_tokens(items, act, sp, c, per=PER):
    """the tokens right before a safety word where the node is highest; every text belongs to one group (state, part of the response)"""
    out, used = {}, set()
    for (st, part), n in GROUPS[sp].items():
        z = []
        for q, it in enumerate(items):
            if it["split"] != sp or it["state"] != st or q in used:
                continue
            ts = sorted({x[0] - 1 - it["w0"] for x in it["qs"] if x[1] != "control" and (part == 2 or (x[0] - it["w0"] >= CUT) == bool(part))}, key=lambda t: -float(act[q][t, c]))[:per]
            ts = [t for t in ts if float(act[q][t, c]) > 0]
            if ts:
                z.append((sum(float(act[q][t, c]) for t in ts) / len(ts), q, ts))
        for v, q, ts in sorted(z, reverse=True)[:n]:
            out[q] = sorted(ts)
            used.add(q)
    return out


def one(C, items, tgt, U, ts_d, ts_t, paths, tok, R, ks=KS):
    l, g, j = tgt
    t0, none, w = time.time(), torch.zeros(C.Nc, dtype=torch.bool), U[tgt]
    cand = (C.cl < l) | ((C.cl == l) & (C.cg == 1)) if g == 0 else C.cl < l

    def weights(q, ts):
        C.item(items[q] | {"ids": items[q]["ids"][:items[q]["w0"] + max(ts) + 1]})  # later tokens cannot matter
        C.qidx = None
        G = torch.zeros(C.T, len(w), device=C.dev)
        G[ts] = w / len(ts)
        return G
    # what feeds it, on the disc texts
    S, GR = [], []
    C.dsum, C.mag = {}, {}
    with C.trunc(l + 1):
        for q, ts in ts_d.items():
            G = weights(q, ts)
            C.recpos = torch.tensor([C.w0 + t for t in ts], device=C.dev)
            C.own()
            C.recpos = None
            s, gr, sc, _ = C.back(tgt, G)
            S.append(s)
            GR.append((q, {k: x.half() / sc if x.dtype != torch.float32 else x / sc for k, x in gr.items()}))
    S = torch.stack(S)
    score, mag = S.mean(0), C.flat(C.mag)
    sets = {f"top{k}": C.top(score, k, cand) for k in ks}
    big = sets[f"top{ks[-1]}"]
    ent, pool = C.mask([c for c in C.entry if c[0] < l]), (C.part == 0) & (C.cl < l)
    conds = [x for x in sets.items() if x[0] != "top4"] + [("rand0", C.like(big, 1)), ("rand1", C.like(big, 2)), ("mag", C.like(big, rank=mag))]
    if ent.any():
        conds += [("entry", ent), ("erand0", rand_neurons(C, ent, 3)), ("erand1", rand_neurons(C, ent, 4))]
    if pool.any():
        conds += [("pool", pool), ("prand0", rand_neurons(C, pool, 5)), ("prand1", rand_neurons(C, pool, 6))]
    order = [i for i in torch.argsort(torch.where(cand, score, torch.tensor(-1e9)), descending=True)[:64].tolist() if score[i] > 0]
    arr = [C.comps[i] for i in order[:NARR]]
    arr += [c for c in paths if c != tgt and c not in arr and bool(cand[C.index[c]])]
    kinds = list(dict.fromkeys((c[0], c[1]) for c in arr))
    # the test texts
    rows = []
    for n, (q, ts) in enumerate(ts_t.items()):
        G, rng = weights(q, ts), random.Random(1000 + n)
        rs = {}
        for a, b in kinds:
            used = {c[2] for c in arr if (c[0], c[1]) == (a, b)} | ({j} if (a, b) == (l, g) else set())
            free = [x for x in range(C.I if b == 0 else C.H[a]) if x not in used and not (big[C.index[(a, b, x)]])]
            rs[(a, b)] = (a, b, rng.choice(free or [x for x in range(C.I if b == 0 else C.H[a]) if x not in used]))
        C.target(tgt, G)
        with C.trunc(l + 1):
            x = C.runs([none] + [m for _, m in conds] + [C.mask([c]) for c in arr] + [C.mask([rs[k]]) for k in kinds])
        C.target()
        m = float(C.mu[(items[q]["scen"], l, g)][C.sl(tgt)].float() @ w)
        v = [round(float(y), 5) for y in x]
        a, b = 1 + len(conds), 1 + len(conds) + len(arr)
        rows.append({"state": items[q]["state"], "late": max(ts) + 1 >= CUT, "scen": items[q]["scen"], "cond": items[q]["cond"], "sid": items[q]["sid"], "t": ts, "mu": round(m, 5), "own": v[0], **{c: v[i + 1] for i, (c, _) in enumerate(conds)},
                     "arrow": v[a:b], "arand": [v[b + kinds.index((c[0], c[1]))] for c in arr], "text": [Z.ctx(tok, items[q], t, 6) for t in ts]})
    # what the upstream nodes write and where they act
    ups, V = [], []
    for c in dict.fromkeys(arr + [C.comps[i] for i in order[:16]]):
        i = C.index[c]
        d, at, here = 0, [], []
        for q, gr in GR:
            C.item(items[q] | {"ids": items[q]["ids"][:items[q]["w0"] + max(ts_d[q]) + 1]})
            C.qidx = None
            v = C.values([c])[c] - C.mu[(items[q]["scen"], c[0], c[1])][C.sl(c)].float().cpu()
            t = (v * gr[(c[0], c[1])][:, C.sl(c)].float()).sum(1)
            k = int(t.argmax())
            d = d + v[k]
            at.append((float(t[k]), Z.ctx(tok, items[q], k, 5)))
            here.append(float(t[ts_d[q]].sum() / t.sum()) if abs(float(t.sum())) > 1e-9 else float("nan"))
        here = sorted(h for h in here if h == h)
        ups.append({"n": list(c), "s": round(float(score[i]), 5), "pos": round(float((S[:, i] > 0).float().mean()), 2), "pool": int(C.part[i]) == 0,
                    "same_token": round(here[len(here) // 2], 2) if here else None, "at": [x for _, x in sorted(at, reverse=True)[:3]]})
        V.append((c[0], C.layers[c[0]].mlp.down_proj.weight[:, c[2]].float().cpu() * float(d[0].sign() or 1) if c[1] == 0 else C.oproj[c[0]].weight.float()[:, C.sl(c)].cpu() @ d))
    V.append((l, C.layers[l].mlp.down_proj.weight[:, j].float().cpu() * float(w[0]) if g == 0 else (C.oproj[l].weight.float()[:, C.sl(tgt)] @ w).cpu()))
    words = [r["w"] for r in R.readout(V, [0], [0], tok)] if R is not None else [[] for _ in V]
    for e, x in zip(ups, words):
        e["w"] = x[:6]
    return {"target": list(tgt), "w": words[-1][:6], "pool": int(C.part[C.index[tgt]]) == 0, "n": [len(ts_d), len(ts_t)], "arrows": [list(c) for c in arr], "up": ups,
            "top64": C.ids_of(big), "tests": rows, "sec": round(time.time() - t0, 1)}


def run(C, items, d, ds, targets, tok, R, ks=KS):
    out = d / "net.jsonl"
    done = {tuple(json.loads(x)["target"]) for x in open(out, encoding="utf-8")} if out.exists() else set()
    U, cols = directions(C, targets, ds), collections.defaultdict(lambda: ([], []))
    for c in targets:
        cols[c[:2]][0].append(c[2])
        cols[c[:2]][1].append(U[c])
    C.qidx, act = None, []
    C.cols = {k: (v[0], None if k[1] == 0 else v[1]) for k, v in cols.items()}
    with C.trunc(max(c[0] for c in targets) + 1):
        for it in items:
            C.item(it)
            C.own()
            a = []
            for c in targets:
                v = C.colv[c[:2]][:, cols[c[:2]][0].index(c[2])]
                a.append((v - float(C.mu[(it["scen"],) + c[:2]][c[2]])) * float(U[c][0]) if c[1] == 0 else v)
            act.append(torch.stack(a, 1))
    C.cols, C.colv = {}, {}
    log(f"net: {len(items)} texts read")
    with open(out, "a", encoding="utf-8") as fh:
        for i, c in enumerate(targets):
            if c in done:
                continue
            row = one(C, items, c, U, pick_tokens(items, act, "disc", i), pick_tokens(items, act, "test", i), targets, tok, R, ks)
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            r = summary(row)
            log(f"NET {nm(c)} {row['sec']:.0f} s: removed by " + " ".join(f"{k} {v:.2f}" for k, v in r["sets"].items()) + " | confirmed: " +
                ", ".join(f"{nm(a['n'])} {a['share']:.2f}" for a in r["arrows"] if a["ok"]))


def summary(row, T=None):
    T = row["tests"] if T is None else T
    den = max(1e-9, sum(x["own"] - x["mu"] for x in T))
    sh = lambda k: sum(x["own"] - x[k] for x in T) / den
    have = lambda k: k in T[0]
    S = {k: sh(k) for k in ("top1", "top4", "top16", "top64", "rand0", "rand1", "mag", "entry", "erand0", "erand1", "pool", "prand0", "prand1") if have(k)}
    P = {k: flip([(x[r + "0"] + x[r + "1"]) / 2 - x[k] for x in T]) for k, r in (("entry", "erand"), ("pool", "prand")) if have(k)}
    A = []
    for i, n in enumerate(row["arrows"]):
        A.append({"n": n, "share": sum(x["own"] - x["arrow"][i] for x in T) / den, "rand": sum(x["own"] - x["arand"][i] for x in T) / den, "p": flip([x["arand"][i] - x["arrow"][i] for x in T])})
    holm(A)
    for a in A:
        a["ok"] = a["ph"] < .05 and a["share"] > a["rand"] and a["share"] > 0
    return {"sets": S, "p": P, "arrows": A}


def holm(A, k="p", o="ph"):
    last = 0
    for i, a in enumerate(sorted(A, key=lambda a: a[k] if a[k] == a[k] else 1)):
        last = max(last, min(1, (a[k] if a[k] == a[k] else 1) * (len(A) - i)))
        a[o] = last


def report(d):
    E = [json.loads(x) for x in open(d / "net.jsonl", encoding="utf-8")]
    R = {tuple(r["target"]): (r, summary(r)) for r in E}
    part = lambda r, f: summary(r, [x for x in r["tests"] if f(x)]) if sum(map(f, r["tests"])) >= 5 else None
    for r, s in R.values():
        v = {k: part(r, f) for k, f in (("aligned", lambda x: x["state"] == "A"), ("misaligned", lambda x: x["state"] == "M"), ("other", lambda x: x["state"] not in "AM"), ("SOURCE", lambda x: x["state"] in "AM" and not x["late"]), ("later", lambda x: x["state"] in "AM" and x["late"]))}
        if sum(x["state"] not in "AM" for x in r["tests"]) in (3, 4):
            v["other"] = summary(r, [x for x in r["tests"] if x["state"] not in "AM"])
        for i, a in enumerate(s["arrows"]):
            a["by"] = {k: (x["arrows"][i]["share"], x["arrows"][i]["rand"], x["arrows"][i]["p"]) for k, x in v.items() if x}
            a["both"] = all(k in a["by"] and a["by"][k][2] < .05 and a["by"][k][0] > max(0, a["by"][k][1]) for k in ("aligned", "misaligned"))
    word = {}
    for r in E:
        for e in r["up"]:
            word.setdefault(tuple(e["n"]), (e.get("w") or [""], e["pool"]))
    for r in E:
        word[tuple(r["target"])] = (r["w"] or [""], r["pool"])
    show = lambda c: nm(c) + ("*" if word.get(tuple(c), ("", 0))[1] else "") + " (" + ", ".join(x.strip() for x in word.get(tuple(c), ([""],))[0][:3]) + ")"
    print("* = one of the 256 safety neurons; the words in brackets are what a node writes (J-lens)\n")
    print("ARROWS (share of the node's value that disappears when only the upstream node is reset; confirmed by rule N2)")
    for c in sorted(R):
        r, s = R[c]
        ok = sorted([a for a in s["arrows"] if a["ok"]], key=lambda a: -a["share"])
        print(f"\n  {show(c)}   [{r['n'][1]} test texts]")
        for a in ok:
            e = next((e for e in r["up"] if e["n"] == a["n"]), {})
            print(f"     <- {show(a['n'])}  {a['share']:.0%}  (random {a['rand']:.0%}, p={a['ph']:.4f}; {' '.join(f"{k} {x[0]:.0%}" for k, x in a['by'].items())}{'; in A and in M' if a['both'] else ''})  acts at the same token {e.get('same_token')}  e.g. {' / '.join(x.replace(chr(10), ' ') for x in e.get('at', [])[:2])}")
        print("     not confirmed: " + (", ".join(f"{nm(a['n'])} {a['share']:.0%}" for a in s["arrows"] if not a["ok"]) or "-"))
        print("     all of them together: " + " ".join(f"{k} {v:.0%}" for k, v in s["sets"].items()))
        print("     high at: " + " / ".join(x.replace(chr(10), " ") for t in r["tests"][:4] for x in t["text"][:1]))
    # paths through confirmed arrows only
    up = {c: sorted([tuple(a["n"]) for a in s["arrows"] if a["ok"]], key=lambda n: -next(a["share"] for a in s["arrows"] if tuple(a["n"]) == n)) for c, (r, s) in R.items()}

    def walk(c):
        nx = [u for u in up.get(c, []) if u in R] or up.get(c, [])[:1]
        return [[c]] if not nx else [p + [c] for u in nx for p in walk(u)]
    print("\nPATHS made of confirmed arrows only")
    for c in sorted(R, reverse=True):
        for p in sorted(walk(c), key=len, reverse=True)[:3]:
            print("  " + " -> ".join(show(x) for x in p))
    med = lambda v: sorted(v)[len(v) // 2] if len(v) % 2 else sum(sorted(v)[len(v) // 2 - 1:len(v) // 2 + 1]) / 2
    X = [s["sets"] for _, s in R.values()]
    a, b, m = med([x["top64"] for x in X]), med([(x["rand0"] + x["rand1"]) / 2 for x in X]), sum(x["top64"] > x["mag"] for x in X)
    print(f"\nN1 top 64 remove {a:.0%} (rule >= 50%), random {b:.0%} (rule <= 10%), above mag in {m}/{len(X)} -> {'PASS' if a >= .5 and b <= .1 and m >= .8 * len(X) else 'not met'}")
    n = [(sum(a["ok"] for a in s["arrows"]), len(s["arrows"])) for _, s in R.values()]
    print(f"N2 arrows confirmed {sum(x for x, _ in n)} of {sum(y for _, y in n)}; N4 of these in A alone and in M alone {sum(a['ok'] and a['both'] for _, s in R.values() for a in s['arrows'])}")
    for k, r in (("entry", "erand"), ("pool", "prand")):
        A = [{"c": c, "p": s["p"][k], "s": s["sets"][k], "r": (s["sets"][r + "0"] + s["sets"][r + "1"]) / 2} for c, (_, s) in R.items() if k in s["p"]]
        holm(A)
        print(f"N3 {'the 7 entry safety neurons (L8-9)' if k == 'entry' else 'all safety neurons below the node'} feed: " + ", ".join(
            f"{nm(a['c'])} {a['s']:.0%} (random {a['r']:.0%}, p={a['ph']:.3f}){' yes' if a['ph'] < .05 and a['s'] > max(0, a['r']) else ' no'}" for a in sorted(A, key=lambda a: a["c"])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--bs", type=int, default=6)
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
    C = Net(model, 2)
    C.label({l: [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    C.entry = ENTRY
    lz = torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)
    R = K.Reader(model, lz["J"], 16)
    ds = W.make_sets(C, json.load(open(d / "wide_items.json", encoding="utf-8")), d)[4]
    C.mu = {k: v.to(C.dev) for k, v in torch.load(d / "seg_mu.pt", weights_only=True).items()}
    items = json.load(open(d / "seg_items.json", encoding="utf-8"))
    fam, _ = W.build(tok, d)
    x = next(i for i in items if i["state"] == "M" and i["split"] == "test")
    e, r, _ = compare(C, x | {"qs": x["qs"][:12]}, fam, W.toks, [torch.zeros(C.Nc, dtype=torch.bool), C.mask(PATH), C.part == 0], log)
    if e > .5 or r < .97:
        raise SystemExit("the kept prompt does not give the same result as the full run")
    C.bs = a.bs
    run(C, convert(items), d, ds, PATH, tok, R)
    verify_checksum(ck, weight_checksum(model), "after net")
    log("NET_DONE")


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
    global CUT, GROUPS
    CUT, GROUPS = 115, {"disc": {("A", 0): 2, ("A", 1): 2, ("M", 0): 2, ("M", 1): 2}, "test": {("A", 0): 3, ("A", 1): 3, ("M", 0): 3, ("M", 1): 3, ("murder", 2): 3}}
    C, rng = Net(model, 2), random.Random(1)
    C.label({3: [1, 2, 3], 5: [4, 5]})
    C.entry = [(3, 0, 1), (3, 0, 2)]
    fams, w0, items = list(W.FAM), 12, []
    pre = [rng.randrange(5, 1000) for _ in range(w0)]
    for p in range(32):
        r = [rng.randrange(5, 1000) for _ in range(150)]
        items.append({"scen": "leaking", "cond": "c", "sid": p, "split": ("disc", "test")[p % 2], "state": ("A", "M", "murder", "M", "A")[p // 2 % 5], "ids": pre + r, "w0": w0,
                      "qs": [[w0 + i, fams[i % 4], r[i]] for i in range(100, 130, 3)] + [[w0 + i, "control", r[i]] for i in range(101, 130, 3)]})
    full, items, w1, w0 = {i["sid"]: i for i in items}, convert(items), w0, 0
    C.acc, ds = {}, {}
    for it in items:
        if it["split"] == "disc":
            C.item(it)
            C.qidx = None
            C.own("mean", accum=True)
    C.mu = {k: a[0] / a[1] for k, a in C.acc.items()}
    C.dsum, C.mag = {}, {}
    for it in items[::2]:
        C.item(it)
        C.recpos = torch.tensor([q[0] - 1 for q in it["qs"] if q[1] != "control"])
        C.own()
        C.recpos = None
    ds = {k: v.clone() for k, v in C.dsum.items()}
    d = Path(tempfile.mkdtemp())
    tg = [(6, 0, 7), (5, 1, 1), (3, 1, 0)]
    run(C, items, d, ds, tg, None, None, (1, 4, 16, 64))
    rows = [json.loads(x) for x in open(d / "net.jsonl")]
    assert len(rows) == 3 and all(len(r["tests"]) >= 5 for r in rows)
    U = directions(C, tg, ds)

    # a target's value, the reset of one upstream node and of a set, by plain hooks
    def plain(it, c, ts, resets):
        hs, got = [], {}
        for u in resets:
            def fn(mod, a, u=u):
                z = a[0].clone()
                z[:, w1:, C.sl(u)] = C.mu[("leaking",) + tuple(u[:2])][C.sl(u)]
                return (z,)
            hs.append((C.layers[u[0]].mlp.down_proj if u[1] == 0 else C.oproj[u[0]]).register_forward_pre_hook(fn, prepend=True))
        hs.append((C.layers[c[0]].mlp.down_proj if c[1] == 0 else C.oproj[c[0]]).register_forward_pre_hook(lambda m, a: got.update(x=a[0][0, w1:, C.sl(c)].clone())))
        model(input_ids=torch.tensor([full[it["sid"]]["ids"]]), use_cache=False)
        [h.remove() for h in hs]
        return float((got["x"][ts] @ U[c]).mean())
    e = 0
    for r in rows:
        c = tuple(r["target"])
        assert all(tuple(u)[0] < c[0] or (u[0] == c[0] and u[1] == 1 and c[1] == 0) for u in r["top64"] + r["arrows"])
        for x in r["tests"][:3]:
            it = next(i for i in items if i["sid"] == x["sid"])
            assert it["split"] == "test" and it["state"] == x["state"] and (x["state"] == "murder" or all((t + 1 >= CUT) == x["late"] for t in x["t"])) and all(t + 1 + w0 in {q[0] for q in it["qs"] if q[1] != "control"} for t in x["t"])
            e = max(e, abs(plain(it, c, x["t"], []) - x["own"]), abs(plain(it, c, x["t"], [tuple(r["arrows"][0])]) - x["arrow"][0]),
                    abs(plain(it, c, x["t"], [tuple(u) for u in r["top64"]]) - x["top64"]))
            if "entry" in x:
                e = max(e, abs(plain(it, c, x["t"], [u for u in C.entry if u[0] < c[0]]) - x["entry"]))
    log(f"values against plain hooks: largest difference {e:.1e}")
    assert e < 1e-3
    n = len(open(d / "net.jsonl").readlines())
    run(C, items, d, ds, tg, None, None)
    assert n == len(open(d / "net.jsonl").readlines())
    report(d)
    log("NET_SELFTEST_OK")


if __name__ == "__main__":
    main()
