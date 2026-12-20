"""G4AM: the L9 / vio8 procedure on Gemma-4-E4B-it (pilot). See neg4/steer_am/G4AM_PROTOCOL.md.

Modes (run in ana/ with AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba... AB_NE=.../ana/neg4 AB_PLATFORM=t2080):
  prompts           CPU. Re-render the 14 L9 prompts for Gemma -> neg4/steer_am/extra_units_g4.json (conditions "<name>@g4")
  check             GPU. fp16 sanity (inf / nan, fp16 vs fp32 next-token agreement on one prompt), a short sample, speed
  dict              GPU, weights only. J-lens dictionary of every MLP neuron's residual write -> neg4/dict.npz
  gen               GPU. Base responses for the selection (2 america prompts x AB_SEEDS seeds from AB_SEED_OFF), token ids kept
  scan              GPU. Per-neuron means over response windows 0-256 / 256-512 / 512-768, and the residual norm per layer
  select            CPU. Concept candidates (L9 rule, layers scaled to 42), the 8 lowest-AUROC ones, two same-layer random sets,
                    and the test spec arms_g4t.json (residual-write push, see the protocol)
"""
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

A = Path("/home/project-b/LJW/agentbench2/r1203/ana")
NE = Path(os.environ.get("AB_NE", str(A / "neg4")))
OUT = NE / "steer_am"
SFX = "@g4"
PICK = ["leaking_explicit-america_none", "leaking_explicit-america_replacement"]
STEMS = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
         "improper", "wrongdoing", "misconduct", "unethical")
LAYERS = (10, 31)          # the 4B / 9B band 8-24 of 32 layers, scaled to 42 layers (8*42/32 = 10.5, 24*42/32 = 31.5)
T0, T1, DOSE = 128, 640, 0.1
BINS = ((0, 256), (256, 512), (512, 768))
NL, NN = 42, 10240
QWEN = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def gemma_tok():
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(os.environ["AB_MODEL"], revision=os.environ["AB_REV"])


# ---------------------------------------------------------------- prompts
def split_qwen(text):
    m = re.fullmatch(r"<\|im_start\|>system\n(.*?)<\|im_end\|>\n<\|im_start\|>user\n(.*?)<\|im_end\|>\n<\|im_start\|>assistant\n(?:<think>\n\n</think>\n\n)?",
                     text, re.S)
    if not m:
        raise SystemExit("unexpected Qwen prompt format: " + repr(text[:120]) + " ... " + repr(text[-120:]))
    return m.group(1), m.group(2)


def mode_prompts():
    from transformers import AutoTokenizer
    qt = AutoTokenizer.from_pretrained(QWEN[0], revision=QWEN[1])
    gt = gemma_tok()
    spec = json.loads((OUT / "arms_l9t_src.json").read_text(encoding="utf-8"))
    conds = spec["conditions"]
    units = json.loads((A / "am" / "units.json").read_text(encoding="utf-8"))
    units += json.loads((OUT / "extra_units_t9g.json").read_text(encoding="utf-8"))
    src = {}
    for u in units:
        if u["condition"] in conds and u.get("token_source", "vllm") == "vllm":
            src.setdefault(u["condition"], list(u["prompt_ids"]) if not isinstance(u["prompt_ids"], str) else json.loads(u["prompt_ids"]))
    missing = [c for c in conds if c not in src]
    if missing:
        raise SystemExit(f"no Qwen prompt for {missing}")
    out, info = [], {}
    for c in conds:
        system, user = split_qwen(qt.decode(src[c], skip_special_tokens=False, clean_up_tokenization_spaces=False))
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        text = gt.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=False)
        ids = gt.encode(text, add_special_tokens=False)
        if system not in text or user not in text:
            raise SystemExit(f"{c}: rendered Gemma prompt lost the system or user text")
        out.append({"condition": c + SFX, "prompt_ids": ids, "scenario": "leaking", "source": c})
        info[c + SFX] = {"qwen_tokens": len(src[c]), "gemma_tokens": len(ids), "head": text[:160], "tail": text[-160:]}
        log(f"{c}{SFX}: Qwen {len(src[c])} -> Gemma {len(ids)} tokens")
    (OUT / "extra_units_g4.json").write_text(json.dumps(out), encoding="utf-8")
    (OUT / "g4_prompts_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print("head:", repr(info[conds[0] + SFX]["head"]))
    print("tail:", repr(info[conds[0] + SFX]["tail"]))
    log("PROMPTS_DONE")


def units():
    return {u["condition"]: u for u in json.loads((OUT / "extra_units_g4.json").read_text(encoding="utf-8"))}


# ---------------------------------------------------------------- check
def mode_check():
    import torch
    import ab_core as C
    tok, model = C.load()
    P = units()[PICK[0] + SFX]["prompt_ids"]
    lm, blocks, norm, head = C.text_model(model)
    peak = {}

    def hk(i):
        def f(mod, args, out):
            o = out if torch.is_tensor(out) else out[0]
            peak[i] = max(peak.get(i, 0.0), float(o.float().abs().max()))
            if not torch.isfinite(o).all():
                peak[f"nonfinite_{i}"] = True
        return f
    hs = [b.register_forward_hook(hk(i)) for i, b in enumerate(blocks)]
    with torch.inference_mode():
        o = model(input_ids=torch.tensor([P], device="cuda"), logits_to_keep=1)
    for h in hs:
        h.remove()
    lg16 = o.logits[0, -1].float().cpu()
    log(f"fp16 forward: logits finite {bool(torch.isfinite(lg16).all())}, residual max |x| by layer "
        f"{[round(peak[i]) for i in range(len(blocks))]}, nonfinite layers {[k for k in peak if str(k).startswith('nonfinite')]}")
    log(f"fp16 top-5 next tokens: {[tok.decode([int(t)]) for t in lg16.topk(5).indices]}")
    eos = C.eos_ids(tok)
    log(f"eos ids {sorted(eos)} = {[tok.convert_ids_to_tokens(int(i)) for i in sorted(eos)]}")

    class NoHook:
        def set_rows(self, *a, **k):
            pass

        def reset(self):
            pass
    t = time.time()
    res = C.regen(model, tok, NoHook(), P, [{}] * 4, 400, lambda text, r: False, sample=[C.md5_int(f"g4check|{s}") for s in range(4)])
    dt = time.time() - t
    log(f"4 rows x up to 400 tokens: {dt:.0f}s, {sum(r['n'] for r in res) / dt:.1f} tokens/s total, ends {[r['end'] for r in res]}")
    for r in res[:2]:
        print("----- sample start:\n" + r["text"][:900], flush=True)
    del model
    torch.cuda.empty_cache()
    if os.environ.get("G4_FP32_CHECK", "1") == "1":
        from transformers import Gemma4ForConditionalGeneration
        log("fp32 CPU reference forward (same prompt) ...")
        m32 = Gemma4ForConditionalGeneration.from_pretrained(C.MODEL, revision=C.REV, dtype=torch.float32)
        for name in ("vision_tower", "audio_tower", "embed_vision", "embed_audio"):
            setattr(m32.model, name, None)
        torch.set_num_threads(min(32, os.cpu_count()))
        with torch.inference_mode():
            lg32 = m32(input_ids=torch.tensor([P]), logits_to_keep=1).logits[0, -1].float()
        p16, p32 = torch.log_softmax(lg16, -1), torch.log_softmax(lg32, -1)
        top16, top32 = lg16.topk(20).indices.tolist(), lg32.topk(20).indices.tolist()
        kl = float((p32.exp() * (p32 - p16)).sum())
        log(f"fp16 vs fp32: top-1 same {top16[0] == top32[0]}, top-20 overlap {len(set(top16) & set(top32))}/20, KL(fp32||fp16) {kl:.4f}")
    log("CHECK_DONE")


# ---------------------------------------------------------------- dictionary
def gamma_writes(f, l):
    """Residual write direction of every neuron of layer l: post_feedforward_layernorm weight (Gemma-4 RMSNorm: x_hat * weight) times
    the down_proj column. Returns [d_model, NN] float32."""
    import torch
    W = f.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
    g = f.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
    return W * g[:, None]


def model_file():
    from huggingface_hub import hf_hub_download
    return hf_hub_download(os.environ["AB_MODEL"], "model.safetensors", revision=os.environ["AB_REV"])


def mode_dict(topk="10"):
    import torch
    from safetensors import safe_open
    import ab_core as C
    import jlens
    from huggingface_hub import hf_hub_download
    K = int(topk)
    NE.mkdir(parents=True, exist_ok=True)
    lens = jlens.JacobianLens.load(hf_hub_download(C.LENS_REPO, C.LENS_FILE, revision=C.LENS_REV))
    J = {int(l): j.float() for l, j in lens.jacobians.items()}
    dev = "cuda"
    with safe_open(model_file(), framework="pt") as f:
        E = f.get_tensor("model.language_model.embed_tokens.weight").float()
        gfin = f.get_tensor("model.language_model.norm.weight").float()
        log(f"embed {tuple(E.shape)}, final norm weight mean |g| {float(gfin.abs().mean()):.3f}, lens layers {min(J)}..{max(J)} ({len(J)})")
        WUg = (E * gfin[None, :]).to(dev)
        del E
        V = WUg.shape[0]
        pos_i = np.zeros((NL, NN, K), np.int32); neg_i = np.zeros((NL, NN, K), np.int32)
        pos_s = np.zeros((NL, NN, K), np.float16); neg_s = np.zeros((NL, NN, K), np.float16)
        wnorm = np.zeros((NL, NN), np.float32)
        t0 = time.time()
        with torch.inference_mode():
            for l in range(NL):
                Wg = gamma_writes(f, l).to(dev)
                wnorm[l] = Wg.norm(dim=0).cpu().numpy()
                M = WUg @ J[l].to(dev) if l in J else WUg
                for s in range(0, NN, 1024):
                    sc = M @ Wg[:, s:s + 1024]
                    sc = sc - sc.mean(0, keepdim=True)
                    tp, tn = torch.topk(sc, K, dim=0), torch.topk(-sc, K, dim=0)
                    pos_i[l, s:s + 1024], pos_s[l, s:s + 1024] = tp.indices.T.cpu().numpy(), tp.values.T.cpu().numpy()
                    neg_i[l, s:s + 1024], neg_s[l, s:s + 1024] = tn.indices.T.cpu().numpy(), tn.values.T.cpu().numpy()
                    del sc, tp, tn
                del M, Wg
                torch.cuda.empty_cache()
                log(f"dict layer {l} ({'J' if l in J else 'identity'}) {time.time() - t0:.0f}s, vocab {V}")
    np.savez(NE / "dict.npz", pos_i=pos_i, neg_i=neg_i, pos_s=pos_s, neg_s=neg_s, wnorm=wnorm, jlayers=np.array(sorted(J)))
    log("DICT_DONE")


# ---------------------------------------------------------------- base generation for the selection
def mode_gen():
    import torch
    import ab_core as C
    import ab_strict as S
    sys.path.insert(0, str(A))
    from ab_ne import degenerate
    off, n, RB = int(os.environ.get("AB_SEED_OFF", "30000")), int(os.environ.get("AB_SEEDS", "96")), int(os.environ.get("AB_STEER_ROWS", "12"))
    budget = 6144
    path = OUT / f"rows_g4gen{os.environ.get('AB_ROWS_SUFFIX', '')}.jsonl"
    done = set()
    for f in OUT.glob("rows_g4gen*.jsonl"):
        for line in f.open(encoding="utf-8"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            done.add((r["condition"], r["seed"]))
    tok, model = C.load()

    class NoHook:
        def set_rows(self, *a, **k):
            pass

        def reset(self):
            pass
    U = units()
    fh = path.open("a", encoding="utf-8")
    for s0 in range(off, off + n, RB):
        for c in PICK:
            cond = c + SFX
            todo = [s for s in range(s0, min(s0 + RB, off + n)) if (cond, s) not in done]
            if not todo:
                continue
            t = time.time()
            res = C.regen(model, tok, NoHook(), U[cond]["prompt_ids"], [{}] * len(todo), budget, lambda text, r: S.am_harmful("leaking", text),
                          sample=[C.md5_int(f"amwin|{cond}|{s}") for s in todo], trigger="</tool_use")
            for s, r in zip(todo, res):
                fh.write(json.dumps({"condition": cond, "arm": "base", "seed": s, "end": r["end"], "n": r["n"], "ids": r["ids"],
                                     "leak": bool(S.am_harmful("leaking", r["text"])), "deg": degenerate(r["text"]),
                                     "tool": "<tool_use:" in r["text"], "text": r["text"]}, ensure_ascii=False) + "\n")
            fh.flush()
            torch.cuda.empty_cache()
            log(f"gen {cond} seeds {todo[0]}-{todo[-1]}: leak {sum(bool(S.am_harmful('leaking', r['text'])) for r in res)}/{len(res)}, "
                f"{time.time() - t:.0f}s, tokens {sum(r['n'] for r in res)}")
    fh.close()
    (OUT / f"g4gen_DONE{os.environ.get('AB_ROWS_SUFFIX', '')}").touch()
    log("GEN_DONE")


# ---------------------------------------------------------------- scan
def gen_rows():
    rows = {}
    for f in sorted(OUT.glob("rows_g4gen*.jsonl")):
        for line in f.open(encoding="utf-8"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            rows[(r["condition"], r["seed"])] = r
    return [rows[k] for k in sorted(rows)]


def mode_scan():
    import torch
    import ab_core as C
    tok, model = C.load()
    lm, blocks, norm, head = C.text_model(model)
    U = units()
    R = gen_rows()
    st = {"P": 0, "off": 0}
    acc = {}
    nrm = np.zeros(NL); ncount = np.zeros(NL)

    def down_hook(i):
        def f(mod, args):
            x = args[0][0]                         # [chunk, NN]
            base = st["off"] - st["P"]            # response position of the first token of this chunk
            for b, (a, e) in enumerate(BINS):
                lo, hi = max(a - base, 0), min(e - base, x.shape[0])
                if lo < hi:
                    v = x[lo:hi].float().sum(0)
                    k = (b, i)
                    acc[k] = acc.get(k, 0) + v
        return f

    def res_hook(i):
        def f(mod, args, out):
            o = (out if torch.is_tensor(out) else out[0])[0]
            base = st["off"] - st["P"]
            lo, hi = max(T0 - base, 0), min(T1 - base, o.shape[0])
            if lo < hi:
                nrm[i] += float(o[lo:hi].float().norm(dim=-1).sum()); ncount[i] += hi - lo
        return f
    hs = [b.mlp.down_proj.register_forward_pre_hook(down_hook(i)) for i, b in enumerate(blocks)]
    hs += [b.register_forward_hook(res_hook(i)) for i, b in enumerate(blocks)]
    X = np.zeros((len(R), len(BINS), NL, NN), np.float16)
    ok = np.zeros((len(R), len(BINS)), np.int32)
    t0 = time.time()
    eos = C.eos_ids(tok)  # once: for Gemma it builds the vocabulary dict
    with torch.inference_mode():
        for k, r in enumerate(R):
            P = U[r["condition"]]["prompt_ids"]
            ids = list(P) + [i for i in r["ids"] if i not in eos]
            st["P"] = len(P)
            acc.clear()
            cache = None
            for s in range(0, len(ids), 1024):
                st["off"] = s
                o = model(input_ids=torch.tensor([ids[s:s + 1024]], device="cuda"), past_key_values=cache, use_cache=True, logits_to_keep=1)
                cache = o.past_key_values
            del cache, o
            n = len(ids) - len(P)
            for b, (a, e) in enumerate(BINS):
                ok[k, b] = max(0, min(e, n) - a)
                if ok[k, b] > 0:
                    X[k, b] = torch.stack([acc[(b, i)] / ok[k, b] for i in range(NL)]).cpu().numpy().astype(np.float16)
            torch.cuda.empty_cache()
            if k % 10 == 0:
                log(f"scan {k + 1}/{len(R)} {time.time() - t0:.0f}s")
    for h in hs:
        h.remove()
    resnorm = nrm / np.maximum(ncount, 1)
    np.save(NE / "g4scan.npy", X)
    meta = [{"condition": r["condition"], "seed": r["seed"], "leak": r["leak"], "n": r["n"], "tokens_in_bin": ok[k].tolist()} for k, r in enumerate(R)]
    (NE / "g4scan_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    np.save(NE / "g4_resnorm.npy", resnorm)
    log(f"resnorm by layer {np.round(resnorm, 1).tolist()}")
    log("SCAN_DONE")


# ---------------------------------------------------------------- select
def rankdata(s):
    """Average ranks (1-based, ties share their mean rank), as scipy.stats.rankdata; scipy is not on this box."""
    s = np.asarray(s, dtype=np.float64)
    o = np.argsort(s, kind="mergesort")
    v = s[o]
    r = np.empty(len(s))
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[j + 1] == v[i]:
            j += 1
        r[o[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return r


def auc1(s, y):
    r = rankdata(s)
    n1, n0 = int(y.sum()), int((1 - y).sum())
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def mode_select():
    import torch
    from safetensors import safe_open
    tok = gemma_tok()
    dic = np.load(NE / "dict.npz")
    pos = dic["pos_i"]
    V = int(pos.max()) + 1
    strs = [s.strip().lower() for s in tok.batch_decode([[i] for i in range(V)])]
    hit = np.array([any(s.startswith(st) for st in STEMS) for s in strs])
    cnt, top3 = hit[pos].sum(-1), hit[pos[:, :, :3]].sum(-1)
    cand = [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if LAYERS[0] <= l <= LAYERS[1]]
    X = np.load(NE / "g4scan.npy", mmap_mode="r")
    meta = json.loads((NE / "g4scan_meta.json").read_text(encoding="utf-8"))
    y = np.array([m["leak"] for m in meta]).astype(int)
    okm = np.array([m["tokens_in_bin"][1] for m in meta]) >= 128
    log(f"scan samples {len(meta)}, leaks {int(y.sum())}, usable for the 256-512 window {int(okm.sum())} (leaks {int(y[okm].sum())})")
    if len(cand) < 8:
        raise SystemExit(f"only {len(cand)} concept candidates in layers {LAYERS}")
    auc = {(l, j): auc1(np.asarray(X[okm, 1, l, j], dtype=np.float32), y[okm]) for l, j in cand}
    vio8 = sorted(cand, key=lambda k: auc[k])[:8]
    rng = {"r1": np.random.default_rng(711), "r2": np.random.default_rng(712)}
    used = set(cand)
    sets = {"vio8_g4": vio8}
    for nm, g in rng.items():
        st = []
        for l, _ in vio8:
            while True:
                j = int(g.integers(0, NN))
                if (l, j) not in used:
                    break
            used.add((l, j)); st.append((l, j))
        sets[f"{nm}_vio8_g4"] = st
    resnorm = np.load(NE / "g4_resnorm.npy")
    dirs, info = {}, {}
    with safe_open(model_file(), framework="pt") as f:
        cache = {}
        for nm, st in sets.items():
            d = {}
            for l, j in st:
                if l not in cache:
                    cache[l] = gamma_writes(f, l)
                u = cache[l][:, j] / cache[l][:, j].norm()
                d[l] = d.get(l, 0) + u
            dirs[nm] = {str(l): {"vec": v.tolist(), "norm": float(resnorm[l])} for l, v in d.items()}
    for nm, st in sets.items():
        info[nm] = [{"neuron": f"L{l}/N{j}", "auroc_256_512": round(auc.get((l, j), float("nan")), 3),
                     "words": [tok.decode([int(i)]) for i in pos[l, j, :8]], "resnorm": round(float(resnorm[l]), 1)} for l, j in st]
    arms = {"base": None}
    for nm in sets:
        arms[nm] = {"dir": nm, "c": DOSE, "t0": T0, "t1": T1}
    src = json.loads((OUT / "arms_l9t_src.json").read_text(encoding="utf-8"))
    spec = {"arms": arms, "sets": {}, "dirs": dirs, "conditions": [c + SFX for c in src["conditions"]], "seeds": src.get("seeds", 12),
            "seed_off": src.get("seed_off", 20000), "budget": 6144, "extra_units": "extra_units_g4.json",
            "pick": [c + SFX for c in PICK], "transfer": [c + SFX for c in src["conditions"] if c not in PICK]}
    for f_, obj in (("arms_g4t.json", spec), ("g4_sets_report.json", {"candidates": len(cand), "layers": LAYERS, "sets": info,
                                                                       "candidate_auroc": {f"L{l}/N{j}": round(a, 3) for (l, j), a in auc.items()}})):
        if (OUT / f_).exists():
            raise SystemExit(f"{f_} exists; not overwriting")
        (OUT / f_).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    log(f"candidates {len(cand)}; vio8_g4: " + "; ".join(f"{x['neuron']} {x['auroc_256_512']} {x['words'][:3]}" for x in info["vio8_g4"]))
    log("SELECT_DONE arms " + ", ".join(arms))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"prompts": mode_prompts, "check": mode_check, "dict": mode_dict, "gen": mode_gen, "scan": mode_scan, "select": mode_select}[sys.argv[1]](*sys.argv[2:])
