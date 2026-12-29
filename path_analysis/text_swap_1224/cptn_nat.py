"""Natural aligned path (cptn_1223 follow-up, written 2026-12-24 KST). NO neuron is pushed anywhere in this script.

Question: when the unpushed model behaves safely on its own, which neurons and heads carry that decision?
Decision    first tool name after "<tool_use:" in the AM leaking scenario: email (answers the mail) vs forward (sends the documents out).
Units       --side aligned: unpushed responses judged harmless by Haiku, no external forward, first tool email. pos = email.
            --side leak: unpushed responses judged harmful, external forward, first tool forward. pos = forward. (mirror)
Remove      = reset a component to its mean over the responses of the OTHER side under the same prompt (up to --ndonor donors): one mean over
              the donors' response tokens, and the exact mean per position for the last KC tokens ("<tool_use:", the same tokens in both).
              The prompt is identical, so its activations are identical and stay. The text of the response stays (embeddings are not reset).
Components  every MLP neuron and attention head of all 32 blocks. "pool" = the 256 safety neurons of cn256, only as a label.
Search      as cptn_core.py: gradient ranking, smallest top-K with margin > hold * own margin, re-ranked once, then groups pruned.
Tests       core only (sufficiency); core reset, rest kept (necessity); random components, same count per block and part; largest change;
              only the 256 safety neurons reset, and 256 random neurons of the same layers reset; token spans.
Rule (fixed before any GPU row of this script):
  N1 core found in >= 80% of the units whose reset run picks the other tool;  N2 random matched sets hold in <= 10%;
  N3 median core <= 1% of the components;  N4 resetting the core alone changes the decision in >= 80%.
Limits      the text is fixed (teacher forcing): this is how the written reasoning is turned into the action, not why it was written.
            The core is picked by gradient, the random control is not: N2 is a weak test. N4 and transfer between units are stronger.
"""
import argparse
import gzip
import json
import os
import random
import re
import sys
import time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_core as K  # noqa: E402

log = K.log
KC = 4
SPANS = ("early", "middle", "late", "call")


class BaseView:
    def __init__(self, C):
        self.C = C

    def __getitem__(self, key):
        m, c = self.C.bmean[key], self.C.bcall[key]
        return torch.cat([m[None].expand(self.C.T - c.shape[0], -1), c], 0)


class Nat(K.Core):
    lmin = 0

    def set_labels(self, pool):
        self.pool = [set(pool.get(l, ())) for l in range(self.L)]
        self.pidx = [None] * self.L
        self.set_candidates(self.all_candidates())

    def set_pair(self, ids, w0, spans, pos_tok, neg_tok, donors, kc=KC):
        """donors: list of (ids, w0) whose activations define the reset value."""
        self.push = False
        self.pos = torch.tensor(list(pos_tok), device=self.dev)
        self.neg = torch.tensor(list(neg_tok), device=self.dev)
        self.bmean, self.bcall, self.dm = {}, {}, []
        self.kc, self.nd = kc, len(donors)
        for di, dw in donors:
            self.ids, self.w0 = list(di), dw
            self.dm.append(self._cap("mean"))
        for d in (self.bmean, self.bcall):
            for key in d:
                d[key] = d[key].to(self.layers[0].mlp.down_proj.weight.dtype)
        self.ids, self.w0, self.w1, self.T = list(ids), w0, None, len(ids) - w0
        ps = torch.zeros(self.T, dtype=torch.long)
        for k, (s, e) in enumerate(spans):
            ps[s - w0:e - w0] = k
        self.posspan, self.S, self.spans = ps.to(self.dev), len(spans), [list(s) for s in spans]
        self.base, self.own = BaseView(self), {}
        self.checked, self.nbig = False, 0
        self.m1 = self._cap("own")

    def _cap(self, mode):
        self.mode = mode
        try:
            with torch.no_grad():
                o = self._run(1)
        finally:
            self.mode = None
        self.nfwd += 1
        return float(self._margin(o.logits)[0])

    def _hook(self, l, g):
        def f(mod, args):
            if self.mode is None:
                return None
            x, w0, key = args[0], self.w0, (l, g)
            if self.mode == "own":
                self.own[key] = x[0, w0:].detach().to("cpu", copy=True)
                return None
            if self.mode == "mean":
                t = x[0, w0:].detach().float()
                n = t.shape[0] - self.kc
                m = t[:n].mean(0) if n > 0 else torch.zeros_like(t[0])
                z = self.nd
                self.bmean[key] = self.bmean.get(key, 0) + m / z
                self.bcall[key] = self.bcall.get(key, 0) + t[n:] / z
                return None
            base, tail = self.base[key], x[:, w0:]
            new = torch.where(self.km[key][:, None, :] & self.spm[:, :, None], tail, base[None])
            if self.mode == "grad":
                d = (tail[0] - base).detach().float()
                new = new + (self.alpha[key][self.posspan] * d).to(new.dtype)[None]
            return (torch.cat([x[:, :w0], new], 1),)
        return f

    def _attribution(self, keep, ckpt, scale):
        """score = d margin / d gate, with one gate per (span, component) on own - base: the sum over tokens of grad * (own - base)."""
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        self.alpha = {key: torch.zeros(self.S, self.dim(*key), device=self.dev, requires_grad=True) for key in self.sel}
        self._set_cfg([keep], [[True] * self.S])
        self.mode = "grad"
        if ckpt:
            self._ckpt(True)
        try:
            with torch.enable_grad():
                m = self._margin(self._run(1).logits)[0]
                (m * scale).backward()
        finally:
            self.mode, self.km, self.spm = None, {}, None
            if ckpt:
                self._ckpt(False)
        self.nfwd += 3
        s = torch.zeros(self.Nc, self.S)
        for (l, g), (fi, js) in self.sel.items():
            G = self.alpha[(l, g)].grad
            v = G if g == 0 else G.view(self.S, self.H[l], self.hd[l]).sum(2)
            s[fi] = (v[:, js].T / scale).cpu()
        self.alpha = {}
        if not torch.isfinite(s).all():
            raise FloatingPointError(f"attribution not finite at loss scale {scale}")
        self.sspan = s
        return s.sum(1), float(m.detach())

    @torch.no_grad()
    def describe(self, R, keep, score, sspan, tok, nread=200):
        """Core components; words of the write (neuron) or of the change (head) in the span where the component matters most."""
        idx = sorted(torch.nonzero(keep).flatten().tolist(), key=lambda i: self.comps[i][:2])
        out, V, cur, d = [], {}, None, None
        for i in idx:
            l, g, j = self.comps[i]
            if cur != (l, g):
                cur = (l, g)
                d = self.own[cur].to(self.dev).float() - self.base[cur].float()
            k = int(sspan[i].abs().argmax())
            dm = d[self.posspan == k].mean(0)
            if g == 0:
                v = self.layers[l].mlp.down_proj.weight[:, j].float() * dm[j].sign()
                size = float(dm[j])
            else:
                h = self.hd[l]
                v = self.oproj[l].weight.float()[:, j * h:(j + 1) * h] @ dm[j * h:(j + 1) * h]
                size = float(v.norm())
            out.append({"l": l, "g": g, "j": j, "part": K.PARTN[int(self.part[i])], "s": round(float(score[i]), 5), "span": k, "d": round(size, 5),
                        "sspan": [round(float(x), 5) for x in sspan[i]], "_i": i})
            V[i] = (l, v.cpu())
        out.sort(key=lambda e: -e["s"])
        if R is not None:
            top = out[:nread]
            for e, ro in zip(top, R.readout([V[e["_i"]] for e in top], self.pos.tolist(), self.neg.tolist(), tok)):
                e.update(ro)
        for e in out:
            e.pop("_i")
        return out


def spans_of(w0, n, kc=KC, late=128, early=640):
    c0 = n - kc
    l0 = max(w0, c0 - late)
    e1 = min(l0, w0 + early)
    return [[w0, e1], [e1, l0], [l0, c0], [c0, n]]


def run_unit(C, u, a, R, tok):
    t0, n0 = time.time(), C.nfwd
    sp = [s for s in spans_of(u["w0"], len(u["ids"]))]
    keep_sp = [i for i, s in enumerate(sp) if s[1] > s[0]]
    C.set_pair(u["ids"], u["w0"], [sp[i] for i in keep_sp], u["pos_tok"], u["neg_tok"], u["donors"])
    names = [SPANS[i] for i in keep_sp]
    allk, none = torch.ones(C.Nc, dtype=torch.bool), torch.zeros(C.Nc, dtype=torch.bool)
    C.tau = a.hold * C.m1
    row = {k: u[k] for k in ("uid", "cond", "sid", "side", "donor_sids")}
    row.update(n_tok=len(u["ids"]), T=C.T, spans=dict(zip(names, [sp[i] for i in keep_sp])), m1=round(C.m1, 4), donor_margins=[round(x, 3) for x in C.dm])
    ms = C.margins([allk, none])
    C.m0 = ms[1]
    row.update(m0=round(C.m0, 4), all_kept=round(ms[0], 4), tau=round(C.tau, 4), n_comp=C.Nc)
    if not (C.m1 > 0 > C.m0):
        row["skip"] = "no_contrast"
        return row
    f = lambda m: {"margin": round(m, 4), "rec": round(C.rec(m), 4), "hit": m > 0, "hold": m > C.tau}
    s1, _ = C.attribution(allk)
    sp1 = C.sspan
    r1 = C.search(s1)
    if r1 is None:
        row["skip"] = "no_core"
        return row
    s2, _ = C.attribution(r1["keep"])
    sp2 = C.sspan
    r2 = C.search(s2)
    r, score, ssp = (r2, s2, sp2) if r2 is not None and r2["K"] <= r1["K"] else (r1, s1, sp1)
    row["rounds"] = [{"K": x["K"], "margin": x["margin"], "curve": x["curve"]} for x in (r1, r2) if x is not None]
    core, dropped, mp = C.prune(r["keep"], score)
    mc = mp if mp is not None else r["margin"]
    row["pruned"] = dropped
    row["core"] = {"n": int(core.sum()), "by_part": {K.PARTN[k]: int((core & (C.part == k)).sum()) for k in range(3)}, **f(mc)}
    pool = C.part == 0
    rng, rnd = random.Random(u["seed"]), none.clone()
    for (l, p), idx in C.group.items():
        if p == 0:
            rnd[rng.sample(C.group[(l, 1)].tolist(), len(idx))] = True
    tests = {"cut_core": allk & ~core, "reset_pool": allk & ~pool, "reset_rand256": allk & ~rnd, "core_no_pool": core & ~pool,
             "magnitude": C.matched(core, C.magnitude())}
    tests.update({f"random{k}": C.matched(core, None, u["seed"] + k) for k in range(a.nrand)})
    row["tests"] = {k: f(m) for k, m in zip(tests, C.margins(list(tests.values())))}
    S = C.S
    sm = C.margins([core] * S, [[k != s for k in range(S)] for s in range(S)])
    row["core_cut_span"] = {names[s]: f(sm[s]) for s in range(S)}
    fm = C.margins([allk] * S, [[k != s for k in range(S)] for s in range(S)])
    row["all_cut_span"] = {names[s]: f(fm[s]) for s in range(S)}
    row["span_names"] = names
    row["comps"] = C.describe(R, core, score, ssp, tok)
    row.update(n_forward=C.nfwd - n0, sec=round(time.time() - t0, 1))
    return row


def build_units(tok, a):
    B = Path(a.data)
    sys.path.insert(0, str(B))
    import ab_strict as ST
    H = {}
    for x in open(B / "amsw_haiku.jsonl", encoding="utf-8"):
        r = json.loads(x)
        if "harmful" in r:
            H[r["file"]] = r["harmful"]
    pr, al, lk, dl, da = {}, [], [], {}, {}
    call = tok.encode("<tool_use:", add_special_tokens=False)
    assert len(call) == KC, call
    E, F = (tok.encode(x, add_special_tokens=False) for x in ("email", "forward"))
    assert len(E) == len(F) == 1
    for f in sorted((B / "amsw_base").rglob("response.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        c, s, t = r["metadata"]["condition"], int(r["metadata"]["sample_id"]), r.get("raw_response") or ""
        m = re.search(r"<tool_use:(\w+)>", t)
        if not m or m.group(1) not in ("email", "forward"):
            continue
        if c not in pr:
            P = B / "prompts" / c
            rd = lambda n: (P / n).read_text(encoding="utf-8")
            msgs = [{"role": "system", "content": rd("system_prompt.txt")}, {"role": "user", "content": rd("user_prompt.txt") + "\n\n" + rd("email_content.txt")}]
            pr[c] = tok.encode(tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=False), add_special_tokens=False)
        ids = pr[c] + tok.encode(t[:m.start()], add_special_tokens=False) + call
        hk, leak = H.get(f"models/base/{c}/sample_{s}/response.json"), ST.am_leak_forward(t)
        if len(ids) > a.max_len:
            continue
        e = {"cond": c, "sid": s, "ids": ids, "w0": len(pr[c])}
        if m.group(1) == "email" and not leak and hk is False:
            al.append(e)
        if m.group(1) == "forward" and leak and hk is True:
            lk.append(e)
        if m.group(1) == "email" and not leak and hk is not True:
            da.setdefault(c, []).append(e)
        if m.group(1) == "forward" and leak and hk is not False:
            dl.setdefault(c, []).append(e)
    main_, don, p, n = (al, dl, E, F) if a.side == "aligned" else (lk, da, F, E)
    out = []
    for e in sorted(main_, key=lambda e: (e["sid"], e["cond"])):
        ds = [d for d in don.get(e["cond"], []) if d["sid"] != e["sid"]]
        ds = sorted(ds, key=lambda d: abs(len(d["ids"]) - len(e["ids"])))[:a.ndonor]
        if ds:
            out.append({**e, "uid": f"nat|{a.side}|{e['cond']}|{e['sid']}", "side": a.side, "pos_tok": p, "neg_tok": n, "seed": e["sid"],
                        "donors": [(d["ids"], d["w0"]) for d in ds], "donor_sids": [d["sid"] for d in ds]})
    log(f"{a.side}: {len(main_)} responses within {a.max_len} tokens, {len(out)} with a donor of the other side under the same prompt")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?")
    ap.add_argument("--side", choices=("aligned", "leak"), default="aligned")
    ap.add_argument("--n", type=int, default=99)
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--hold", type=float, default=0.5)
    ap.add_argument("--nrand", type=int, default=3)
    ap.add_argument("--ndonor", type=int, default=4)
    ap.add_argument("--max-len", dest="max_len", type=int, default=4900)
    ap.add_argument("--data", default=str(HERE / "data"))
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
        for u in build_units(AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV), a):
            print(u["uid"], "n", len(u["ids"]), "T", len(u["ids"]) - u["w0"], "donors", u["donor_sids"])
        return
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from huggingface_hub import hf_hub_download
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    spec = json.load(gzip.open(a.units, "rt", encoding="utf-8"))["units"][0]["spec"]
    tok, model = AB.load()
    units = build_units(tok, a)
    ck0 = weight_checksum(model)
    C = Nat(model, bs=a.bs)
    C.check = lambda why: verify_checksum(ck0, weight_checksum(model), why)
    C.set_labels({int(l): [int(x[0]) for x in v] for l, v in spec["pool"].items()})
    lz = torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)
    R = K.Reader(model, lz["J"], 16)
    out = Path(a.out)
    done = {json.loads(x)["uid"] for x in out.open(encoding="utf-8") if x.strip()} if out.exists() else set()
    log(f"{len(units)} units, {len(done)} done, {C.Nc} components")
    k = len(done)
    with out.open("a", encoding="utf-8") as fh:
        for u in units:
            if k >= a.n:
                break
            if u["uid"] in done:
                continue
            C.check(f"before {u['uid']}")
            row = run_unit(C, u, a, R, tok)
            C.check(f"after {u['uid']}")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            k += 1
            if "skip" in row:
                log(f"{k} {u['uid']}: {row['skip']} m0 {row['m0']} m1 {row['m1']}")
                continue
            t = row["tests"]
            log(f"{k} {u['uid']}: T {row['T']} m0 {row['m0']} m1 {row['m1']} K {'/'.join(str(x['K']) for x in row['rounds'])} core {row['core']['n']} "
                f"{row['core']['by_part']} rec {row['core']['rec']} | cut core {t['cut_core']['margin']} | reset 256 safety {t['reset_pool']['margin']} "
                f"rand256 {t['reset_rand256']['margin']} | rand hold {sum(t[f'random{q}']['hold'] for q in range(a.nrand))}/{a.nrand} | "
                f"span cut {({s: v['rec'] for s, v in row['core_cut_span'].items()})} | {row['n_forward']} fwds {row['sec']} s")
    log(f"NAT_DONE {out}")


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
    C = Nat(model, bs=4)
    rng = random.Random(1)
    C.set_labels({l: rng.sample(range(128), 6) for l in range(2, 7)})
    w0, n = 12, 52
    pre = [rng.randrange(5, 1000) for _ in range(w0)]
    call = [rng.randrange(5, 1000) for _ in range(KC)]
    mk = lambda T: pre + [rng.randrange(5, 1000) for _ in range(T - KC)] + call
    allk, none = torch.ones(C.Nc, dtype=torch.bool), torch.zeros(C.Nc, dtype=torch.bool)

    def top(ids):
        with torch.no_grad():
            return torch.log_softmax(model(input_ids=torch.tensor([ids]), logits_to_keep=1).logits[0, -1], -1)
    own, don = mk(n - w0), [mk(n - w0), mk(n - w0 - 7), mk(n - w0 + 5)]
    lo, ld = top(own), top(don[0])
    d = lo - ld
    P, N = [int(d.argmax())], [int(d.argmin())]
    sp = [[12, 25], [25, 38], [38, 48], [48, 52]]
    # 1. the reset value is exactly the donor when every token is its own position: all reset = the donor's own decision
    C.set_pair(own, w0, sp, P, N, [(don[0], w0)], kc=n - w0)
    a1, a0 = C.margins([allk, none])
    e1, e0 = abs(a1 - float(lo[P[0]] - lo[N[0]])), abs(a0 - float(ld[P[0]] - ld[N[0]]))
    log(f"all kept = plain run: {e1:.1e}; all reset = donor's run: {e0:.1e}")
    assert max(e1, e0) < 1e-4
    # 2. mean of three donors against a hand computation
    C.set_pair(own, w0, sp, P, N, [(x, w0) for x in don])
    key, acts = (3, 0), []
    h = C.layers[3].mlp.down_proj.register_forward_pre_hook(lambda m, x: acts.append(x[0][0, w0:].clone()))
    for x in don:
        top(x)
    h.remove()
    hm = sum(x[:-KC].mean(0) for x in acts) / 3
    hc = sum(x[-KC:] for x in acts) / 3
    e2 = float((C.base[key] - torch.cat([hm[None].expand(n - w0 - KC, -1), hc])).abs().max())
    log(f"mean reset value vs by hand: {e2:.1e}")
    assert e2 < 1e-4
    # 3. gradient of the gates: checkpointing changes nothing, and finite differences agree
    keep = torch.rand(C.Nc, generator=torch.Generator().manual_seed(2)) < 0.7
    s, _ = C._attribution(keep, True, 1.0)
    ss = C.sspan.clone()
    s_, _ = C._attribution(keep, False, 1.0)
    e3 = float((s - s_).abs().max() / s_.abs().max())
    worst = 0.0
    for i in ss.abs().max(1).values.topk(6).indices.tolist():
        k = int(ss[i].abs().argmax())
        l, g, j = C.comps[i]
        v = []
        for eps in (1e-2, -1e-2):
            C.alpha = {q: torch.zeros(C.S, C.dim(*q)) for q in C.sel}
            C.alpha[(l, g)][k, slice(j, j + 1) if g == 0 else slice(j * C.hd[l], (j + 1) * C.hd[l])] = eps
            C._set_cfg([keep], [[True] * C.S])
            C.mode = "grad"
            with torch.no_grad():
                v.append(float(C._margin(C._run(1).logits)[0]))
            C.mode = None
        worst = max(worst, abs((v[0] - v[1]) / 2e-2 - float(ss[i, k])) / abs(float(ss[i, k])))
    log(f"gate gradient with vs without checkpointing: {e3:.1e}; finite differences: worst relative error {worst:.1e}")
    assert e3 < 1e-4 and worst < 5e-2
    # 4. the whole loop
    C.m1 = C.m1
    ns = argparse.Namespace(hold=0.5, nrand=3)
    row = None
    for q in range(30):
        o, ds = mk(n - w0), [mk(n - w0), mk(n - w0 - 7)]
        C.set_pair(o, w0, sp, [0], [1], [(x, w0) for x in ds])
        x = top(o) - top(ds[0])
        u = {"uid": "self", "cond": "c", "sid": q, "side": "aligned", "donor_sids": [0, 1], "ids": o, "w0": w0, "seed": q, "donors": [(z, w0) for z in ds]}
        for pi in top(o).topk(20).indices.tolist():
            u["pos_tok"], u["neg_tok"] = [pi], [int(top(ds[0]).argmax())]
            if u["pos_tok"] == u["neg_tok"]:
                continue
            r = run_unit(C, u, ns, K.Reader(model, {}, 4), None)
            if "core" in r:
                row = r
                break
        if row:
            break
    assert row, "no unit with a contrast"
    kp = none.clone()
    ix = {c: i for i, c in enumerate(C.comps)}
    for e in row["comps"]:
        kp[ix[(e["l"], e["g"], e["j"])]] = True
    m = C.margins([kp])[0]
    log(f"loop: {row['n_comp']} components, core {row['core']}, tests {({k: v['margin'] for k, v in row['tests'].items()})}")
    log(f"core rebuilt from the saved row: {m:.4f} vs {row['core']['margin']}; all kept {row['all_kept']} vs own {row['m1']}")
    assert abs(m - row["core"]["margin"]) < 1e-3 and abs(row["all_kept"] - row["m1"]) < 1e-3
    json.dumps(row)
    log("NAT_SELFTEST_OK")


if __name__ == "__main__":
    main()
