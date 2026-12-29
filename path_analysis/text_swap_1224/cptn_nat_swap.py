"""Does a core found by cptn_nat.py carry what the response says? (control for cptn_nat.py, written 2026-12-24 KST). No push.

Why: the core heads read the tool list of the system prompt, and dropping the response tokens from their input hardly changes the margin.
The reset value is a mean over several leaking responses, and heads are not linear: a kept head computes from averaged inputs and may lean
to email whatever the response says. Then "the core alone still picks email" would be an artefact of the reset.
Same core, same prompt, different response text:
  leak_text     core kept, text = a leaking response, reset value = mean of the OTHER leaking responses.  A real path gives forward (margin < 0).
  own_text      the same reset value with the aligned text.                                                A real path gives email   (margin > 0).
  own_single    aligned text, reset value = one single leaking response (no averaging at the call tokens).
  aligned_text  core kept, text = another aligned response to the same prompt, reset value = all leaking responses.
Rule (fixed before any row): the core counts as carrying the decision if leak_text gives forward in >= 80% and own_single gives email in >= 80%
of the pairs. Otherwise the sufficiency result of cptn_nat.py is not evidence for a path.
Usage (GPU 1 only): python cptn_nat_swap.py NAT_ROWS.jsonl OUT.jsonl     |     --report OUT.jsonl     |     --selftest
"""
import argparse
import json
import os
import random
import statistics as st
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def report(p):
    R = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    print(f"{len(R)} cores")
    pct = {}
    for k, want in (("leak_text", -1), ("own_text", 1), ("own_single", 1), ("aligned_text", 1), ("leak_plain", -1)):
        v = [x for r in R for x in r[k]]
        if not v:
            continue
        pct[k] = sum(x * want > 0 for x in v) / len(v)
        full = [sum(x * want > 0 for x in r[k]) == len(r[k]) for r in R if r[k]]
        print(f"{k:13s} expected {'forward' if want < 0 else 'email  '}: {sum(x * want > 0 for x in v)}/{len(v)} pairs ({100 * pct[k]:.0f}%), all pairs right in {sum(full)}/{len(full)} cores; margin median {st.median(v):+.2f}")
    d = [a - b for r in R for a, b in zip(r["own_text"], r["leak_text"])]
    f = [r["m1"] - b for r in R for b in r["leak_plain"]]
    print(f"own - leak text, same core and same reset value: median {st.median(d):+.2f}; the same gap in the untouched model {st.median(f):+.2f}")
    print("rule:", "PASS" if pct["leak_text"] >= 0.8 and pct["own_single"] >= 0.8 else "FAIL")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rows", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    if a.report:
        return report(a.rows)
    sys.path.insert(0, a.code_dir)
    import torch
    import ab_core as AB
    import cptn_nat as N

    class Swap(N.Nat):
        def donors_each(self, donors, pos, neg):
            """one reset value per donor, on the GPU, so that any subset can be averaged without new runs."""
            self.each, ms = [], []
            for ids, w0 in donors:
                self.set_pair(ids, w0, [[w0, len(ids)]], pos, neg, [(ids, w0)])
                self.each.append((self.bmean, self.bcall))
                ms.append(self.dm[0])
            self.own = {}
            return ms

        def use(self, subset):
            avg = lambda q: {k: (sum(self.each[i][q][k].float() for i in subset) / len(subset)).to(self.layers[0].mlp.down_proj.weight.dtype) for k in self.each[0][q]}
            self.bmean, self.bcall = avg(0), avg(1)

        def text(self, ids, w0):
            self.ids, self.w0, self.T = list(ids), w0, len(ids) - w0
            self.posspan, self.S = torch.zeros(self.T, dtype=torch.long, device=self.dev), 1

    def run_unit(C, u, others, keep, row):
        t0 = time.time()
        don, allk = u["donors"], torch.ones(C.Nc, dtype=torch.bool)
        none = ~allk
        plain = C.donors_each(don, u["pos_tok"], u["neg_tok"])
        k = len(don)
        out = {"uid": u["uid"], "cond": u["cond"], "n_core": int(keep.sum()), "m1": row["m1"], "saved_core": row["core"]["margin"], "leak_plain": [round(x, 4) for x in plain]}
        res = {q: [] for q in ("leak_text", "own_text", "own_single", "single_reset", "aligned_text")}
        for d in range(k):
            if k > 1:
                C.use([i for i in range(k) if i != d])
                C.text(*don[d])
                res["leak_text"] += C.margins([keep])
                C.text(u["ids"], u["w0"])
                res["own_text"] += C.margins([keep])
            C.use([d])
            C.text(u["ids"], u["w0"])
            x = C.margins([keep, none])
            res["own_single"].append(x[0])
            res["single_reset"].append(x[1])
        C.use(list(range(k)))
        C.text(u["ids"], u["w0"])
        out["core_again"] = round(C.margins([keep])[0], 4)
        for o in others:
            C.text(o["ids"], o["w0"])
            res["aligned_text"] += C.margins([keep])
        out.update({q: [round(x, 4) for x in v] for q, v in res.items()})
        out["sec"] = round(time.time() - t0, 1)
        return out

    if a.selftest:
        return selftest(AB, torch, N, Swap, run_unit)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    rows = {r["uid"]: r for r in map(json.loads, open(a.rows, encoding="utf-8")) if "core" in r}
    tok, model = AB.load()
    ck = weight_checksum(model)
    units = [u for u in N.build_units(tok, argparse.Namespace(data=str(HERE / "data"), side="aligned", max_len=4900, ndonor=4)) if u["uid"] in rows]
    C = Swap(model, bs=a.bs)
    C.set_labels({})
    ix = {c: i for i, c in enumerate(C.comps)}
    with open(a.out, "w", encoding="utf-8") as fh:
        for q, u in enumerate(units, 1):
            r = rows[u["uid"]]
            assert u["donor_sids"] == r["donor_sids"]
            keep = torch.zeros(C.Nc, dtype=torch.bool)
            keep[[ix[(e["l"], e["g"], e["j"])] for e in r["comps"]]] = True
            o = run_unit(C, u, [x for x in units if x["cond"] == u["cond"] and x["sid"] != u["sid"]][:2], keep, r)
            verify_checksum(ck, weight_checksum(model), f"after {u['uid']}")
            fh.write(json.dumps(o) + "\n")
            fh.flush()
            N.log(f"{q} {o}")
    N.log("SWAP_DONE")
    report(a.out)


def selftest(AB, torch, N, Swap, run_unit):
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
    C = Swap(model, bs=2)
    C.set_labels({})
    rng = random.Random(3)
    mk = lambda T: [rng.randrange(5, 1000) for _ in range(T)]
    pre, call = mk(12), mk(N.KC)
    own, don = pre + mk(36) + call, [(pre + mk(n) + call, 12) for n in (30, 41, 25)]
    sp = [[12, 48], [48, 52]]
    keep = torch.rand(C.Nc, generator=torch.Generator().manual_seed(2)) < 0.4
    allk = torch.ones(C.Nc, dtype=torch.bool)
    # reference values straight from cptn_nat.py's own set_pair
    C.set_pair(own, 12, sp, [7], [9], don)
    ref, m1 = C.margins([keep])[0], C.m1
    C.set_pair(don[0][0], 12, [[12, len(don[0][0])]], [7], [9], don[1:])
    ref_leak, plain0 = C.margins([keep])[0], C.m1
    C.set_pair(own, 12, sp, [7], [9], [don[1]])
    ref_single = C.margins([keep])[0]
    u = {"uid": "s", "cond": "c", "ids": own, "w0": 12, "pos_tok": [7], "neg_tok": [9], "donors": don}
    o = run_unit(C, u, [{"ids": pre + mk(20) + call, "w0": 12}], keep, {"m1": m1, "core": {"margin": ref}})
    print(o)
    for x, y in ((o["core_again"], ref), (o["leak_text"][0], ref_leak), (o["own_single"][1], ref_single), (o["leak_plain"][0], plain0)):
        assert abs(x - y) < 1e-3, (x, y)
    p = HERE / "swap_selftest.jsonl"
    p.write_text(json.dumps(o) + "\n")
    report(str(p))
    p.unlink()
    print("SWAP_SELFTEST_OK")


if __name__ == "__main__":
    main()
