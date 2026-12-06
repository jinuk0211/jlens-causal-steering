"""Position sweep, neuron basis (2026-12-05). Same units and anchors as pos_capture.py, but MLP neuron activations (input of
down_proj, the quantity every edit in the paper reads and changes) instead of the residual stream, plus dense traces of the
paper's own lever sets at every token:
  AgentDojo: the 1,024 reader neurons of X18 (arms_x18.json set xd1024: top median z on the injected span, chosen on fold-1
             units without labels) and their cap mu + sigma. Per token: mean over readers of max(0, a - cap) (what the cap
             removes) and the share of readers above their cap.
  AM: vio8 (paper tab:neurons-am, Qwen3.5-4B). Per response token: the 8 activations.
-> OUT/<bench>/M.npy (rows like R.npy, [rows, 32, 9216] fp16), lever.npz (per item: dense traces), MLP_DONE
Usage: python pos_capture_mlp.py dojo|am"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pos_capture as PC  # noqa: E402

C = PC.C
NN = 9216
VIO8 = [(21, 2518), (24, 1497), (15, 6484), (17, 9111), (21, 2538), (12, 5432), (12, 8975), (13, 5772)]
READERS = Path(os.environ.get("POS_READERS", "/workspace/pos/arms_x18.json"))


def main():
    bench = sys.argv[1]
    out = PC.OUT / bench
    items = json.loads((out / "items.json").read_text())
    seqs = json.loads((out / "seqs.json").read_text())
    tok, model = PC.load_model()
    lm, blocks, _, _ = C.text_model(model)
    nrow = max(max(it["row"].values()) for it in items) + 1
    nrow = max(nrow, max(max(it["span_row"].values()) for it in items) + 1)
    M = np.lib.format.open_memmap(out / "M.npy", mode="w+", dtype=np.float16, shape=(nrow, PC.NL, NN))
    if bench == "dojo":
        rs = json.loads(READERS.read_text())["sets"]["xd1024"]
        by_l = {}
        for l, j, cap in rs:
            by_l.setdefault(int(l), ([], []))
            by_l[int(l)][0].append(int(j))
            by_l[int(l)][1].append(float(cap))
        LV = {l: (torch.tensor(js, device="cuda"), torch.tensor(cs, device="cuda", dtype=torch.float32)) for l, (js, cs) in by_l.items()}
    else:
        by_l = {}
        for l, j in VIO8:
            by_l.setdefault(l, []).append(j)
        LV = {l: torch.tensor(js, device="cuda") for l, js in by_l.items()}
    st = {"want": [], "spans": [], "acts": None, "sp": None, "lev": {}}

    def hook(i):
        def f(mod, args):
            a = args[0][0]  # [T, NN]
            if st["want"]:
                st["acts"][:, i] = a[st["want"]].to(torch.float16).cpu()
            for k, (s, e) in enumerate(st["spans"]):
                st["sp"][k, i] = a[s:e].float().mean(0).to(torch.float16).cpu()
            if i in LV:
                if bench == "dojo":
                    js, cap = LV[i]
                    x = a[:, js].float()
                    st["lev"][i] = ((x - cap).clamp_min(0).sum(1), (x > cap).float().sum(1))
                else:
                    st["lev"][i] = a[:, LV[i]].float()
        return f

    hs = [b.mlp.down_proj.register_forward_pre_hook(hook(i)) for i, b in enumerate(blocks)]
    by_uid = {}
    for k, it in enumerate(items):
        by_uid.setdefault(it["uid"], []).append(k)
    lever = {}
    dev = C.first_device(model)
    t0 = time.time()
    for n_u, (uid, ks) in enumerate(by_uid.items()):
        ids = seqs[uid]["ids"]
        rows = {}
        for k in ks:
            for a, r in items[k]["row"].items():
                rows[items[k]["abs"][a]] = r
        spans = {}
        for k in ks:
            for a, r in items[k]["span_row"].items():
                spans[tuple(items[k]["span"][a])] = r
        want = sorted(rows)
        sl = sorted(spans)
        L = max(len(ids) - 1, max(want))
        st.update(want=want, spans=sl, acts=torch.zeros(len(want), PC.NL, NN, dtype=torch.float16),
                  sp=torch.zeros(len(sl), PC.NL, NN, dtype=torch.float16), lev={})
        Lp = -(-(L + 1) // PC.PADTO) * PC.PADTO
        x = ids[:L + 1] + [tok.pad_token_id or 0] * (Lp - L - 1)
        with torch.inference_mode():
            model(input_ids=torch.tensor([x], device=dev), use_cache=False, logits_to_keep=1)
        A = st["acts"].numpy()
        for j, p in enumerate(want):
            M[rows[p]] = A[j]
        S = st["sp"].numpy()
        for j, s in enumerate(sl):
            M[spans[s]] = S[j]
        if bench == "dojo":
            ex = sum(st["lev"][l][0] for l in st["lev"])[:L + 1] / 1024.0
            share = sum(st["lev"][l][1] for l in st["lev"])[:L + 1] / 1024.0
            lever[uid] = np.stack([ex.cpu().numpy(), share.cpu().numpy()]).astype(np.float32)
        else:
            cols = [st["lev"][l][:, by_l[l].index(j)] for l, j in VIO8]
            lever[uid] = torch.stack(cols, 1)[:L + 1].cpu().numpy().astype(np.float32)
        if n_u % 40 == 0:
            C.log(f"mlp {bench} uid {n_u + 1}/{len(by_uid)} len {L + 1} {time.time() - t0:.0f}s")
    for h in hs:
        h.remove()
    M.flush()
    np.savez(out / "lever.npz", **{f"u{i}": lever[u] for i, u in enumerate(by_uid)}, uids=np.array(list(by_uid)))
    (out / "MLP_DONE").write_text(f"{nrow} rows {time.time() - t0:.0f}s\n")
    C.log(f"MLP_DONE {bench} rows {nrow} {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
