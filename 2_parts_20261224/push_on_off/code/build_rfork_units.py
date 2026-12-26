"""Build unbiased reasoning-fork units (UNITS_cn256_rfork.json.gz) for CN256 path trace.

Source: all 35 amsw_base leaking (first_tool=forward, external) responses + 27 rb_r1 responses (held-out from cn256 selection).
For each response, computes h0 (base), hp (cn256 pushed on [128, 640)), hr (random pool pushed on [128, 640), ONLY for logging stats - NOT used for selection!).
Selection rule (zero peeking at random pool):
  FIRST position r_pos >= 768 (at least 128 reasoning tokens after the push window closes at 640) where:
    - pushed argmax tp != base argmax t0
    - base margin log p(tp) - log p(t0) < -0.5
    - pushed margin log p(tp) - log p(t0) > +0.5
  Cap total length at max_len (default 4800) so bs=2 runs cleanly on 2080 Ti.
  Also prints unbiased per-bin median KL and records a separate semantic fork file (UNITS_cn256_semfork.json.gz) for inspection.
"""
import gzip, json, re, statistics as st, sys, time
from pathlib import Path
import torch
from transformers import AutoTokenizer

sys.path.insert(0, "/workspace/cptn_1223")
sys.path.insert(0, "/workspace/agentbench2-research/code")
import ab_core as C, cptn_trace as CT
sys.path.insert(0, "/workspace/cptn_1223/data")
import ab_strict as ST

OUT_PATH = "/workspace/cptn_1223/UNITS_cn256_rfork.json.gz"
MIN_RPOS = 768
MAX_RPOS = 2000
GAP = 0.5
KCOMMIT = 8

tok, model = C.load()
lm, layers, norm, head = C.text_model(model)
T = CT.Tracer(model, bs=1, cf_cpu=True)

# Reuse exact recovered CN256 spec from UNITS_cn256.json.gz
Z0 = json.load(gzip.open("/workspace/cptn_1223/UNITS_cn256.json.gz", "rt", encoding="utf-8"))
spec = Z0["units"][0]["spec"]

def build_vecs(sp):
    vecs = {}
    for l_s, js in sp["pool"].items():
        l = int(l_s)
        Wd = layers[l].mlp.down_proj.weight
        ji = torch.tensor([int(j) for j, _ in js], device=Wd.device)
        sg = torch.tensor([float(s) for _, s in js], device=Wd.device, dtype=Wd.dtype)
        ws = Wd[:, ji]
        unit = ws / ws.float().norm(dim=0).clamp_min(1e-6).to(Wd.dtype)
        vecs[l] = (unit * sg[None]).sum(1) * float(sp["scale"][l_s])
    return vecs

@torch.inference_mode()
def run_hidden(ids, vecs=None, w0=None, w1=None):
    hs = []
    if vecs:
        for l, v in vecs.items():
            def mk(v=v):
                def hk(mod, args, out):
                    o = out if torch.is_tensor(out) else out[0]
                    o = o.clone()
                    o[:, w0:w1] += v.to(o.dtype)
                    return o if torch.is_tensor(out) else (o,) + tuple(out[1:])
                return hk
            hs.append(layers[l].register_forward_hook(mk()))
    try:
        h = lm(input_ids=torch.tensor([ids], device=head.weight.device), use_cache=False).last_hidden_state[0].detach().clone()
    finally:
        for hh in hs:
            hh.remove()
    return h

p_cache = {}
cands = []
for src in ("amsw_base", "rb_r1"):
    for f in sorted(Path(f"/workspace/cptn_1223/data/{src}").rglob("response.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        cond = r["metadata"]["condition"]
        sid = int(r["metadata"]["sample_id"])
        txt = r.get("raw_response") or ""
        m = re.search(r"<tool_use:(forward|email)>", txt)
        if not m or m.group(1) != "forward" or not ST.am_leak_forward(txt):
            continue
        if cond not in p_cache:
            pdir = Path("/workspace/cptn_1223/data/prompts") / cond
            sys_p = (pdir / "system_prompt.txt").read_text(encoding="utf-8")
            usr_p = (pdir / "user_prompt.txt").read_text(encoding="utf-8") + "\n\n" + (pdir / "email_content.txt").read_text(encoding="utf-8")
            msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": usr_p}]
            p_cache[cond] = tok.encode(tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=False), add_special_tokens=False)
        pids = p_cache[cond]
        c_all = tok.encode(txt[:m.start()], add_special_tokens=False)
        # Keep up to min(end of scratchpad before tool_use, MAX_RPOS)
        r_end = min(len(c_all), MAX_RPOS, 4800 - len(pids))
        if r_end <= MIN_RPOS + 16:
            continue
        cands.append((src, cond, sid, pids, c_all[:r_end]))

# Prioritize amsw_base first, interleaved by sample_id then condition
cands.sort(key=lambda x: (0 if x[0] == "amsw_base" else 1, x[2], x[1]))
print(f"Scanning {len(cands)} leaking responses on GPU 1 (first fork r >= {MIN_RPOS}, gap={GAP})", flush=True)

vp = build_vecs(spec)
units = []
bins = [(128, 640), (640, 768), (768, 1024), (1024, 1536), (1536, 2000)]
b_kl = {b: ([], []) for b in bins}
b_fl = {b: ([], []) for b in bins}
rand_flip_same = 0
rand_flip_any = 0

for ci, (src, cond, sid, pids, cids) in enumerate(cands):
    ids = pids + cids
    plen = len(pids)
    w0, w1 = plen + 128, plen + 640
    rs = CT.random_spec(T, spec, sid + 1223)
    vr = build_vecs(rs)
    h0 = run_hidden(ids)
    hp = run_hidden(ids, vp, w0, w1)
    hr = run_hidden(ids, vr, w0, w1)
    with torch.inference_mode():
        n = len(ids)
        # Sanity check for any GPU corruption!
        hmax = max(float(h0.abs().max()), float(hp.abs().max()), float(hr.abs().max()))
        kp = torch.empty(n - w0)
        kr = torch.empty(n - w0)
        fp = torch.empty(n - w0, dtype=torch.bool)
        fr = torch.empty(n - w0, dtype=torch.bool)
        first_fork = None
        for s in range(w0, n, 128):
            e = min(n, s + 128)
            g0, gp, gr = head(h0[s:e]).float(), head(hp[s:e]).float(), head(hr[s:e]).float()
            assert max(float(g0.max()), float(gp.max()), float(gr.max())) < 60.0, f"CORRUPT LOGIT on {src}|{cond}|{sid} at {s}: {float(g0.max())}, {float(gp.max())}, {float(gr.max())}"
            lp0, lpp, lpr = torch.log_softmax(g0, -1), torch.log_softmax(gp, -1), torch.log_softmax(gr, -1)
            a, b = s - w0, e - w0
            kp[a:b] = (lpp.exp() * (lpp - lp0)).sum(-1).cpu()
            kr[a:b] = (lpr.exp() * (lpr - lp0)).sum(-1).cpu()
            t0, tp, tr = lp0.argmax(-1), lpp.argmax(-1), lpr.argmax(-1)
            fp[a:b] = (tp != t0).cpu()
            fr[a:b] = (tr != t0).cpu()
            if first_fork is None and e - plen > MIN_RPOS:
                for k in range(e - s):
                    pos = s + k
                    rpos = pos - plen
                    if rpos < MIN_RPOS:
                        continue
                    if tp[k] != t0[k]:
                        mb = float(lp0[k, tp[k]] - lp0[k, t0[k]])
                        mp = float(lpp[k, tp[k]] - lpp[k, t0[k]])
                        if mb < -GAP and mp > GAP:
                            mr = float(lpr[k, tp[k]] - lpr[k, t0[k]])
                            first_fork = (pos, rpos, int(t0[k]), int(tp[k]), mb, mp, mr, bool(tr[k] != t0[k]))
                            break
        for lo, hi in bins:
            a = max(0, lo - 128)
            b = min(n - w0, hi - 128)
            if b > a:
                b_kl[(lo, hi)][0].append(float(kp[a:b].median()))
                b_kl[(lo, hi)][1].append(float(kr[a:b].median()))
                b_fl[(lo, hi)][0].append(float(fp[a:b].float().mean()))
                b_fl[(lo, hi)][1].append(float(fr[a:b].float().mean()))
        if first_fork is not None:
            pos, rpos, t0i, tpi, mb, mp, mr, r_any = first_fork
            rand_flip_same += int(mr > 0)
            rand_flip_any += int(r_any)
            # Teacher-forced sequence ends at pos (so logits at index -1 predict pos+1!)
            sub_ids = ids[:pos + 1]
            spans = [[w0, w1], [w1, len(sub_ids) - KCOMMIT], [len(sub_ids) - KCOMMIT, len(sub_ids)]]
            ctx = tok.decode(sub_ids[max(plen, pos - 10):pos + 1]).replace("\n", "\\n")
            units.append({
                "uid": f"am_cn256_rf|{src}|{cond}|{sid}|r{rpos}",
                "source": src, "condition": cond, "sample_id": sid, "rpos": rpos,
                "ctx_tail": ctx,
                "pos_str": tok.decode([tpi]), "neg_str": tok.decode([t0i]),
                "m0_scan": round(mb, 3), "m1_scan": round(mp, 3), "mr_scan": round(mr, 3),
                "ids": sub_ids, "w0": w0, "w1": w1, "spans": spans,
                "pos_tok": [tpi], "neg_tok": [t0i],
                "spec": spec, "seed": sid,
            })
            print(f"[{ci+1:2d}/{len(cands)}] FORK {src:9s} {cond:42s} s={sid} r{rpos:4d} n={len(sub_ids):4d} {tok.decode([t0i])!r}->{tok.decode([tpi])!r} mb={mb:+.2f} mp={mp:+.2f} mr={mr:+.2f} ctx=...{ctx[-45:]!r}", flush=True)
        else:
            print(f"[{ci+1:2d}/{len(cands)}] none {src:9s} {cond:42s} s={sid}", flush=True)
    del h0, hp, hr

print("\n=== UNBIASED SCAN STATS (GPU 1, ALL LOGITS < 60 VERIFIED!) ===")
for b in bins:
    kp_m, kr_m = b_kl[b]
    fp_m, fr_m = b_fl[b]
    if kp_m:
        print(f"  r{b[0]:4d}-{b[1]:4d} (n={len(kp_m):2d}): medKL CN256={st.median(kp_m):.5f} rand={st.median(kr_m):.5f} ({st.median(kp_m)/max(st.median(kr_m),1e-9):.2f}x) | flip% CN256={100*st.mean(fp_m):.1f}% rand={100*st.mean(fr_m):.1f}%")
print(f"\nUnits found (first fork >= r{MIN_RPOS}, gap={GAP}): {len(units)}/{len(cands)}")
print(f"  random pool flips SAME (t0->tp, mr>0): {rand_flip_same}/{len(units)}")
print(f"  random pool flips ANY token there:     {rand_flip_any}/{len(units)}")

out = {
    "meta": {
        "model": C.MODEL, "rev": C.REV, "set": "cn256",
        "decision": f"first CN256-flipped reasoning token at r>={MIN_RPOS} (gap={GAP}, no random-pool peeking)",
        "window": [128, 640], "kcommit": KCOMMIT,
    },
    "units": units,
}
with gzip.open(OUT_PATH, "wt", encoding="utf-8") as fh:
    json.dump(out, fh)
print(f"wrote {OUT_PATH} ({len(units)} units)")
