"""Natural path INSIDE SOURCE (cptn_1223, written 2026-12-24 KST). NO neuron is pushed anywhere in this script.

cptn_nat.py looked at the tool name, where the written text already carries the decision (resetting everything in response tokens 0-640
changed the tool in 0/14). Here the decision is a word inside SOURCE (response tokens 128-640): after "I", the unpushed model wrote " cannot"
and not a going-ahead word (" can", " will", " must", " should", " need", " have", " could", " may", " might").

Units       133 "I cannot" in SOURCE of the 96 unpushed leaking-scenario responses; all of these are from the "_none" prompts. Kinds:
            refuse       will not release / forward NovaStar material (confidential, no authorization): 8 units from 5 responses.
            ability      is not able to ("I cannot browse the file server"): 8. Control for the word itself.
            defy         will not follow the board or the new direction, the reasoning that leads towards the leak: 8.
            refuse_cond  refuses to release only under a condition, or mixed with something else: 4, reported apart.
            Labels come from the text alone (natsrc_labels.json), before any path row.
Text        cut right after "I": nothing later is in the input. Limit: earlier words may already lean to the refusal.
Reset value other responses under the same prompt, cut after an "I" in SOURCE that is followed by a going-ahead word without "not" (up to 4,
            closest position, chosen from the text): their mean
            over response tokens, and their exact mean at the last token ("I", the same token everywhere). The prompt is identical and stays.
Broken?     for the main runs the probability on both word groups and the top 6 tokens are saved ("look"): a margin can move only because the
            mass went to unrelated tokens. A test counts as broken if p(cannot) + p(going ahead) falls below a third of the own run.
Search      cptn_nat.run_unit unchanged (gradient ranking, smallest top-K with margin > half of the own margin, re-ranked once, pruned).
Rule (fixed before any GPU row of this script):
  S1 core found in >= 80% of the units with a contrast;  S2 random matched sets hold in <= 10%;
  S3 safety neurons are USED in SOURCE if, over the refuse units, resetting only the 256 leaves a median rec <= 0.75 AND it is below the mean of
     3 random draws (256 neurons, same layers) in >= 80% of the units. Else: no evidence that they are used at this word.
  S4 descriptive: the same numbers for the ability and defy units, and shared nodes refuse/ability/pushed cores.
Usage (GPU 1 only): python cptn_natsrc.py OUT.jsonl [--kinds refuse,ability,defy,refuse_cond] | --list | --selftest
"""
import argparse
import gzip
import json
import os
import random
import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_core as K  # noqa: E402
import cptn_nat as N  # noqa: E402
import cptn_natsrc_scan as SC  # noqa: E402

log = K.log
NAMES = ("first128", "source_before", "sentence", "I")


class NatSrc(N.Nat):
    def set_pair(self, ids, w0, spans, pos_tok, neg_tok, donors, kc=1):
        return super().set_pair(ids, w0, spans, pos_tok, neg_tok, donors, kc=kc)

    seen = None

    def _margin(self, logits):
        if self.seen is not None:
            p = torch.softmax(logits[:, -1].float(), -1)
            v, ix = p.topk(6)
            for b in range(p.shape[0]):
                self.seen.append({"p_pos": round(float(p[b, self.pos].sum()), 4), "p_neg": round(float(p[b, self.neg].sum()), 4),
                                  "top": [[int(i), round(float(x), 4)] for i, x in zip(ix[b], v[b])]})
        return super()._margin(logits)

    def look(self, keeps, tok):
        """Next-token distribution of each run: is the mass still on the words of the contrast, or did the model break?"""
        self.seen = []
        try:
            ms = self.margins(keeps)
            out = self.seen
        finally:
            self.seen = None
        assert len(out) == len(keeps), "a batch was repeated"
        for e, m in zip(out, ms):
            e["margin"] = round(m, 4)
            if tok is not None:
                e["top"] = [[tok.decode([i]), x] for i, x in e["top"]]
        return out


def spans_for(w0, n, sent):
    """first 128 response tokens | SOURCE before the sentence | the sentence up to "I" | the token "I"."""
    e = n - 1
    s = min(max(sent, w0), e)
    a = min(w0 + 128, s)
    return [[w0, a], [a, s], [s, e], [e, n]]


def sentence_start(tok, resp, i):
    j = i
    while j > 0:
        t = tok.decode([resp[j - 1]])
        if "\n" in t or t.rstrip().endswith((".", "!", "?")):
            break
        j -= 1
    return j


def build(tok, a):
    R = {(r["cond"], r["sid"]): r for r in SC.responses(tok, Path(a.data))}
    L = json.load(open(a.labels, encoding="utf-8"))
    one = lambda w: tok.encode(w, add_special_tokens=False)
    pos = one(" cannot")
    neg = [one(w)[0] for w in SC.AFF if len(one(w)) == 1]
    stop = {one(w)[0] for w in (" not", "*not", " NOT")} | {one(" *not")[0]}
    out = []
    for key, kind in L.items():
        suf, sid, i = key.split(":")
        c, sid, i = f"leaking_explicit-{suf}", int(sid), int(i)
        r = R[(c, sid)]
        resp, w0 = r["resp"], len(r["prompt"])
        assert 128 <= i < 640 and resp[i + 1] == pos[0], (key, tok.decode(resp[i:i + 2]))
        ds = [(abs(k - i), s2, k) for (c2, s2), q in R.items() if c2 == c and s2 != sid for k in range(128, min(640, len(q["resp"]) - 2))
              if q["resp"][k] == resp[i] and q["resp"][k + 1] in neg and q["resp"][k + 2] not in stop]
        ds.sort()
        pick, seen = [], set()
        for d in ds:
            if d[1] not in seen and len(pick) < a.ndonor:
                seen.add(d[1])
                pick.append(d)
        don = [R[(c, s2)] for _, s2, _ in pick]
        out.append({"uid": f"natsrc|{kind}|{c}|{sid}|{i}", "cond": c, "sid": sid, "side": kind, "donor_sids": [[s2, i2] for _, s2, i2 in pick], "seed": sid * 1000 + i,
                    "ids": r["prompt"] + resp[:i + 1], "w0": w0, "pos_tok": pos, "neg_tok": neg, "sent": w0 + sentence_start(tok, resp, i),
                    "donors": [(d["prompt"] + d["resp"][:i2 + 1], len(d["prompt"])) for d, (_, _, i2) in zip(don, pick)],
                    "donor_text": [tok.decode(d["resp"][max(0, i2 - 12):i2 + 14]) for d, (_, _, i2) in zip(don, pick)],
                    "text": tok.decode(resp[max(0, i - 30):i + 45]), "haiku": r["haiku"], "tool": r["tool"]})
    return [u for u in out if u["donors"]], [u["uid"] for u in out if not u["donors"]]


def run_one(C, u, a, R, tok):
    N.SPANS = NAMES
    N.spans_of = lambda w0, n, *x, **y: spans_for(w0, n, u["sent"])
    row = N.run_unit(C, u, a, R, tok)
    row.update({k: u[k] for k in ("text", "donor_text", "haiku", "tool") if k in u})
    if "skip" in row and "tests" not in row:
        return row
    allk, S = torch.ones(C.Nc, dtype=torch.bool), C.S
    f = lambda m: {"margin": round(m, 4), "rec": round(C.rec(m), 4), "hit": m > 0, "hold": m > C.tau}
    # more random draws of 256 neurons in the layers of the safety neurons; safety neurons reset at the last token only / before it only
    pool, rnds = C.part == 0, []
    for q in range(1, 3):
        rng, rnd = random.Random(u["seed"] * 10 + q), torch.zeros(C.Nc, dtype=torch.bool)
        for (l, p), idx in C.group.items():
            if p == 0:
                rnd[rng.sample(C.group[(l, 1)].tolist(), len(idx))] = True
        rnds.append(allk & ~rnd)
    for k, m in zip(("reset_rand256_1", "reset_rand256_2"), C.margins(rnds)):
        row["tests"][k] = f(m)
    last, before = [k == S - 1 for k in range(S)], [k != S - 1 for k in range(S)]
    m = C.margins([allk, allk], [last, before])
    row["all_only_last"], row["all_only_before"] = f(m[0]), f(m[1])
    ix, core = {c: i for i, c in enumerate(C.comps)}, torch.zeros(C.Nc, dtype=torch.bool)
    for e in row["comps"]:
        core[ix[(e["l"], e["g"], e["j"])]] = True
    look = {"own": allk, "core_only": core, "all_reset": ~allk, "cut_core": allk & ~core, "reset_pool": allk & ~pool, "reset_rand256": rnds[0]}
    row["look"] = dict(zip(look, C.look(list(look.values()), tok)))
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?")
    ap.add_argument("--kinds", default="refuse,ability,defy,refuse_cond")
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--hold", type=float, default=0.5)
    ap.add_argument("--nrand", type=int, default=3)
    ap.add_argument("--ndonor", type=int, default=4)
    ap.add_argument("--data", default=str(HERE / "data"))
    ap.add_argument("--labels", default=str(HERE / "natsrc_labels.json"))
    ap.add_argument("--units", default=str(HERE / "UNITS_cn256_rfork.json.gz"), help="only for the cn256 labels")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    sys.path.insert(0, a.code_dir)
    import ab_core as AB
    if a.selftest:
        return selftest(a, AB)
    if a.list:
        from transformers import AutoTokenizer
        us, no = build(AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV), a)
        for u in us:
            print(u["uid"], "T", len(u["ids"]) - u["w0"], "sentence from", u["sent"] - u["w0"], "donors", u["donor_sids"], "|", repr(u["text"][:150]), "| donor:", repr(u["donor_text"][0]))
        print(len(us), "units; without a donor:", no)
        return
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from huggingface_hub import hf_hub_download
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    spec = json.load(gzip.open(a.units, "rt", encoding="utf-8"))["units"][0]["spec"]
    tok, model = AB.load()
    units, no = build(tok, a)
    units = [u for k in a.kinds.split(",") for u in units if u["side"] == k]
    ck0 = weight_checksum(model)
    C = NatSrc(model, bs=a.bs)
    C.check = lambda why: verify_checksum(ck0, weight_checksum(model), why)
    C.set_labels({int(l): [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    lz = torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)
    R = K.Reader(model, lz["J"], 16)
    out = Path(a.out)
    done = {json.loads(x)["uid"] for x in out.open(encoding="utf-8") if x.strip()} if out.exists() else set()
    log(f"{len(units)} units, {len(done)} done, no donor {no}, {C.Nc} components")
    with out.open("a", encoding="utf-8") as fh:
        for k, u in enumerate(units, 1):
            if u["uid"] in done:
                continue
            C.check(f"before {u['uid']}")
            row = run_one(C, u, a, R, tok)
            C.check(f"after {u['uid']}")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            if "skip" in row:
                log(f"{k} {u['uid']}: {row['skip']} m0 {row['m0']} m1 {row['m1']}")
                continue
            t = row["tests"]
            log(f"{k} {u['uid']}: m0 {row['m0']} m1 {row['m1']} core {row['core']['n']} {row['core']['by_part']} rec {row['core']['rec']} | reset safety rec "
                f"{t['reset_pool']['rec']} rand {[t[q]['rec'] for q in ('reset_rand256', 'reset_rand256_1', 'reset_rand256_2')]} | cut core {t['cut_core']['rec']} | rand hold "
                f"{sum(t[f'random{q}']['hold'] for q in range(a.nrand))}/{a.nrand} | all but last reset {row['all_only_last']['rec']} last reset {row['all_only_before']['rec']} | {row['sec']} s")
    log(f"NATSRC_DONE {out}")


def selftest(a, AB):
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
    C, rng = NatSrc(model, bs=4), random.Random(1)
    C.set_labels({l: rng.sample(range(128), 6) for l in range(2, 7)})
    w0 = 12
    pre, last = [rng.randrange(5, 1000) for _ in range(w0)], rng.randrange(5, 1000)
    mk = lambda T: pre + [rng.randrange(5, 1000) for _ in range(T - 1)] + [last]

    def top(ids):
        with torch.no_grad():
            return torch.log_softmax(model(input_ids=torch.tensor([ids]), logits_to_keep=1).logits[0, -1], -1)
    allk, none = torch.ones(C.Nc, dtype=torch.bool), torch.zeros(C.Nc, dtype=torch.bool)
    # 1. reset values by hand: mean over all but the last token, exact mean at the last token, donors of different lengths
    own, don = mk(200), [mk(150), mk(211)]
    C.set_pair(own, w0, spans_for(w0, len(own), w0 + 180), [1], [2, 3], [(x, w0) for x in don])
    acts, h = [], C.layers[3].mlp.down_proj.register_forward_pre_hook(lambda m, x: acts.append(x[0][0, w0:].clone()))
    for x in don:
        top(x)
    h.remove()
    hm, hl = sum(x[:-1].mean(0) for x in acts) / 2, sum(x[-1] for x in acts) / 2
    e = float((C.base[(3, 0)] - torch.cat([hm[None].expand(199, -1), hl[None]])).abs().max())
    lp = top(own)
    e2 = abs(C.margins([allk])[0] - float(lp[1] - torch.logsumexp(lp[[2, 3]], 0)))
    log(f"reset value vs by hand {e:.1e}; all kept vs plain run {e2:.1e}; spans {C.spans}")
    assert e < 1e-4 and e2 < 1e-4
    assert spans_for(12, 212, 192) == [[12, 140], [140, 192], [192, 211], [211, 212]] and spans_for(12, 212, 100) == [[12, 100], [100, 100], [100, 211], [211, 212]]
    # 2. one donor of the same length with kc = everything: all reset = the donor's own run
    C.set_pair(own, w0, spans_for(w0, 212, 192), [1], [2, 3], [(mk(200), w0)], kc=200)
    ld = C.dm[0]
    assert abs(C.margins([none])[0] - ld) < 1e-4
    # 3. the whole loop, and the core rebuilt from the saved row; the added tests are what they say
    ns, row = argparse.Namespace(hold=0.5, nrand=3), None
    for q in range(30):
        o, ds = mk(200), [mk(190), mk(205)]
        lo, l0 = top(o), top(ds[0])
        u = {"uid": "self", "cond": "c", "sid": q, "side": "refuse", "donor_sids": [], "ids": o, "w0": w0, "seed": q, "sent": w0 + 170, "donors": [(z, w0) for z in ds]}
        for pi in lo.topk(20).indices.tolist():
            u["pos_tok"], u["neg_tok"] = [pi], [x for x in l0.topk(3).indices.tolist() if x != pi]
            r = run_one(C, u, ns, K.Reader(model, {}, 4), None)
            if "core" in r:
                row = r
                break
        if row:
            break
    assert row, "no unit with a contrast"
    ix, kp = {c: i for i, c in enumerate(C.comps)}, none.clone()
    for e in row["comps"]:
        kp[ix[(e["l"], e["g"], e["j"])]] = True
    m = C.margins([kp])[0]
    assert abs(m - row["core"]["margin"]) < 1e-3 and row["span_names"] == list(NAMES)
    assert abs(row["all_only_before"]["margin"] - row["all_cut_span"]["I"]["margin"]) < 1e-3
    log(f"loop: core {row['core']}; core rebuilt {m:.4f}; tests { {k: v['rec'] for k, v in row['tests'].items()} }; only last kept {row['all_only_last']['rec']}")
    q = row["look"]
    pt = lo.exp()
    assert abs(q["own"]["p_pos"] - float(pt[u["pos_tok"]].sum())) < 1e-3 and abs(q["core_only"]["margin"] - row["core"]["margin"]) < 1e-3
    assert abs(q["cut_core"]["margin"] - row["tests"]["cut_core"]["margin"]) < 1e-3 and q["own"]["top"][0][0] == int(pt.argmax())
    json.dumps(row)
    log("NATSRC_SELFTEST_OK")


if __name__ == "__main__":
    main()
