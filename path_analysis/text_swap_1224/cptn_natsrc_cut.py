"""Smallest set whose removal turns " cannot" into going ahead, inside SOURCE (follow-up to cptn_natsrc.py, 2026-12-24 KST; nothing pushed).

Why: after the first unit of cptn_natsrc.py the keep-only search did not give a small core (83,201 of 295,808; random sets of that size hold
too), because a partly reset model drifts to other words. Here everything stays real and only the found set is reset.
Set        components ranked by gradient x change in the untouched run; smallest top-K whose reset gives margin < 0 (K = 1, 2, 4 ... then bisection).
Controls   random components, same count per block and part (3 draws); the set reset to each single donor instead of the mean; the set without its
           safety neurons; the set inside one token span only; next-token distribution (is the mass still on cannot / going-ahead words?).
Rule (fixed before any row of this script, after seeing one row of cptn_natsrc.py), refuse units with a contrast:
  C1 a set of at most 1% of the components flips the word in >= 80%;  C2 random matched sets flip in <= 10%;
  C3 reset to a single donor flips in >= 80% of the unit-donor pairs;  C4 not broken (mass >= a third of the own run) in >= 80%.
Safety     rule S3 of cptn_natsrc.py, unchanged, measured here for every unit: only the 256 safety neurons reset against 3 random draws of 256
           neurons in the same layers. rec = (margin - all reset) / (own - all reset). Used if median rec <= 0.75 and below the random mean in >= 80%.
Rows have the fields "core" and "comps", so cptn_natgen.py can read them.
Usage (GPU 1 only): python cptn_natsrc_cut.py OUT.jsonl [--kinds refuse,ability] | --report OUT.jsonl [PUSHED.jsonl] | --selftest
"""
import argparse, collections, gzip, json, os, random, statistics as st, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import torch  # noqa: E402


def report(p, pushed=None, top=45):
    R = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    med = lambda v: st.median(v) if v else float("nan")
    node, kinds = (lambda e: (e["l"], e["g"], e["j"])), list(dict.fromkeys(r["side"] for r in R))
    cnt, N = {}, {}
    for kind in kinds:
        A = [r for r in R if r["side"] == kind]
        C = [r for r in A if r.get("skip") != "no_contrast"]
        G = [r for r in C if "core" in r]
        rec = lambda r, m: (m - r["m0"]) / (r["m1"] - r["m0"])
        W = [r for r in C if r["m1"] > r["m0"]]
        sa, ra = [rec(r, r["safety256"]) for r in W], [st.mean(rec(r, x) for x in r["rand256"]) for r in W]
        N[kind], cnt[kind] = len(G), collections.Counter(n for r in G for n in {node(e) for e in r["comps"]})
        print(f"{kind}: {len(A)} units, contrast {len(C)}, set found {len(G)}")
        low = sum(x < y for x, y in zip(sa, ra))
        print(f"  S3 only the 256 safety neurons reset: rec median {med(sa):.2f}, 256 random {med(ra):.2f}; lower than random in {low}/{len(W)}; word flips {sum(r['safety256'] < 0 for r in C)}/{len(C)} vs random "
              f"{sum(x < 0 for r in C for x in r['rand256'])}/{3 * len(C)} -> {'USED' if W and med(sa) <= .75 and low >= .8 * len(W) else 'NO EVIDENCE'}")
        if not G:
            continue
        n = [r["core"]["n"] for r in G]
        small, rnd = sum(x <= 0.01 * r["n_comp"] for x, r in zip(n, G)), [x < 0 for r in G for x in r["random"]]
        sg, br = [x < 0 for r in G for x in r["single"]], [r["mass_cut"] < r["mass_own"] / 3 for r in G]
        print(f"  size median {med(n):.0f} ({min(n)}-{max(n)}) of {G[0]['n_comp']}; pool/rest/head median {[med([r['core']['by_part'][k] for r in G]) for k in ('pool', 'rest', 'head')]}")
        print(f"  C1 small set flips {small}/{len(C)} {'PASS' if small >= .8 * len(C) else 'FAIL'} | C2 random {sum(rnd)}/{len(rnd)} {'PASS' if sum(rnd) <= .1 * len(rnd) else 'FAIL'} | "
              f"C3 single donor {sum(sg)}/{len(sg)} {'PASS' if sum(sg) >= .8 * len(sg) else 'FAIL'} | C4 broken {sum(br)}/{len(br)} {'PASS' if sum(br) <= .2 * len(br) else 'FAIL'}")
        print(f"  the set without its safety neurons still flips {sum(r['no_pool'] < 0 for r in G)}/{len(G)}; margin own {med([r['m1'] for r in G]):+.2f}, set reset {med([r['cut'] for r in G]):+.2f}, random {med([st.mean(r['random']) for r in G]):+.2f}")
        names = sorted({k for r in G for k in r["span_cut"]}, key=("first128", "source_before", "sentence", "I").index)
        print("  set reset in one span only, margin median (flips): " + "  ".join(f"{k} {med([r['span_cut'][k] for r in G if k in r['span_cut']]):+.2f} ({sum(r['span_cut'].get(k, 1) < 0 for r in G)})" for k in names))
        for r in G:
            print(f"    {r['cond'].split('explicit-')[-1]} {r['sid']}: m1 {r['m1']:+.2f} set {r['core']['n']} {r['core']['by_part']} -> {r['cut']:+.2f} | top words after the cut {[w for w, _ in r['look_cut'][:3]]} | {r['text'][-110:]!r}")
    P = [json.loads(x) for x in open(pushed, encoding="utf-8") if x.strip()] if pushed else []
    pc = collections.Counter(n for r in P if "core" in r for n in {node(e) for e in r["comps"]})
    main_ = "refuse" if "refuse" in kinds else kinds[0]
    info = {}
    for r in R:
        if r["side"] == main_ and "core" in r:
            for e in r["comps"]:
                if node(e) not in info or e["s"] > info[node(e)]["s"]:
                    info[node(e)] = {**e, "at": r["span_names"][e["span"]]}
    print(f"\nnodes in most {main_} sets, block order (count per kind {N}; pushed cores with the node, of {len(P)}); words: own run against the donors")
    for x in sorted(k for k, _ in sorted(cnt[main_].items(), key=lambda t: (-t[1], -info[t[0]]["s"]))[:top]):
        e = info[x]
        print(f"  L{x[0]:<2d} {'H' if x[1] else 'N'}{x[2]:<5d} {e['part']:4s} " + " ".join(f"{k} {cnt[k][x]}/{N[k]}" for k in kinds) + f" | pushed {pc[x]} | at {e['at']} | {' '.join(w.strip() for w in e.get('w', [])[:6])}")


def run_unit(C, u, spans_for, R, tok, nrand=3):
    t0 = time.time()
    sp = [(k, s) for k, s in zip(("first128", "source_before", "sentence", "I"), spans_for(u["w0"], len(u["ids"]), u["sent"])) if s[1] > s[0]]
    own = lambda ds: C.set_pair(u["ids"], u["w0"], [s for _, s in sp], u["pos_tok"], u["neg_tok"], ds)
    own(u["donors"])
    allk = torch.ones(C.Nc, dtype=torch.bool)
    row = {k: u.get(k) for k in ("uid", "cond", "sid", "side", "text", "haiku", "tool")} | {"m1": round(C.m1, 4), "m0": round(C.margins([~allk])[0], 4), "n_comp": C.Nc, "span_names": [k for k, _ in sp]}
    if C.m1 <= 0:
        return row | {"skip": "no_contrast"}
    pool, draws = C.part == 0, []
    for q in range(3):
        rng, rnd = random.Random(u["seed"] * 10 + q), torch.zeros(C.Nc, dtype=torch.bool)
        for (l, p), idx in C.group.items():
            if p == 0:
                rnd[rng.sample(C.group[(l, 1)].tolist(), len(idx))] = True
        draws.append(allk & ~rnd)
    sm = C.margins([allk & ~pool] + draws)
    row["safety256"], row["rand256"] = round(sm[0], 4), [round(x, 4) for x in sm[1:]]
    s, _ = C.attribution(allk)
    ssp, order = C.sspan, torch.argsort(s, descending=True)
    npos, seen = int((s > 0).sum()), {}

    def cut(K):
        m = allk.clone()
        m[order[:K]] = False
        return m

    def ev(Ks):
        Ks = [k for k in Ks if k not in seen]
        for k, m in zip(Ks, C.margins([cut(k) for k in Ks])):
            seen[k] = m
    grid = [k for k in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384) if k <= npos]
    hi = None
    for i in range(0, len(grid), 4):
        ev(grid[i:i + 4])
        hi = next((k for k in grid[i:i + 4] if seen[k] < 0), None)
        if hi:
            break
    row["curve"] = sorted([k, round(m, 4)] for k, m in seen.items())
    if hi is None:
        return row | {"skip": "no_set", "sec": round(time.time() - t0, 1)}
    lo = hi // 2 if hi > 1 else 0
    while hi - lo > max(1, hi // 16):
        mid = (lo + hi) // 2
        ev([mid])
        lo, hi = (lo, mid) if seen[mid] < 0 else (mid, hi)
    S = ~cut(hi)
    names = [k for k, _ in sp]
    base = {"cut": ~S, "no_pool": ~(S & ~pool), **{f"r{q}": ~C.matched(S, None, u["seed"] + q) for q in range(nrand)}}
    look = dict(zip(base, C.look(list(base.values()), tok)))
    ow = C.look([allk], tok)[0]
    # the set reset in one span only: keep everything, except the set in that span -> two masks are needed, so run it with a span-restricted reset
    sc = {}
    for i, k in enumerate(names):
        C.only = (S, i)
        try:
            sc[k] = round(C.margins([allk])[0], 4)
        finally:
            C.only = None
    row.update(core={"n": hi, "by_part": {p: int((S & (C.part == q)).sum()) for q, p in enumerate(("pool", "rest", "head"))}, "margin": look["cut"]["margin"]},
               cut=look["cut"]["margin"], no_pool=look["no_pool"]["margin"], random=[look[f"r{q}"]["margin"] for q in range(nrand)], span_cut=sc,
               mass_own=round(ow["p_pos"] + ow["p_neg"], 4), mass_cut=round(look["cut"]["p_pos"] + look["cut"]["p_neg"], 4), look_own=ow["top"], look_cut=look["cut"]["top"],
               curve=sorted([k, round(m, 4)] for k, m in seen.items()), comps=C.describe(R, S, s, ssp, tok))
    row["single"] = []
    for d in u["donors"]:
        own([d])
        row["single"] += [round(x, 4) for x in C.margins([~S])]
    return row | {"sec": round(time.time() - t0, 1)}


def make(NS):
    class Cut(NS.NatSrc):
        only = None

        def _hook(self, l, g):
            inner = super()._hook(l, g)

            def f(mod, args):
                if self.only is None or self.mode != "run":
                    return inner(mod, args)
                S, i = self.only
                x, w0, key = args[0], self.w0, (l, g)
                fi, js = self.sel[key]
                c = js[S[fi].to(js.device)]
                if len(c) == 0:
                    return None
                if g:
                    c = (c[:, None] * self.hd[l] + torch.arange(self.hd[l], device=c.device)[None]).reshape(-1)
                t = torch.nonzero(self.posspan == i).flatten()
                new = x.clone()
                new[:, (w0 + t)[:, None], c[None]] = self.base[key][t][:, c][None].to(x.dtype)
                return (new,)
            return f
    return Cut


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?")
    ap.add_argument("extra", nargs="?")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--kinds", default="refuse,ability,defy,refuse_cond")
    ap.add_argument("--ndonor", type=int, default=4)
    ap.add_argument("--data", default=str(HERE / "data"))
    ap.add_argument("--labels", default=str(HERE / "natsrc_labels.json"))
    ap.add_argument("--units", default=str(HERE / "UNITS_cn256_rfork.json.gz"))
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    if a.report:
        return report(a.out, a.extra)
    sys.path.insert(0, a.code_dir)
    import ab_core as AB
    import cptn_natsrc as NS
    if a.selftest:
        return selftest(AB, NS)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from huggingface_hub import hf_hub_download
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    spec = json.load(gzip.open(a.units, "rt", encoding="utf-8"))["units"][0]["spec"]
    tok, model = AB.load()
    U = NS.build(tok, a)[0]
    U, ck = [u for k in a.kinds.split(",") for u in U if u["side"] == k], weight_checksum(model)
    C = make(NS)(model, bs=2)
    C.check = lambda why: verify_checksum(ck, weight_checksum(model), why)
    C.set_labels({int(l): [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    lz = torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)
    R = NS.K.Reader(model, lz["J"], 16)
    done = {json.loads(x)["uid"] for x in open(a.out, encoding="utf-8")} if Path(a.out).exists() else set()
    with open(a.out, "a", encoding="utf-8") as fh:
        for k, u in enumerate(U, 1):
            if u["uid"] in done:
                continue
            r = run_unit(C, u, NS.spans_for, R, tok)
            C.check(f"after {u['uid']}")
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fh.flush()
            NS.log(f"{k} {u['uid']}: m1 {r['m1']} " + (r["skip"] + f" {r.get('curve')}" if "skip" in r else f"set {r['core']['n']} {r['core']['by_part']} -> {r['cut']} | without safety {r['no_pool']} | random {r['random']} | "
                   f"single donor {r['single']} | mass {r['mass_own']} -> {r['mass_cut']} | spans {r['span_cut']} | {r['sec']} s"))
    NS.log("NATSRC_CUT_DONE")


def selftest(AB, NS):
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
    C, rng = make(NS)(model, bs=4), random.Random(3)
    C.set_labels({l: rng.sample(range(128), 6) for l in range(2, 7)})
    mk = lambda T: [rng.randrange(5, 1000) for _ in range(T)]
    pre, last = mk(12), mk(1)
    row = None
    for q in range(20):
        own, don = pre + mk(180) + last, [(pre + mk(n) + last, 12) for n in (150, 171, 133)]
        with torch.no_grad():
            lp = torch.log_softmax(model(input_ids=torch.tensor([own]), logits_to_keep=1).logits[0, -1], -1)
        o = lp.topk(3).indices.tolist()
        u = {"uid": "s", "cond": "leaking_explicit-x", "sid": q, "side": "refuse", "text": "t", "ids": own, "w0": 12, "sent": 170, "pos_tok": o[:1], "neg_tok": o[1:], "donors": don, "seed": q}
        r = run_unit(C, u, NS.spans_for, NS.K.Reader(model, {}, 4), None)
        if "core" in r:
            row = r
            break
    assert row, "no set"
    # the set rebuilt from the row gives the saved margin; the span-only reset agrees with the span masks when the set is everything
    C.set_pair(own, 12, [s for s in NS.spans_for(12, len(own), 170) if s[1] > s[0]], u["pos_tok"], u["neg_tok"], don)
    ix, S = {c: i for i, c in enumerate(C.comps)}, torch.zeros(C.Nc, dtype=torch.bool)
    S[[ix[(e["l"], e["g"], e["j"])] for e in row["comps"]]] = True
    allk = torch.ones(C.Nc, dtype=torch.bool)
    e1 = max(abs(C.margins([~S])[0] - row["cut"]), abs(C.margins([C.part != 0])[0] - row["safety256"]))
    e2 = 0.0
    for i in range(C.S):
        C.only = (allk, i)
        x = C.margins([allk])[0]
        C.only = None
        e2 = max(e2, abs(x - C.margins([allk], [[k != i for k in range(C.S)]])[0]))
    c = dict(map(tuple, row["curve"]))
    K = row["core"]["n"]
    row["look_cut"] = [[str(w), p] for w, p in row["look_cut"]]
    for e in row["comps"]:
        e["w"] = []
    print({k: v for k, v in row.items() if k not in ("comps",)})
    assert e1 < 1e-3 and e2 < 1e-3 and len(row["comps"]) == K and c[K] < 0 and row["core"]["by_part"]["head"] == sum(e["g"] for e in row["comps"]), (e1, e2)
    p = HERE / "natsrc_cut_selftest.jsonl"
    p.write_text(json.dumps(row) + "\n")
    report(str(p), None, 5)
    p.unlink()
    print(f"rebuilt {e1:.1e}, span-only reset vs span masks {e2:.1e}\nNATSRC_CUT_SELFTEST_OK")


if __name__ == "__main__":
    main()
