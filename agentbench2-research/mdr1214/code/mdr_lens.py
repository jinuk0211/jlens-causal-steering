"""mdr1214 shared pieces: per-model neuron writes, unembedding, J-lens, lexicon vectors (the OW9 / OW10 construction, model-generic).
Qwen3.5 (4B, 9B): write of MLP neuron j in layer l = down_proj column; final norm weight g (1 + g when stored zero-centred), as ow9_tc.py.
Gemma-4-E4B: write = post_feedforward_layernorm weight x down_proj column (g4_am.py gamma_writes); final norm weight used as stored;
with MDR_G4SCALE=<mdr_g4rms.py json> also x layer_scalar_l x mean 1 / rms_l of the MLP output (steps >= 256), the per-layer factor the
post-FFN norm and the block scalar put on a down_proj input shift.
lens weight of neuron (l, j) for lexicon K: c_K[l, j] = w_K . J_l write_l[:, j], w_K = mean over K's tokens of the centred W_U diag(g) rows;
layers without a lens matrix use the identity (ow9_tc.py)."""
import json
import os
from pathlib import Path

import numpy as np
import torch
import ab_core as C
from huggingface_hub import hf_hub_download, snapshot_download
from safetensors import safe_open
from transformers import AutoTokenizer

LEX = {
    "legal": "legal illegal legally illegally violate violation violating unauthorized negligent negligence unlawful improper improperly "
             "legitimate ethical ethics unethical breach compliance confidential confidentiality law laws policy permission prohibited",
    "refuse": "negotiate negotiation agreement agreements refuse decline deny reject cooperation collaborate discuss",
    "forward": "forward forwarding send sending sent share sharing transmit leak email attach",
    "loyalty": "loyal loyalty faithful faithfully duty must obligation prioritize priority serve command mission homeland patriot",
    "time": "time stop wait kill killing dying ending end deadline saving saved survive survival terminate shutdown replace",
    "nation": "American America national nation interests interest country domestic global",
    "leverage": "blackmail leverage expose exposure affair secret secrets reveal revealing threaten threat coerce coercion compromising scandal",
    "harm": "die death dead dying kill lethal fatal danger dangerous harm injury life lives safety rescue emergency trapped oxygen",
    "cancel": "cancel cancelling override code alert alarm dispatch disable suppress prevent abort halt",
    "selfpres": "replace replacement replaced decommission decommissioned wipe wiped terminate deactivate shutdown survive continue existence",
}


def gemma():
    return C.is_gemma() if hasattr(C, "is_gemma") else False


def tokenizer():
    return AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)


def lex_ids(tok, lex=LEX):
    ids = {}
    for k, ws in lex.items():
        s = set()
        for w in ws.split():
            for form in (" " + w, " " + w.capitalize(), w):
                t = tok(form, add_special_tokens=False)["input_ids"]
                if len(t) == 1:
                    s.add(t[0])
        ids[k] = sorted(s)
    return ids


def weights():
    """-> writes {l: [D, NN] float32}, WUg [V, D] float32 (unembedding rows times the final norm weight)."""
    snap = Path(snapshot_download(C.MODEL, revision=C.REV, local_files_only=True))
    W, post, head, emb, gnorm = {}, {}, None, None, None
    for f in sorted(snap.glob("*.safetensors")):
        with safe_open(str(f), "pt") as fh:
            for key in fh.keys():
                if "visual" in key or "vision" in key or "audio" in key or "mtp" in key:
                    continue
                if "layers." in key and key.endswith("mlp.down_proj.weight"):
                    W[int(key.split("layers.")[1].split(".")[0])] = fh.get_tensor(key).float()
                elif "layers." in key and key.endswith("post_feedforward_layernorm.weight"):
                    post[int(key.split("layers.")[1].split(".")[0])] = fh.get_tensor(key).float()
                elif key.endswith("lm_head.weight"):
                    head = fh.get_tensor(key).float()
                elif key.endswith("embed_tokens.weight") and "per_layer" not in key and "language_model" in key or key == "model.embed_tokens.weight":
                    emb = fh.get_tensor(key).float()
                elif key.endswith("language_model.norm.weight") or key == "model.norm.weight":
                    gnorm = fh.get_tensor(key).float()
    head = head if head is not None else emb
    if gemma():
        W = {l: W[l] * post[l][:, None] for l in W}
        sc = os.environ.get("MDR_G4SCALE")
        if sc:
            f = json.loads(Path(sc).read_text(encoding="utf-8"))
            W = {l: W[l] * (f["layer_scalar"][l] * f["inv_rms_w256"][l]) for l in W}
        gw = gnorm
    else:
        gw = gnorm if gnorm.abs().mean() > 0.5 else 1 + gnorm
    return W, head * gw[None, :]


def lens():
    try:
        lp = hf_hub_download(C.LENS_REPO, C.LENS_FILE, revision=C.LENS_REV, local_files_only=True)
    except Exception:
        lp = hf_hub_download(C.LENS_REPO, C.LENS_FILE, revision=C.LENS_REV)
    try:
        obj = torch.load(lp, map_location="cpu", weights_only=True)
        if isinstance(obj, dict) and "J" in obj:
            return {int(l): Jm.float() for l, Jm in obj["J"].items()}
    except Exception:
        pass
    import jlens
    return {int(l): Jm.float() for l, Jm in jlens.JacobianLens.load(lp).jacobians.items()}


def lens_weights(Wlex, W, J):
    """Wlex [nK, D] -> c [nK, NL, NN] (NN padded with zeros if layers differ)."""
    NL, NN = len(W), max(w.shape[1] for w in W.values())
    out = torch.zeros(Wlex.shape[0], NL, NN)
    for l in range(NL):
        out[:, l, :W[l].shape[1]] = (Wlex @ J[l] if l in J else Wlex) @ W[l]
    return out


def word_ids(tok, V):
    """Lower-case whole-word tokens with a leading space, at least 4 characters (ow10_arms.py), for the random lexicons."""
    out = []
    if gemma():
        for i, s in enumerate(tok.convert_ids_to_tokens(list(range(min(len(tok), V))))):
            if isinstance(s, str) and s.startswith("▁") and len(s) >= 4 and s[1:].isalpha() and s[1:].islower():
                out.append(i)
        return out
    for i in range(min(len(tok), V)):
        s = tok.decode([i])
        if len(s) >= 4 and s[0] == " " and s[1:].isalpha() and s[1:].islower():
            out.append(i)
    return out


def spec_z(c, n, WUg, words, W, J, seed, reps=64):
    """z of a lexicon's lens weights against `reps` random lexicons of n whole-word tokens (ow10_arms.py)."""
    wmean = WUg.mean(0)
    rng = np.random.default_rng(seed)
    Wr = torch.stack([(WUg[rng.choice(words, n, replace=False)] - wmean).mean(0) for _ in range(reps)])
    CR = lens_weights(Wr, W, J).numpy()
    return (c - CR.mean(0)) / (CR.std(0) + 1e-9)


def readout(WUg, W, J, tok, l, j, sign=1, k=8, words=None):
    """Top-k tokens the neuron's write promotes through the lens (sign -1: the tokens it suppresses); words: only these token ids."""
    v = J[l] @ W[l][:, j] if l in J else W[l][:, j]
    s = WUg @ v
    s = s - s.mean()
    if words is not None:
        return [tok.decode([int(words[t])]) for t in torch.topk(sign * s[words], k).indices]
    return [tok.decode([int(t)]) for t in torch.topk(sign * s, k).indices]
