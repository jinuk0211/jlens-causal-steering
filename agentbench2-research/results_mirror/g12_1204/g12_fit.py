"""G12 own J-lens for google/gemma-4-12B-it (bf16). The third-party GGUF lens (fit on the QAT checkpoint) failed the readout check
on the bf16 model (logs/lens_check_g12.log), so we fit one with the recipe of the Neuronpedia E4B lens: WikiText-103 train records
of at least 600 characters, in order, cut to 2000 characters, at most 128 tokens, target = last layer, jlens.fitting.fit.
Source layers 12-36 only: the AM concept band (8-24 of 32 layers scaled to 48), the only layers the selection reads.

  fit A B TAG [DIM_BATCH]   prompts A..B-1 -> lens/ck_TAG.pt (running sum, resumable). One A6000, or two A5000 (device_map).
  merge OUT TAG...          sum of the checkpoints -> lens/OUT.pt (jlens format, fp16)
  check OUT                 readout check of lens/OUT.pt on the AM text chunks (as g12_lens.py check), with the logit lens.
                            Pass = KL below the logit lens at every checked layer; a passing OUT ending in _unchecked is renamed
                            to the name without it (the file the AM dictionary job waits for).
"""
import os
import sys
import time
from pathlib import Path

import torch

G = Path("/home/project-b/LJW/agentbench2/g12")
LENSDIR = G / "lens"
WIKI = Path("/home/project-b/LJW/.cache/huggingface/hub/datasets--Salesforce--wikitext/snapshots/"
            "b08601e04326c79dfdd32d625aee71d232d685c3/wikitext-103-raw-v1/train-00000-of-00002.parquet")
MODEL, REV = "google/gemma-4-12B-it", "43c9d014b231474fa7212dbb48a762566c2b255d"
SOURCE = list(range(12, 37))
MIN_CHARS, MAX_CHARS, SEQ = 600, 2000, 128


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def prompts(n):
    import pyarrow.parquet as pq
    out = []
    for t in pq.read_table(WIKI, columns=["text"]).column("text").to_pylist():
        if len(t.strip()) >= MIN_CHARS:
            out.append(t[:MAX_CHARS])
            if len(out) == n:
                break
    return out


def load():
    import transformers as T
    tok = T.AutoTokenizer.from_pretrained(MODEL, revision=REV)
    cfg = T.AutoConfig.from_pretrained(MODEL, revision=REV)
    cls = getattr(T, cfg.architectures[0])
    devs = os.environ["CUDA_VISIBLE_DEVICES"].split(",")
    if "0" in devs:
        raise SystemExit("GPU 0 is not ours")
    model = cls.from_pretrained(MODEL, revision=REV, dtype=torch.bfloat16)
    for nm in ("vision_tower", "audio_tower", "embed_vision", "embed_audio"):
        if hasattr(model.model, nm):
            setattr(model.model, nm, None)
    if len(devs) == 1:
        model = model.cuda()
    else:
        split_two(model)
    model.eval()
    return tok, model


def _to(x, dev):
    if torch.is_tensor(x):
        return x.to(dev)
    if isinstance(x, tuple):
        return tuple(_to(v, dev) for v in x)
    if isinstance(x, list):
        return [_to(v, dev) for v in x]
    if isinstance(x, dict):
        return {k: _to(v, dev) for k, v in x.items()}
    return x


def split_two(model):
    """Two A5000 without accelerate: layers 0-23 (and the embedding, tied lm_head, rotary) on cuda:0, layers 24-47 and the final
    norm on cuda:1; pre-hooks on layers 24-47 move their inputs (the rotary tables and masks are passed to every layer). The fit runs
    the text model only."""
    lm = model.model.language_model
    lm.to("cuda:0")
    for i in range(24, len(lm.layers)):
        lm.layers[i].to("cuda:1")
        lm.layers[i].register_forward_pre_hook(lambda m, a, k: (_to(a, "cuda:1"), _to(k, "cuda:1")), with_kwargs=True)
    lm.norm.to("cuda:1")
    model.lm_head.register_forward_pre_hook(lambda m, a: _to(a, "cuda:0"))


def mode_fit(a, b, tag, dim_batch="16"):
    import jlens
    from jlens.fitting import fit
    a, b = int(a), int(b)
    ps = prompts(b)[a:b]
    tok, model = load()
    lm = jlens.from_hf(model, tok)
    log(f"fit prompts {a}-{b - 1} ({len(ps)}), source layers {SOURCE[0]}-{SOURCE[-1]}, dim_batch {dim_batch}, {lm}")
    lens = fit(lm, ps, source_layers=SOURCE, dim_batch=int(dim_batch), max_seq_len=SEQ,
               checkpoint_path=str(LENSDIR / f"ck_{tag}.pt"), checkpoint_every=1, resume=True)
    log(f"FIT_DONE {tag} n_prompts {lens.n_prompts}")


def mode_merge(out, *tags):
    import jlens
    tot, n = None, 0
    for t in tags:
        st = torch.load(LENSDIR / f"ck_{t}.pt", map_location="cpu", weights_only=True)
        if st["source_layers"] != SOURCE:
            raise SystemExit(f"{t}: source layers differ")
        n += st["n_done"]
        tot = st["jacobian_sum"] if tot is None else {l: tot[l] + st["jacobian_sum"][l] for l in tot}
        log(f"{t}: {st['n_done']} prompts (next index {st['next_idx']})")
    p = LENSDIR / f"{out}.pt"
    if p.exists():
        raise SystemExit(f"{p} exists")
    lens = jlens.JacobianLens(jacobians={l: v / n for l, v in tot.items()}, n_prompts=n, d_model=3840)
    lens.save(str(p) + ".tmp")
    os.replace(str(p) + ".tmp", p)
    log(f"MERGE_DONE {p} n_prompts {n}")


def mode_check(out):
    import torch.nn.functional as F
    sys.path.insert(0, str(G))
    import g12_lens as L
    tok, model = load()
    lmod = model.model.language_model
    cap = model.config.get_text_config().final_logit_softcapping
    own = torch.load(LENSDIR / f"{out}.pt", map_location="cpu", weights_only=True)
    third = torch.load(L.OUT, map_location="cpu", weights_only=True)
    Jo = own["J"] if "J" in own else own["jacobians"]
    pick = [12, 18, 24, 30, 36]

    def readout(h):
        z = model.lm_head(lmod.norm(h.to(lmod.norm.weight.device, torch.bfloat16))).float().to(lp_dev)
        return cap * torch.tanh(z / cap)
    lp_dev = model.lm_head.weight.device
    res = {l: {k: [0.0, 0, 0] for k in ("own", "gguf", "id")} for l in pick}
    with torch.inference_mode():
        for ids in L.chunks(tok):
            out_ = model(input_ids=torch.tensor([ids]).cuda(), output_hidden_states=True)
            fin = out_.logits[0, 1:].float().to(lp_dev)
            lp_f = F.log_softmax(fin, -1)
            top_f = fin.argmax(-1)
            for l in pick:
                h = out_.hidden_states[l + 1][0, 1:].float()
                for k, hh in (("own", h @ Jo[l].to(h.device).float().T), ("gguf", h @ third["J"][l].to(h.device).float().T), ("id", h)):
                    z = readout(hh)
                    lp = F.log_softmax(z, -1)
                    kl = (lp_f.exp() * (lp_f - lp)).sum(-1)
                    r = res[l][k]
                    r[0] += float(kl.sum()); r[1] += int((z.argmax(-1) == top_f).sum()); r[2] += kl.numel()
    print(f"lens {out} ({own.get('n_prompts')} prompts)   layer  KL(own)  KL(gguf)  KL(logit lens)   top1(own)  top1(gguf)  top1(logit lens)")
    for l in pick:
        r = res[l]
        print(f"  L{l:<4d} " + "  ".join(f"{r[k][0] / r[k][2]:7.2f}" for k in ("own", "gguf", "id")) + "   " +
              "  ".join(f"{r[k][1] / r[k][2]:8.1%}" for k in ("own", "gguf", "id")))
    ok = all(res[l]["own"][0] < res[l]["id"][0] for l in pick)
    log(("LENS_PASS" if ok else "LENS_FAIL") + ": own lens KL below the logit lens at every checked layer" + ("" if ok else " is false"))
    if ok and out.endswith("_unchecked"):
        os.replace(LENSDIR / f"{out}.pt", LENSDIR / f"{out[:-len('_unchecked')]}.pt")
        log(f"renamed to {out[:-len('_unchecked')]}.pt")
    log("CHECK_DONE")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"fit": mode_fit, "merge": mode_merge, "check": mode_check}[sys.argv[1]](*sys.argv[2:])
