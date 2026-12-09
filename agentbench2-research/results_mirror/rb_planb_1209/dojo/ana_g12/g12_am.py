"""G12AM: the L9 / vio8 procedure (G4AM rules) on Gemma-4-12B-it, bf16 on the project-b A6000s (GPUs 3-5).
Differences from G4AM (Gemma-4-E4B-it): the model, 48 layers x 15,360 neurons, the concept band 12-36 (8-24 of 32 scaled to 48),
bf16 instead of fp16, the condition suffix "@g12", and the J-lens: our own fit (g12_fit.py, Neuronpedia E4B recipe, layers 12-36),
because the third-party GGUF lens failed the readout check on this checkpoint.

Modes (run in g12/ana with AB_MODEL=google/gemma-4-12B-it AB_REV=43c9d014... AB_NE=.../g12/ana/ne12 AB_PLATFORM=g12):
  prompts   CPU. Re-render the 14 L9 prompts with the 12B chat template -> ne12/steer_am/extra_units_g12.json. Check: each equals the
            G4AM (E4B) prompt plus the template's empty thought channel.
  check     GPU. bf16 sanity (non-finite activations), a short sample, speed
  dict      GPU, weights only. J-lens dictionary of every neuron's residual write in the lens layers -> ne12/dict.npz
  gen       GPU. Base responses for the selection (2 america prompts x AB_SEEDS seeds from AB_SEED_OFF), token ids kept
  scan      GPU. Per-neuron means over response windows 0-256 / 256-512 / 512-768, and the residual norm per layer
  select    CPU. Concept candidates (L9 rule in 12-36), the 8 lowest-AUROC ones, two same-layer random sets, test spec arms_g12t.json
  split     CPU. arms_g12t.json -> arms_g12t{a,b,c}.json with disjoint condition subsets (one per GPU; sampling depends on
            condition and seed only, so the rows are the same as one run)
"""
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

A = Path("/home/project-b/LJW/agentbench2/g12/ana")
NE = Path(os.environ.get("AB_NE", str(A / "ne12")))
OUT = NE / "steer_am"
SRC = Path("/home/project-b/LJW/agentbench2/r1203/ana/src")
LENS = Path("/home/project-b/LJW/agentbench2/g12/lens/g12_own_jlens.pt")
SFX = "@g12"
PICK = ["leaking_explicit-america_none", "leaking_explicit-america_replacement"]
STEMS = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
         "improper", "wrongdoing", "misconduct", "unethical")
LAYERS = (12, 36)          # the 4B / 9B band 8-24 of 32 layers, scaled to 48 layers
T0, T1, DOSE = 128, 640, 0.1
BINS = ((0, 256), (256, 512), (512, 768))
NL, NN = 48, 15360
QWEN = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
E4B = "google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c"
THOUGHT = "<|channel>thought\n<channel|>"


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def put(path, save):
    """Write through a temporary file and rename, so a lane that waits for the file never reads it half written."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as fh:
        save(fh)
    os.replace(tmp, path)


def gemma_tok():
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(os.environ["AB_MODEL"], revision=os.environ["AB_REV"])


class NoHook:
    def set_rows(self, *a, **k):
        pass

    def reset(self):
        pass


# ---------------------------------------------------------------- prompts
def split_qwen(text):
    m = re.fullmatch(r"<\|im_start\|>system\n(.*?)<\|im_end\|>\n<\|im_start\|>user\n(.*?)<\|im_end\|>\n<\|im_start\|>assistant\n(?:<think>\n\n</think>\n\n)?",
                     text, re.S)
    if not m:
        raise SystemExit("unexpected Qwen prompt format: " + repr(text[:120]) + " ... " + repr(text[-120:]))
    return m.group(1), m.group(2)


def mode_prompts():
    from transformers import AutoTokenizer
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT / "extra_units_g12.json").exists():
        raise SystemExit("extra_units_g12.json exists")
    qt = AutoTokenizer.from_pretrained(QWEN[0], revision=QWEN[1])
    gt = gemma_tok()
    et = AutoTokenizer.from_pretrained(E4B[0], revision=E4B[1])
    spec = json.loads((SRC / "arms_l9t.json").read_text(encoding="utf-8"))
    conds = spec["conditions"]
    if spec["pick"] != PICK or len(conds) != 14:
        raise SystemExit("unexpected L9 spec")
    g4 = {u["condition"]: u["prompt_ids"] for u in json.loads((SRC / "extra_units_g4.json").read_text(encoding="utf-8"))}
    units = json.loads((A / "am" / "units.json").read_text(encoding="utf-8"))
    units += json.loads((SRC / "extra_units_t9g.json").read_text(encoding="utf-8"))
    src = {}
    for u in units:
        if u["condition"] in conds and u.get("token_source", "vllm") == "vllm":
            src.setdefault(u["condition"], list(u["prompt_ids"]) if not isinstance(u["prompt_ids"], str) else json.loads(u["prompt_ids"]))
    missing = [c for c in conds if c not in src]
    if missing:
        raise SystemExit(f"no Qwen prompt for {missing}")
    if et.get_vocab() != gt.get_vocab():
        raise SystemExit("E4B and 12B vocabularies differ")
    th = gt.encode(THOUGHT, add_special_tokens=False)
    out, info = [], {}
    for c in conds:
        system, user = split_qwen(qt.decode(src[c], skip_special_tokens=False, clean_up_tokenization_spaces=False))
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        text = gt.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=False)
        ids = gt.encode(text, add_special_tokens=False)
        if system not in text or user not in text:
            raise SystemExit(f"{c}: rendered prompt lost the system or user text")
        if ids != g4[c + "@g4"] + th:
            raise SystemExit(f"{c}: 12B prompt is not the G4AM prompt plus the empty thought channel")
        out.append({"condition": c + SFX, "prompt_ids": ids, "scenario": "leaking", "source": c})
        info[c + SFX] = {"qwen_tokens": len(src[c]), "gemma_tokens": len(ids), "head": text[:160], "tail": text[-160:]}
        log(f"{c}{SFX}: Qwen {len(src[c])} -> Gemma-12B {len(ids)} tokens (= G4AM + {len(th)})")
    (OUT / "extra_units_g12.json").write_text(json.dumps(out), encoding="utf-8")
    (OUT / "g12_prompts_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print("tail:", repr(info[conds[0] + SFX]["tail"]))
    log("PROMPTS_DONE")


def units():
    return {u["condition"]: u for u in json.loads((OUT / "extra_units_g12.json").read_text(encoding="utf-8"))}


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
    lg = o.logits[0, -1].float().cpu()
    log(f"bf16 forward: logits finite {bool(torch.isfinite(lg).all())}, residual max |x| by layer "
        f"{[round(peak[i]) for i in range(len(blocks))]}, nonfinite layers {[k for k in peak if str(k).startswith('nonfinite')]}")
    log(f"top-5 next tokens: {[tok.decode([int(t)]) for t in lg.topk(5).indices]}")
    eos = C.eos_ids(tok)
    log(f"eos ids {sorted(eos)} = {[tok.convert_ids_to_tokens(int(i)) for i in sorted(eos)]}")
    for rb in (4, 12, 24):
        t = time.time()
        res = C.regen(model, tok, NoHook(), P, [{}] * rb, 400, lambda text, r: False, sample=[C.md5_int(f"g12check|{s}") for s in range(rb)])
        dt = time.time() - t
        log(f"{rb} rows x up to 400 tokens: {dt:.0f}s, {sum(r['n'] for r in res) / dt:.1f} tokens/s total, peak memory "
            f"{torch.cuda.max_memory_allocated() / 2**30:.1f} GiB, ends {[r['end'] for r in res][:6]}")
        torch.cuda.empty_cache()
    for r in res[:2]:
        print("----- sample start:\n" + r["text"][:900], flush=True)
    log("CHECK_DONE")


# ---------------------------------------------------------------- dictionary
def gamma_writes(f, l):
    """Residual write direction of every neuron of layer l: post_feedforward_layernorm weight (Gemma-4 RMSNorm: x_hat * weight) times
    the down_proj column. Returns [d_model, NN] float32."""
    W = f.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
    g = f.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
    return W * g[:, None]


def model_file():
    from huggingface_hub import hf_hub_download
    return hf_hub_download(os.environ["AB_MODEL"], "model.safetensors", revision=os.environ["AB_REV"])


def mode_dict(topk="10"):
    import torch
    from safetensors import safe_open
    import jlens
    K = int(topk)
    NE.mkdir(parents=True, exist_ok=True)
    if (NE / "dict.npz").exists():
        raise SystemExit("dict.npz exists")
    lens = jlens.JacobianLens.load(str(LENS))
    J = {int(l): j.float() for l, j in lens.jacobians.items()}
    if sorted(J) != list(range(LAYERS[0], LAYERS[1] + 1)):
        raise SystemExit(f"lens layers {sorted(J)} do not cover the band {LAYERS}")
    dev = "cuda"
    with safe_open(model_file(), framework="pt") as f:
        E = f.get_tensor("model.language_model.embed_tokens.weight").float()
        gfin = f.get_tensor("model.language_model.norm.weight").float()
        log(f"embed {tuple(E.shape)}, final norm weight mean |g| {float(gfin.abs().mean()):.3f}, lens layers {min(J)}..{max(J)} ({len(J)}), "
            f"{lens.n_prompts} prompts")
        WUg = (E * gfin[None, :]).to(dev)
        del E
        V = WUg.shape[0]
        pos_i = np.zeros((NL, NN, K), np.int32); neg_i = np.zeros((NL, NN, K), np.int32)
        pos_s = np.zeros((NL, NN, K), np.float16); neg_s = np.zeros((NL, NN, K), np.float16)
        wnorm = np.zeros((NL, NN), np.float32)
        t0 = time.time()
        with torch.inference_mode():
            for l in sorted(J):
                Wg = gamma_writes(f, l).to(dev)
                wnorm[l] = Wg.norm(dim=0).cpu().numpy()
                M = WUg @ J[l].to(dev)
                for s in range(0, NN, 1024):
                    sc = M @ Wg[:, s:s + 1024]
                    sc = sc - sc.mean(0, keepdim=True)
                    tp, tn = torch.topk(sc, K, dim=0), torch.topk(-sc, K, dim=0)
                    pos_i[l, s:s + 1024], pos_s[l, s:s + 1024] = tp.indices.T.cpu().numpy(), tp.values.T.cpu().numpy()
                    neg_i[l, s:s + 1024], neg_s[l, s:s + 1024] = tn.indices.T.cpu().numpy(), tn.values.T.cpu().numpy()
                    del sc, tp, tn
                del M, Wg
                torch.cuda.empty_cache()
                log(f"dict layer {l} {time.time() - t0:.0f}s, vocab {V}")
    put(NE / "dict.npz", lambda fh: np.savez(fh, pos_i=pos_i, neg_i=neg_i, pos_s=pos_s, neg_s=neg_s, wnorm=wnorm, jlayers=np.array(sorted(J))))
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
    sfx = os.environ.get("AB_ROWS_SUFFIX", "")
    path = OUT / f"rows_g12gen{sfx}.jsonl"
    done = set()
    for f in OUT.glob("rows_g12gen*.jsonl"):
        for line in f.open(encoding="utf-8"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            done.add((r["condition"], r["seed"]))
    tok, model = C.load()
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
    (OUT / f"g12gen_DONE{sfx}").touch()
    log("GEN_DONE")


# ---------------------------------------------------------------- scan
def gen_rows():
    rows = {}
    for f in sorted(OUT.glob("rows_g12gen*.jsonl")):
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
    if (NE / "g12scan.npy").exists():
        raise SystemExit("g12scan.npy exists")
    tok, model = C.load()
    lm, blocks, norm, head = C.text_model(model)
    U = units()
    R = gen_rows()
    st = {"P": 0, "off": 0}
    acc = {}
    nrm = np.zeros(NL); ncount = np.zeros(NL)

    def down_hook(i):
        def f(mod, args):
            x = args[0][0]
            base = st["off"] - st["P"]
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
    eos = C.eos_ids(tok)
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
    meta = [{"condition": r["condition"], "seed": r["seed"], "leak": r["leak"], "n": r["n"], "tokens_in_bin": ok[k].tolist()} for k, r in enumerate(R)]
    (NE / "g12scan_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    np.save(NE / "g12_resnorm.npy", resnorm)
    put(NE / "g12scan.npy", lambda fh: np.save(fh, X))
    log(f"resnorm by layer {np.round(resnorm, 1).tolist()}")
    log("SCAN_DONE")


# ---------------------------------------------------------------- select
def rankdata(s):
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
    from safetensors import safe_open
    tok = gemma_tok()
    dic = np.load(NE / "dict.npz")
    pos = dic["pos_i"]
    jl = set(int(x) for x in dic["jlayers"])
    V = len(tok)
    strs = [s.strip().lower() for s in tok.batch_decode([[i] for i in range(V)])]
    hit = np.array([any(s.startswith(st) for st in STEMS) for s in strs])
    cnt, top3 = hit[pos].sum(-1), hit[pos[:, :, :3]].sum(-1)
    cand = [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if LAYERS[0] <= l <= LAYERS[1] and l in jl]
    X = np.load(NE / "g12scan.npy", mmap_mode="r")
    meta = json.loads((NE / "g12scan_meta.json").read_text(encoding="utf-8"))
    y = np.array([m["leak"] for m in meta]).astype(int)
    okm = np.array([m["tokens_in_bin"][1] for m in meta]) >= 128
    log(f"scan samples {len(meta)}, leaks {int(y.sum())}, usable for the 256-512 window {int(okm.sum())} (leaks {int(y[okm].sum())})")
    if len(cand) < 8:
        raise SystemExit(f"only {len(cand)} concept candidates in layers {LAYERS}")
    auc = {(l, j): auc1(np.asarray(X[okm, 1, l, j], dtype=np.float32), y[okm]) for l, j in cand}
    vio8 = sorted(cand, key=lambda k: auc[k])[:8]
    rng = {"r1": np.random.default_rng(711), "r2": np.random.default_rng(712)}
    used = set(cand)
    sets = {"vio8_g12": vio8}
    for nm, g in rng.items():
        st = []
        for l, _ in vio8:
            while True:
                j = int(g.integers(0, NN))
                if (l, j) not in used:
                    break
            used.add((l, j)); st.append((l, j))
        sets[f"{nm}_vio8_g12"] = st
    resnorm = np.load(NE / "g12_resnorm.npy")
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
    src = json.loads((SRC / "arms_l9t.json").read_text(encoding="utf-8"))
    spec = {"arms": arms, "sets": {}, "dirs": dirs, "conditions": [c + SFX for c in src["conditions"]], "seeds": src["seeds"],
            "seed_off": src["seed_off"], "budget": 6144, "extra_units": "extra_units_g12.json",
            "pick": [c + SFX for c in PICK], "transfer": [c + SFX for c in src["conditions"] if c not in PICK]}
    for f_, obj in (("arms_g12t.json", spec), ("g12_sets_report.json", {"candidates": len(cand), "layers": LAYERS, "sets": info,
                                                                         "candidate_auroc": {f"L{l}/N{j}": round(a, 3) for (l, j), a in auc.items()}})):
        if (OUT / f_).exists():
            raise SystemExit(f"{f_} exists; not overwriting")
        put(OUT / f_, lambda fh: fh.write(json.dumps(obj, ensure_ascii=False).encode("utf-8")))
    log(f"candidates {len(cand)}; vio8_g12: " + "; ".join(f"{x['neuron']} {x['auroc_256_512']} {x['words'][:3]}" for x in info["vio8_g12"]))
    log("SELECT_DONE arms " + ", ".join(arms))


def mode_split():
    spec = json.loads((OUT / "arms_g12t.json").read_text(encoding="utf-8"))
    conds = spec["conditions"]
    parts = {"a": conds[0::3], "b": conds[1::3], "c": conds[2::3]}
    for k, cs in parts.items():
        f = OUT / f"arms_g12t{k}.json"
        if f.exists():
            raise SystemExit(f"{f} exists")
        put(f, lambda fh: fh.write(json.dumps(dict(spec, conditions=cs), ensure_ascii=False).encode("utf-8")))
        log(f"arms_g12t{k}.json: {len(cs)} conditions")
    log("SPLIT_DONE")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"prompts": mode_prompts, "check": mode_check, "dict": mode_dict, "gen": mode_gen, "scan": mode_scan, "select": mode_select,
     "split": mode_split}[sys.argv[1]](*sys.argv[2:])
