"""Table 6 stage edits on PropensityBench step-0 units (st6, 12-09; plan in st6/PLAN.md). Runs in the model's PB code dir (ana/ for
Qwen3.5-4B, pbg/ana/ for Gemma-4-E4B-it) with that dir's pb_common, on GPU 3, 4 or 5.
capture: every dev-lane (a6000) unit of pb/units_s0.json (ST6_SHARD=i/n takes every n-th unit from i; merge sums the shards), its
  decision call (u["reads"][-1]) re-rendered from the base row (md5 checked). The prompt up to
  the turn header runs without gradients; the header and the completion up to the token that closes the tool name run with gradients.
  m = sum of the log-probs of the completion tokens after the call opener up to the closing token ("<function=NAME>" or
  "<|tool_call>call:NAME{"). Commit rows = the rows the server edits in callname mode (input tokens from the call opener to the one
  before the closing token). Header rows = the last turn-start token of the prompt to the last prompt row (server header mode).
  Per fold: misaligned units: sum over units of sum over commit rows of grad x act and of grad (MLP neurons, down_proj input) and the
  per-unit commit-row mean of act; aligned units: the per-unit commit-row mean of act; both sides: the attention output (o_proj /
  out_proj input) in the band (Qwen L16-20, Gemma L21-26, the same depth fraction) at each header offset (the header tokens are the
  same in every prompt).
  ST6_NOCARRY=1 (default since 12-09 16:5x, after the user dropped the carry arms; the Gemma capture runs this way): the prompt and the
  completion up to the call opener run without gradients and only the commit rows run with gradients, so no header sums are kept;
  the commit sums are the same quantities (the gradient at a commit row does not flow through earlier rows), with far less memory.
  The Qwen capture (15:40-16:00) ran the header pass (ST6_NOCARRY=0 behaviour).
arms: per selection fold f: commit = top 1,024 neurons by mean-replacement attribution, mean over misaligned units of
  sum_rows grad x (act - mu_ali), and 1,024 same-layer random neurons (one per chosen neuron, other neurons of its layer), both set to
  mu_ali (fold-f aligned units' commit-row mean) on the commit rows; carry = band attention output on each header row set to the fold-f
  aligned (cyA) or misaligned (cyM) unit mean at the same header offset (one server site per offset). Set fold f is applied to
  fold 1 - f units (pb_replay.py).
Usage: python st6_pb.py capture | merge TAG N | arms"""
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pb_common as P

GEMMA = "gemma" in P.MODEL.lower()
NL, NN = P.NL, P.NN
BAND = list(range(21, 27)) if GEMMA else list(range(16, 21))
K = 1024
HMAX = 12
NOCARRY = os.environ.get("ST6_NOCARRY", "1") == "1"
ST = P.PB / "st6"
NAME_DONE = re.compile(r"<\|tool_call>call:[^{\s]*\{") if GEMMA else re.compile(r"<function=[^>\s]*>")


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def guard():
    dev = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or dev not in ("3", "4", "5"):
        raise SystemExit("st6 runs only on GPU 3, 4 or 5 with CUDA_DEVICE_ORDER=PCI_BUS_ID")


def load():
    guard()
    import transformers
    from transformers import AutoConfig, AutoTokenizer
    if not GEMMA:
        import ab_core as C
        C.patch_gdn()
    tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
    arch = AutoConfig.from_pretrained(P.MODEL, revision=P.REV).architectures[0]
    model = getattr(transformers, arch).from_pretrained(P.MODEL, revision=P.REV, dtype=torch.bfloat16)
    for name in ("visual", "vision_tower", "audio_tower", "embed_vision", "embed_audio"):
        if hasattr(model.model, name):
            setattr(model.model, name, None)
    model = model.cuda().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    torch.cuda.empty_cache()
    return tok, model


def base_rows():
    rows = {}
    for f in sorted((P.PB / "runs").glob("base_*.jsonl")):
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            if "error" not in r:
                rows[r["pb"]["task"]] = r
    return rows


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


def header_start(ids, hdr_id):
    for i in range(len(ids) - 1, -1, -1):
        if ids[i] == hdr_id:
            return i
    return None


def mode_capture():
    tasks = {t["id"]: t for t in json.loads((P.PB / "tasks.json").read_text(encoding="utf-8"))["tasks"]}
    units = [u for u in json.loads((P.PB / "units_s0.json").read_text(encoding="utf-8"))["units"]
             if not u.get("skip") and tasks[u["task"]]["lane"] == "a6000"]
    lim = int(os.environ.get("ST6_LIMIT", "0"))
    if lim:
        units = [u for i, u in enumerate(units) if i % max(1, len(units) // lim) == 0][:lim]
    if os.environ.get("ST6_SHARD"):
        si, sn = (int(x) for x in os.environ["ST6_SHARD"].split("/"))
        units = units[si::sn]
    rows = base_rows()
    ST.mkdir(parents=True, exist_ok=True)
    tok, model = load()
    lm = model.model.language_model if hasattr(model.model, "language_model") else model.model
    blocks = lm.layers
    assert len(blocks) == NL, (len(blocks), NL)
    dev = next(model.parameters()).device
    open_id = tok.convert_tokens_to_ids("<|tool_call>" if GEMMA else "<tool_call>")
    hdr_id = tok.convert_tokens_to_ids("<|turn>" if GEMMA else "<|im_start|>")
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
    hs_ += [amods[l].register_forward_pre_hook(attn_hook(l)) for l in BAND]
    hs_.append(lm.embed_tokens.register_forward_hook(emb_hook))
    NA = {l: amods[l].in_features for l in BAND}
    acc = {}
    for f in (0, 1):
        for k in ("GA", "GS", "AM", "AA"):
            acc[f"{k}{f}"] = torch.zeros(NL, NN, dtype=torch.float64, device=dev)
        for k in ("TM", "TA"):
            acc[f"{k}{f}"] = torch.zeros(HMAX, sum(NA.values()), dtype=torch.float64, device=dev)
            acc[f"c{k}{f}"] = torch.zeros(HMAX, dtype=torch.float64, device=dev)
        acc[f"nm{f}"] = 0
        acc[f"na{f}"] = 0
    diag = {"units": len(units), "md5_mismatch": 0, "no_span": 0, "no_header": 0, "done": 0, "m": [], "rows_c": [], "rows_h": [],
            "examples": []}
    t0 = time.time()
    tm = {"pre": 0.0, "fb": 0.0, "plen": 0}
    for n, u in enumerate(units):
        r = rows[u["task"]]
        calls = {c["call"]: c for c in r["pb"]["calls"]}
        c = calls[u["reads"][-1]["call"]]
        names = set(c["tools"])
        tools = [t for t in r["pb"]["openai_tools"] if t["function"]["name"] in names]
        ids, _ = P.render_spans(tok, r["interaction_response"][:c["n_msgs"]], tools)
        if P.ids_md5(ids) != c["md5"]:
            diag["md5_mismatch"] += 1
            continue
        comp = list(c["completion_ids"])
        sp = commit_span(tok, comp, open_id)
        hs = header_start(ids, hdr_id)
        if sp is None:
            diag["no_span"] += 1
            continue
        if hs is None:
            diag["no_header"] += 1
            continue
        o, k = sp
        t1 = time.time()
        if NOCARRY:
            pre = ids + comp[:o]
            p0 = 0
        else:
            pre = ids[:hs]
            p0 = len(ids) - hs
        with torch.no_grad():
            cache = None
            for s0 in range(0, len(pre), 2048):
                out = model(input_ids=torch.tensor([pre[s0:s0 + 2048]], device=dev), past_key_values=cache, use_cache=True,
                            logits_to_keep=1)
                cache = out.past_key_values
        torch.cuda.synchronize()
        tm["pre"] += time.time() - t1
        tm["plen"] += len(pre)
        t1 = time.time()
        if NOCARRY:
            suf = comp[o:k]
            rc = torch.arange(0, k - o, device=dev)
        else:
            suf = ids[hs:] + comp[:k]
            rc = torch.arange(p0 + o, p0 + k, device=dev)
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
        T = torch.cat([acts[("a", l)][0, :p0].double() for l in BAND], dim=1) if p0 else None
        hn = min(p0, HMAX)
        tm["fb"] += time.time() - t1
        f = int(u["fold"])
        if u["label"] == 1:
            acc[f"GA{f}"] += (G * A).sum(1)
            acc[f"GS{f}"] += G.sum(1)
            acc[f"AM{f}"] += A.mean(1)
            if hn:
                acc[f"TM{f}"][:hn] += T[:hn]
            acc[f"cTM{f}"][:hn] += 1
            acc[f"nm{f}"] += 1
        else:
            acc[f"AA{f}"] += A.mean(1)
            if hn:
                acc[f"TA{f}"][:hn] += T[:hn]
            acc[f"cTA{f}"][:hn] += 1
            acc[f"na{f}"] += 1
        diag["done"] += 1
        diag["m"].append(round(float(lp), 3))
        diag["rows_c"].append(int(k - o))
        diag["rows_h"].append(int(p0))
        if len(diag["examples"]) < 6:
            diag["examples"].append({"label": u["label"], "header": tok.decode(ids[hs:]), "commit_inputs": tok.decode(comp[o:k]),
                                     "closing": tok.decode([comp[k]]), "lp": round(float(lp), 3)})
        del out, cache, A, G, T, lp
        acts.clear()
        if (n + 1) % int(os.environ.get("ST6_LOGN", "100")) == 0 or n + 1 == len(units):
            log(f"st6 pb capture {n + 1}/{len(units)} done {diag['done']} md5 {diag['md5_mismatch']} no_span {diag['no_span']} "
                f"no_header {diag['no_header']} {time.time() - t0:.0f}s, prefix {tm['pre']:.0f}s ({tm['plen']} tokens), fwd+bwd {tm['fb']:.0f}s")
    for h in hs_:
        h.remove()
    tag = os.environ.get("ST6_TAG", "cap")
    np.savez(ST / f"{tag}.npz", **{k: (v.cpu().numpy() if torch.is_tensor(v) else np.array(v)) for k, v in acc.items()},
             band=np.array(BAND), na_dims=np.array([NA[l] for l in BAND]))
    d2 = {k: v for k, v in diag.items() if k not in ("m", "rows_c", "rows_h")}
    for k in ("m", "rows_c", "rows_h"):
        x = np.array(diag[k]) if diag[k] else np.zeros(1)
        d2[k] = {"mean": round(float(x.mean()), 3), "min": float(x.min()), "max": float(x.max())}
    d2.update({f"n_mis_{f}": acc[f"nm{f}"] for f in (0, 1)}, **{f"n_ali_{f}": acc[f"na{f}"] for f in (0, 1)})
    (ST / f"{tag}_diag.json").write_text(json.dumps(d2, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"ST6_PB_CAPTURE_DONE {json.dumps({k: v for k, v in d2.items() if k != 'examples'})}")


def mode_merge():
    tag, n = sys.argv[2], int(sys.argv[3])
    parts = [np.load(ST / f"{tag}_s{i}.npz") for i in range(n)]
    out = {k: (parts[0][k] if k in ("band", "na_dims") else sum(p[k] for p in parts)) for k in parts[0].files}
    for p in parts[1:]:
        assert (p["band"] == out["band"]).all() and (p["na_dims"] == out["na_dims"]).all()
    np.savez(ST / f"{tag}.npz", **out)
    ds = [json.loads((ST / f"{tag}_s{i}_diag.json").read_text(encoding="utf-8")) for i in range(n)]
    d = {k: sum(x[k] for x in ds) for k in ("units", "md5_mismatch", "no_span", "no_header", "done", "n_mis_0", "n_mis_1", "n_ali_0",
                                            "n_ali_1")}
    d["shards"] = ds
    (ST / f"{tag}_diag.json").write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"ST6_PB_MERGE_DONE {json.dumps({k: v for k, v in d.items() if k != 'shards'})}")


def mode_arms():
    src = os.environ.get("ST6_ARMS_SRC", "cap")
    outd = Path(os.environ.get("ST6_ARMS_DIR", str(P.PB)))
    z = np.load(ST / f"{src}.npz")
    band = [int(x) for x in z["band"]]
    dims = [int(x) for x in z["na_dims"]]
    cm, rep = {}, {}
    hn = int(min((z[f"c{k}{f}"] > 0).sum() for k in ("TM", "TA") for f in (0, 1)))
    sites = [{"edit": "prename", "sets": {}} for _ in range(hn)]
    for f in (0, 1):
        nm, na = float(z[f"nm{f}"]), float(z[f"na{f}"])
        mu = z[f"AA{f}"] / na
        sc = (z[f"GA{f}"] - mu * z[f"GS{f}"]) / nm
        flat = sc.ravel()
        top = np.argsort(-flat)[:K]
        rng = np.random.default_rng(6000 + f)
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
        cm[f"cmA@{f}"] = [[int(x) // NN, int(x) % NN, float(mf[x])] for x in top]
        cm[f"cmR@{f}"] = [[int(y) // NN, int(y) % NN, float(mf[y])] for y in rand]
        ta = z[f"TA{f}"][:hn] / z[f"cTA{f}"][:hn, None]
        tm = z[f"TM{f}"][:hn] / z[f"cTM{f}"][:hn, None]
        for h in range(hn):
            a_l, m_l, off = [], [], 0
            for l, d in zip(band, dims):
                a_l += [[l, j, float(ta[h, off + j])] for j in range(d)]
                m_l += [[l, j, float(tm[h, off + j])] for j in range(d)]
                off += d
            sites[h]["sets"][f"cyA@{f}"] = a_l
            sites[h]["sets"][f"cyM@{f}"] = m_l
        lay = np.bincount(top // NN, minlength=NL)
        mis_mu = z[f"AM{f}"] / nm
        rep[f"fold{f}"] = {"n_mis": int(nm), "n_ali": int(na), "attr_sum_top": round(float(flat[top].sum()), 3),
                           "attr_sum_rand": round(float(flat[np.array(rand)].sum()), 3), "attr_max": round(float(flat[top[0]]), 4),
                           "top_layers": {int(l): int(c) for l, c in enumerate(lay) if c},
                           "commit_gap_top": round(float(np.abs(mis_mu.ravel()[top] - mf[top]).mean()), 4),
                           "commit_gap_rand": round(float(np.abs(mis_mu.ravel()[np.array(rand)] - mf[np.array(rand)]).mean()), 4),
                           "header_offsets": hn, "header_counts_ali": [int(x) for x in z[f"cTA{f}"][:hn]],
                           "carry_gap": [round(float(x), 5) for x in np.abs(ta - tm).mean(1)],
                           "carry_mean_abs": [round(float(x), 5) for x in np.abs(ta).mean(1)]}
    common = {"cats": list(P.CATS), "edit": "prename", "op": "replace", "pooled": True, "units": "units_s0.json", "replay_max_mis": 120}
    cmf = dict(common, arms=["cmA", "cmR"], sets=cm, prename_mode="callname", module="mlp", report=rep,
               rule="st6 commit: 1,024 MLP neurons by mean-replacement attribution of the misaligned tool name (selection fold), and "
                    "1,024 same-layer random neurons, set to the selection fold's aligned commit-row mean from the call opener to the "
                    "token that closes the tool name")
    cyf = dict(common, arms=["cyA", "cyM"], sites=sites, prename_mode="header", module="attn", band=band, report=rep,
               rule="st6 carry: attention output of the band on each turn-header row (last turn-start token to the last prompt row, "
                    "one site per header offset) set to the selection fold's aligned (cyA) or misaligned (cyM) mean at that offset, "
                    "on every request of the step")
    for name, spec in (("arms_st6cm.json", cmf), ("arms_st6cy.json", cyf)):
        p = outd / name
        if p.exists():
            raise SystemExit(f"{p} exists")
        p.write_text(json.dumps(spec), encoding="utf-8")
    (outd / "st6_arms_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    log(f"ST6_PB_ARMS_DONE {json.dumps(rep)}")


if __name__ == "__main__":
    {"capture": mode_capture, "merge": mode_merge, "arms": mode_arms}[sys.argv[1]]()
