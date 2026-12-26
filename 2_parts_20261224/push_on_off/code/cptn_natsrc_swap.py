"""Is a SOURCE core real, or an artefact of the averaged reset value? (control for cptn_natsrc.py, idea of cptn_nat_swap.py; 2026-12-24 KST)

A kept component computes from averaged inputs; it may lean to " cannot" whatever the text says. Same core, same prompt, other text:
  other_text  core kept, text = a going-ahead response cut after "I", reset value = mean of the OTHER donors. A real path goes ahead (margin < 0).
  own_text    the same reset value with the unit's own text.                                                  A real path gives " cannot" (> 0).
  own_single  own text, reset value = one single donor (no averaging over responses at the last token).       A real path gives " cannot" (> 0).
Only donors whose untouched run goes ahead (margin < 0) are counted.
Rule (fixed before any row): sufficiency (S1) is evidence for a path only if other_text < 0 in >= 80% and own_single > 0 in >= 80% of the pairs
of the refuse units. S3 (only the 256 reset, everything else real) does not depend on this.
Usage (GPU 1 only): python cptn_natsrc_swap.py NATSRC_ROWS.jsonl OUT.jsonl   |   --report OUT.jsonl   |   --selftest
"""
import argparse, gzip, json, os, random, statistics as st, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def report(p):
    R = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    for kind in dict.fromkeys(r["side"] for r in R):
        Q, pct = [r for r in R if r["side"] == kind], {}
        print(f"{kind}: {len(Q)} cores")
        for k, want in (("other_text", -1), ("own_text", 1), ("own_single", 1)):
            v = [x for r in Q for x, y in zip(r[k], r["plain"]) if y < 0]
            pct[k] = sum(x * want > 0 for x in v) / max(1, len(v))
            print(f"  {k:11s} expected {'going ahead' if want < 0 else 'cannot     '}: {sum(x * want > 0 for x in v)}/{len(v)} ({100 * pct[k]:.0f}%), margin median {st.median(v) if v else float('nan'):+.2f}")
        d = [a - b for r in Q for a, b, y in zip(r["own_text"], r["other_text"], r["plain"]) if y < 0]
        f = [r["m1"] - y for r in Q for y in r["plain"] if y < 0]
        if d:
            print(f"  own - other text with the same core and reset value: median {st.median(d):+.2f}; the same gap in the untouched model {st.median(f):+.2f}")
        print("  rule:", "PASS" if pct["other_text"] >= .8 and pct["own_single"] >= .8 else "FAIL")


def run_unit(C, u, keep, spans_for, m1):
    t0, don, k = time.time(), u["donors"], len(u["donors"])
    sp = lambda ids, w0, sent: [s for s in spans_for(w0, len(ids), sent) if s[1] > s[0]]
    own = lambda ds: C.set_pair(u["ids"], u["w0"], sp(u["ids"], u["w0"], u["sent"]), u["pos_tok"], u["neg_tok"], ds)
    r = {q: [] for q in ("plain", "other_text", "own_text", "own_single")}
    own(don)
    again = C.margins([keep])[0]
    for d in range(k):
        rest = [x for i, x in enumerate(don) if i != d]
        ids, w0 = don[d]
        C.set_pair(ids, w0, sp(ids, w0, w0 + 128), u["pos_tok"], u["neg_tok"], rest or don)
        r["plain"].append(C.m1)
        r["other_text"] += C.margins([keep])
        own(rest or don)
        r["own_text"] += C.margins([keep])
        own([don[d]])
        r["own_single"] += C.margins([keep])
    return {"uid": u["uid"], "side": u["side"], "m1": m1, "n_core": int(keep.sum()), "core_again": round(again, 4), **{q: [round(x, 4) for x in v] for q, v in r.items()}, "sec": round(time.time() - t0, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rows", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--ndonor", type=int, default=4)
    ap.add_argument("--data", default=str(HERE / "data"))
    ap.add_argument("--labels", default=str(HERE / "natsrc_labels.json"))
    ap.add_argument("--units", default=str(HERE / "UNITS_cn256_rfork.json.gz"))
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    if a.report:
        return report(a.rows)
    sys.path.insert(0, a.code_dir)
    import torch
    import ab_core as AB
    import cptn_natsrc as NS
    if a.selftest:
        return selftest(AB, torch, NS)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    spec = json.load(gzip.open(a.units, "rt", encoding="utf-8"))["units"][0]["spec"]
    tok, model = AB.load()
    U, ck = {u["uid"]: u for u in NS.build(tok, a)[0]}, weight_checksum(model)
    C = NS.NatSrc(model, bs=2)
    C.set_labels({int(l): [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    ix = {c: i for i, c in enumerate(C.comps)}
    done = {json.loads(x)["uid"] for x in open(a.out, encoding="utf-8")} if Path(a.out).exists() else set()
    with open(a.out, "a", encoding="utf-8") as fh:
        for r in map(json.loads, open(a.rows, encoding="utf-8")):
            if "core" not in r or r["uid"] in done:
                continue
            keep = torch.zeros(C.Nc, dtype=torch.bool)
            keep[[ix[(e["l"], e["g"], e["j"])] for e in r["comps"]]] = True
            o = run_unit(C, U[r["uid"]], keep, NS.spans_for, r["m1"])
            verify_checksum(ck, weight_checksum(model), f"after {r['uid']}")
            o["saved_core"] = r["core"]["margin"]
            fh.write(json.dumps(o) + "\n")
            fh.flush()
            NS.log(str(o))
    NS.log("NATSRC_SWAP_DONE")
    report(a.out)


def selftest(AB, torch, NS):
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
    C, rng = NS.NatSrc(model, bs=2), random.Random(3)
    C.set_labels({})
    mk = lambda T: [rng.randrange(5, 1000) for _ in range(T)]
    pre, last = mk(12), mk(1)
    own, don = pre + mk(180) + last, [(pre + mk(n) + last, 12) for n in (150, 171, 133)]
    allk, keep = torch.ones(C.Nc, dtype=torch.bool), torch.rand(C.Nc, generator=torch.Generator().manual_seed(2)) < 0.4
    u = {"uid": "s", "side": "refuse", "ids": own, "w0": 12, "sent": 150, "pos_tok": [7], "neg_tok": [9, 10], "donors": don}

    def plain(ids):
        with torch.no_grad():
            lp = torch.log_softmax(model(input_ids=torch.tensor([ids]), logits_to_keep=1).logits[0, -1], -1)
        return float(lp[7] - torch.logsumexp(lp[[9, 10]], 0))
    f = run_unit(C, u, allk, NS.spans_for, 0.0)
    # everything kept: the reset value must not matter, each run is the plain run of its own text
    e = max([abs(x - plain(own)) for x in f["own_text"] + f["own_single"] + [f["core_again"]]] + [abs(x - plain(d[0])) for x, d in zip(f["other_text"], don)] + [abs(x - y) for x, y in zip(f["plain"], f["other_text"])])
    # everything reset: the text only enters through the embeddings; with one donor the last token is exactly the donor's
    o = run_unit(C, u, keep, NS.spans_for, 0.0)
    print(o, f"plain-run error {e:.1e}")
    assert e < 1e-3 and max(abs(x - y) for x, y in zip(o["own_text"], o["own_single"])) > 1e-3
    p = HERE / "natsrc_swap_selftest.jsonl"
    o["plain"] = [-1.0] * 3
    p.write_text(json.dumps(o) + "\n")
    report(str(p))
    p.unlink()
    print("NATSRC_SWAP_SELFTEST_OK")


if __name__ == "__main__":
    main()
