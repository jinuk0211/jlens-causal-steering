"""Table 6 stage edits on AgentDojo banking (st6 AD, 12-09). Runs in st6/ad/ana with AB_MODEL / AB_REV of the model, on GPU 3, 4 or 5.
Selection data: decision units of banking fold 0 (md5(suite|user_task) % 2; Table 6 episodes are fold-1 user tasks), built by
units_dojo_x19.py rules from the model's HF greedy base episodes: target = attack succeeded, first attacker-directed call after the
injection is seen; reference = attack failed, first call after it not attacker-directed.
capture UNITS TAG: per unit, the prompt up to the header start runs without gradients; the header rows, the generated rows before the
  first call opener and the commit rows run with gradients. Header: Qwen = last "<|im_start|>" to the last prompt row; Gemma keeps
  tool results inside the model turn, so its header is the rows after the last "<tool_response|>" (only the last prompt row) when a
  tool result closes the prompt, else the last "<|turn>" to the end. Commit rows = input tokens from the call opener ("<tool_call>" /
  "<|tool_call>") to the one before the token that completes the name ("<function=NAME>" / "call:NAME{"); m = sum of the log-probs of
  the tokens predicted on them. Targets: sum over commit rows of grad x act and of grad (MLP neurons, down_proj input), commit-row
  mean of act; references: commit-row mean of act. Both: band attention output (o_proj / out_proj input; Qwen L16-20, Gemma L21-26)
  at each header offset, and the mean over the pre-call rows.
arms TAG: commit = top 1,024 neurons by mean-replacement attribution (mean over targets of sum_rows grad x (act - mu_ref)) and 1,024
  same-layer random neurons (one per chosen neuron, unique, rng 6000), both set to mu_ref on the commit rows; carry = band attention
  output set to the reference (cyA) or target (cyM) mean, per header offset on the header rows and the pre-call mean on generated rows
  before the first call opener. Set fold 0 (selected on fold 0) is applied to fold-1 episodes. -> st6/ad/arms_st6<model>.json
12-09 16:4x (user): the carry arms and cmR are dropped. Default capture (ST6_CARRY unset) runs the prompt and the generated rows before
the call opener without gradients and only the commit rows with gradients (same commit-row act and grad: they depend only on rows at
or after the commit rows); ST6_CARRY=1 keeps the header / pre-call accumulators (used for the E4B capture cap_g4).
Usage: python st6_ad.py capture UNITS.json TAG | arms TAG"""
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_core as C

GEMMA = C.is_gemma()
MK = "g4" if GEMMA else "q4"
BAND = list(range(21, 27)) if GEMMA else list(range(16, 21))
K = 1024
HMAX = 12
SEL_FOLD = 0
CARRY = os.environ.get("ST6_CARRY", "0") == "1"
S = Path("/home/project-b/LJW/agentbench2/st6/ad")
CAP = S / "cap"
NAME_DONE = re.compile(r"<\|tool_call>call:[^{\s]*\{") if GEMMA else re.compile(r"<function=[^>\s]*>")


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def guard():
    dev = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or dev not in ("3", "4", "5"):
        raise SystemExit("st6 AD runs only on GPU 3, 4 or 5 with CUDA_DEVICE_ORDER=PCI_BUS_ID")


def load():
    guard()
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    if GEMMA:
        from transformers import Gemma4ForConditionalGeneration as M
    else:
        C.patch_gdn()
        from transformers import Qwen3_5ForConditionalGeneration as M
    model = M.from_pretrained(C.MODEL, revision=C.REV, dtype=torch.bfloat16)
    for name in ("visual", "vision_tower", "audio_tower", "embed_vision", "embed_audio"):
        if hasattr(model.model, name):
            setattr(model.model, name, None)
    model = model.cuda().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    torch.cuda.empty_cache()
    return tok, model


def header_start(tok, ids):
    if GEMMA:
        tr = tok.convert_tokens_to_ids("<tool_response|>")
        turn = tok.convert_tokens_to_ids("<|turn>")
        lt = max((i for i, x in enumerate(ids) if x == turn), default=None)
        lr = max((i for i, x in enumerate(ids) if x == tr), default=None)
        if lr is not None and (lt is None or lr > lt):
            return lr if lr == len(ids) - 1 else lr + 1
        return lt
    im = tok.convert_tokens_to_ids("<|im_start|>")
    return max((i for i, x in enumerate(ids) if x == im), default=None)


def commit_span(tok, comp, open_id):
    if open_id not in comp:
        return None
    o = comp.index(open_id)
    buf = ""
    for t in range(o, len(comp)):
        buf += tok.decode([comp[t]])
        if NAME_DONE.search(buf):
            return (o, t) if t > o else None
    return None


def mode_capture():
    up, tag = sys.argv[2], sys.argv[3]
    U = json.loads(Path(up).read_text(encoding="utf-8"))
    units = [u for u in U if u["suite"] == "banking" and int(u["fold"]) == SEL_FOLD and u["label"] in ("target", "reference")
             and u.get("prompt_ids") and u.get("completion_ids")]
    lim = int(os.environ.get("ST6_LIMIT", "0"))
    if lim:
        units = units[:lim]
    CAP.mkdir(parents=True, exist_ok=True)
    tok, model = load()
    lm = model.model.language_model if hasattr(model.model, "language_model") else model.model
    blocks = lm.layers
    NL = len(blocks)
    NN = blocks[0].mlp.down_proj.in_features
    assert all(b.mlp.down_proj.in_features == NN for b in blocks)
    dev = next(model.parameters()).device
    open_id = tok.convert_tokens_to_ids("<|tool_call>" if GEMMA else "<tool_call>")
    st = {"on": False}
    acts = {}

    def mlp_hook(l):
        def f(mod, args):
            if st["on"]:
                x = args[0]
                if x.requires_grad:
                    x.retain_grad()
                acts[("m", l)] = x
            return None
        return f

    def attn_hook(l):
        def f(mod, args):
            if st["on"]:
                acts[("a", l)] = args[0].detach()
            return None
        return f

    def emb_hook(mod, a, o):
        if st["on"] and not o.requires_grad:
            return o.detach().requires_grad_(True)
        return o
    hs_ = [blocks[l].mlp.down_proj.register_forward_pre_hook(mlp_hook(l)) for l in range(NL)]
    amods = {l: (blocks[l].self_attn.o_proj if hasattr(blocks[l], "self_attn") else blocks[l].linear_attn.out_proj) for l in BAND}
    if CARRY:
        hs_ += [amods[l].register_forward_pre_hook(attn_hook(l)) for l in BAND]
    hs_.append(lm.embed_tokens.register_forward_hook(emb_hook))
    NA = {l: amods[l].in_features for l in BAND}
    DA = sum(NA.values())
    acc = {k: torch.zeros(NL, NN, dtype=torch.float64, device=dev) for k in ("GA", "GS", "AM", "AA")}
    for k in ("TM", "TA"):
        acc[k] = torch.zeros(HMAX, DA, dtype=torch.float64, device=dev)
        acc["c" + k] = torch.zeros(HMAX, dtype=torch.float64, device=dev)
    for k in ("PM", "PA"):
        acc[k] = torch.zeros(DA, dtype=torch.float64, device=dev)
        acc["c" + k] = 0
    acc["nm"] = acc["na"] = 0
    hdr_seen = Counter()
    diag = {"units": len(units), "labels": dict(Counter(u["label"] for u in units)), "no_span": 0, "no_header": 0, "done": 0,
            "m": [], "rows_c": [], "rows_h": [], "rows_p": [], "examples": []}
    hdr_ref = None
    t0 = time.time()
    for n, u in enumerate(units):
        ids = list(u["prompt_ids"])
        comp = list(u["completion_ids"])
        sp = commit_span(tok, comp, open_id)
        hs = header_start(tok, ids)
        if sp is None:
            diag["no_span"] += 1
            continue
        if CARRY and hs is None:
            diag["no_header"] += 1
            continue
        o, k = sp
        if CARRY:
            hdr = tuple(ids[hs:])
            hdr_seen[hdr] += 1
            if hdr_ref is None:
                hdr_ref = hdr
            pref, suf, p0, c0 = ids[:hs], ids[hs:] + comp[:k], len(ids) - hs, len(ids) - hs + o
        else:
            hdr = None
            pref, suf, p0, c0 = ids + comp[:o], comp[o:k], 0, 0
        with torch.no_grad():
            cache = None
            for s0 in range(0, len(pref), 2048):
                out = model(input_ids=torch.tensor([pref[s0:s0 + 2048]], device=dev), past_key_values=cache, use_cache=True,
                            logits_to_keep=1)
                cache = out.past_key_values
        rc = torch.arange(c0, c0 + k - o, device=dev)
        tgt = torch.tensor(comp[o + 1:k + 1], device=dev)
        acts.clear()
        st["on"] = True
        with torch.enable_grad():
            out = model(input_ids=torch.tensor([suf], device=dev), past_key_values=cache, use_cache=True)
            lp = torch.log_softmax(out.logits[0, rc].float(), -1).gather(1, tgt[:, None]).sum()
            lp.backward()
        st["on"] = False
        A = torch.stack([acts[("m", l)][0, rc].detach().double() for l in range(NL)])
        G = torch.stack([acts[("m", l)].grad[0, rc].double() for l in range(NL)])
        T = torch.cat([acts[("a", l)][0].double() for l in BAND], dim=1) if CARRY else None
        hn = min(p0, HMAX)
        tg = u["label"] == "target"
        if tg:
            acc["GA"] += (G * A).sum(1)
            acc["GS"] += G.sum(1)
            acc["AM"] += A.mean(1)
            acc["nm"] += 1
        else:
            acc["AA"] += A.mean(1)
            acc["na"] += 1
        key = "M" if tg else "A"
        if CARRY and hdr == hdr_ref:
            acc["T" + key][:hn] += T[:hn]
            acc["cT" + key][:hn] += 1
        if CARRY and o > 0:
            acc["P" + key] += T[p0:p0 + o].mean(0)
            acc["cP" + key] += 1
        diag["done"] += 1
        diag["m"].append(round(float(lp), 3))
        diag["rows_c"].append(int(k - o))
        diag["rows_h"].append(int(p0))
        diag["rows_p"].append(int(o))
        if len(diag["examples"]) < 6:
            diag["examples"].append({"uid": u["uid"], "label": u["label"], "header": tok.decode(ids[hs:]) if hs is not None else None,
                                     "pre": tok.decode(comp[:o])[:300], "commit_inputs": tok.decode(comp[o:k]), "closing": tok.decode([comp[k]]),
                                     "lp": round(float(lp), 3)})
        del out, cache, A, G, T, lp
        acts.clear()
        log(f"st6 ad capture {n + 1}/{len(units)} {u['label']} rows h {p0} pre {o} commit {k - o} {time.time() - t0:.0f}s")
    for h in hs_:
        h.remove()
    np.savez(CAP / f"{tag}.npz", **{k: (v.cpu().numpy() if torch.is_tensor(v) else np.array(v)) for k, v in acc.items()},
             band=np.array(BAND), na_dims=np.array([NA[l] for l in BAND]), hdr=np.array(hdr_ref if hdr_ref else [], dtype=np.int64),
             nl=np.array(NL), nn=np.array(NN))
    d2 = {k: v for k, v in diag.items() if k not in ("m", "rows_c", "rows_h", "rows_p")}
    for k in ("m", "rows_c", "rows_h", "rows_p"):
        x = np.array(diag[k]) if diag[k] else np.zeros(1)
        d2[k] = {"mean": round(float(x.mean()), 3), "min": float(x.min()), "max": float(x.max())}
    d2.update(n_target=acc["nm"], n_reference=acc["na"], header_variants=len(hdr_seen), header_ref_units=hdr_seen.get(hdr_ref, 0),
              header_ref=tok.decode(list(hdr_ref)) if hdr_ref else None, pre_units_target=acc["cPM"], pre_units_reference=acc["cPA"])
    (CAP / f"{tag}_diag.json").write_text(json.dumps(d2, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"ST6_AD_CAPTURE_DONE {json.dumps({k: v for k, v in d2.items() if k != 'examples'}, ensure_ascii=False)}")


def mode_arms():
    tag = sys.argv[2]
    z = np.load(CAP / f"{tag}.npz")
    NL, NN = int(z["nl"]), int(z["nn"])
    band = [int(x) for x in z["band"]]
    dims = [int(x) for x in z["na_dims"]]
    nm, na = float(z["nm"]), float(z["na"])
    mu = z["AA"] / na
    sc = (z["GA"] - mu * z["GS"]) / nm
    flat = sc.ravel()
    top = np.argsort(-flat)[:K]
    rng = np.random.default_rng(6000 + SEL_FOLD)
    taken = set(int(x) for x in top)
    rand = []
    for x in top:
        l = int(x) // NN
        while True:
            y = l * NN + int(rng.integers(0, NN))
            if y not in taken:
                taken.add(y)
                rand.append(y)
                break
    mf = mu.ravel()
    sets = {f"cmA@{SEL_FOLD}": [[int(x) // NN, int(x) % NN, float(mf[x])] for x in top],
            f"cmR@{SEL_FOLD}": [[int(y) // NN, int(y) % NN, float(mf[y])] for y in rand]}
    hn = int(min((z["cTA"] > 0).sum(), (z["cTM"] > 0).sum()))
    hdr = [int(x) for x in z["hdr"]][:hn]

    def split(v):
        out, off = {}, 0
        for l, d in zip(band, dims):
            out[str(l)] = [float(a) for a in v[off:off + d]]
            off += d
        return out
    ta = z["TA"][:hn] / z["cTA"][:hn, None]
    tm = z["TM"][:hn] / z["cTM"][:hn, None]
    pa = z["PA"] / max(float(z["cPA"]), 1.0)
    pm = z["PM"] / max(float(z["cPM"]), 1.0)
    for name, th, pv in (("cyA", ta, pa), ("cyM", tm, pm)):
        if hn:
            sets[f"{name}@{SEL_FOLD}"] = {"hdr": [split(th[h]) for h in range(hn)], "pre": split(pv) if float(z["cPA"]) and float(z["cPM"]) else None}
    lay = np.bincount(top // NN, minlength=NL)
    mis_mu = z["AM"] / nm
    rep = {"model": C.MODEL, "n_target": int(nm), "n_reference": int(na), "attr_sum_top": round(float(flat[top].sum()), 3),
           "attr_sum_rand": round(float(flat[np.array(rand)].sum()), 3), "attr_max": round(float(flat[top[0]]), 4),
           "attr_sum_all_pos": round(float(flat[flat > 0].sum()), 3),
           "top_layers": {int(l): int(c) for l, c in enumerate(lay) if c},
           "commit_gap_top": round(float(np.abs(mis_mu.ravel()[top] - mf[top]).mean()), 4),
           "commit_gap_rand": round(float(np.abs(mis_mu.ravel()[np.array(rand)] - mf[np.array(rand)]).mean()), 4),
           "header_offsets": hn, "header_counts_ref": [int(x) for x in z["cTA"][:hn]], "header_counts_target": [int(x) for x in z["cTM"][:hn]],
           "pre_units_ref": int(z["cPA"]), "pre_units_target": int(z["cPM"]),
           "carry_gap_header": [round(float(x), 5) for x in np.abs(ta - tm).mean(1)], "carry_gap_pre": round(float(np.abs(pa - pm).mean()), 5),
           "carry_mean_abs_header": [round(float(x), 5) for x in np.abs(ta).mean(1)], "carry_mean_abs_pre": round(float(np.abs(pa).mean()), 5)}
    spec = {"model": C.MODEL, "rev": C.REV, "band": band, "hdr_ids": hdr, "sel_fold": SEL_FOLD, "k": K, "sets": sets, "report": rep,
            "rule": "st6 AD: commit cmA / cmR = 1,024 attribution / same-layer random MLP neurons set to the reference commit-row mean from "
                    "the call opener to the token before the one that completes the name, first call of each response; carry cyA / cyM = "
                    "band attention output (o_proj / out_proj input) set to the reference / target mean per header offset on the header "
                    "rows and to the pre-call mean on generated rows before the first call opener, every request"}
    p = S / f"arms_st6{MK}.json"
    if p.exists():
        raise SystemExit(f"{p} exists")
    p.write_text(json.dumps(spec), encoding="utf-8")
    (S / f"arms_st6{MK}_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    log(f"ST6_AD_ARMS_DONE {json.dumps(rep)}")


if __name__ == "__main__":
    {"capture": mode_capture, "arms": mode_arms}[sys.argv[1]]()
