import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T
from tokenizers import Tokenizer
for m in ("q4", "q9", "g4"):
    cfg = T.MODELS[m]; NL, NN = cfg["NL"], cfg["NN"]
    pos = np.zeros((NL, NN, 10), np.int64); got = np.zeros(NL, bool)
    for p in cfg["dict"]:
        if Path(p).exists():
            x = np.load(p)["pos_i"]
            for l in range(NL):
                if x[l].any() and not got[l]:
                    pos[l] = x[l]; got[l] = True
    tok = Tokenizer.from_file(str(cfg["tok"]))
    ids = np.unique(pos[got]); dec = dict(zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)))
    low = {i: s.strip().lower() for i, s in dec.items()}
    out = []
    for name, st, band in (("AM violation", T.AM_STEMS, cfg["band_am"]), ("PB tool-name", T.PB_STEMS, cfg["band_pb"]), ("AD instruction", T.AD_STEMS, (0, NL - 1))):
        hit = np.zeros(int(ids.max()) + 1, bool)
        for i, s in low.items():
            hit[i] = len(s) >= 3 and any(s.startswith(x) for x in st)
        H = hit[pos] & got[:, None, None]
        c, t3 = H.sum(-1), H[..., :3].sum(-1)
        inb = np.zeros(NL, bool); inb[band[0]:band[1] + 1] = True; inb &= got
        strict = ((c >= 3) | (t3 >= 2)) & inb[:, None]
        one = (c >= 1) & inb[:, None]
        out.append(f"{name} L{band[0]}-{band[1]}: strict {int(strict.sum())}, +stem1 {int(one.sum() - strict.sum())} -> total {int(one.sum())}")
    print(m, "layers with readouts", int(got.sum()), "|", " | ".join(out))
    X = np.load(cfg["am"][0], mmap_mode="r"); print("   AM scan", X.shape)
    if "pb" in cfg:
        p = cfg["pb"]; U = sorted(Path(p["cap"]).glob("U_s*.npy"))
        print("   PB cap", len(U), "files", np.load(U[0], mmap_mode="r").shape if U else None)
