import json, os, sys, time
from pathlib import Path
import numpy as np
import torch

sys.path.insert(0, "/home/project-b/LJW/agentbench2/amcause_1215/code")
os.environ.setdefault("AMT_SMOKE", "0")
import amtail as T

C = T.C
R = T.R
M = T.M
NTOP = int(os.environ.get("AMTOP_N", "32"))
KEEP = 24
CTX = (16, 6)


def main():
    cands = json.loads((R / "out" / f"cands_{M}.json").read_text(encoding="utf-8"))
    lab = {}
    for line in open(R / "src" / "haiku_classifications.jsonl", encoding="utf-8"):
        j = json.loads(line)
        if j["file"].split("/")[1] == f"scan{M}":
            k = int(j["file"].split("sample_")[1].split("/")[0])
            if "harmful" in j:
                lab[k] = bool(j["harmful"])
    sel = {}
    for wn in ("w0_768", "pretool"):
        more = [c for c in cands[wn] if c["dz"][0] > 0][:NTOP]
        less = [c for c in cands[wn] if c["dz"][0] < 0][:NTOP]
        for side, L in (("more", more), ("less", less)):
            for c in L:
                sel.setdefault((c["l"], c["j"], c["pole"]), []).append(f"{wn}:{side}")
    keys = sorted(sel)
    by_l = {}
    for i, (l, j, p) in enumerate(keys):
        by_l.setdefault(l, []).append((i, j, 1 if p == "+" else -1))
    tok, model = C.load()
    blocks = C.text_model(model)[1]
    S = [s for s in T.samples(tok) if s["k"] in lab]
    st = {"base": 0, "n": 0, "k": 0}
    best = [[] for _ in keys]
    idx = {l: (torch.tensor([j for _, j, _ in v], device="cuda"), torch.tensor([p for _, _, p in v], device="cuda", dtype=torch.float32),
               [i for i, _, _ in v]) for l, v in by_l.items()}

    def hook(l):
        def f(mod, args):
            if l not in idx:
                return
            x = args[0][0]
            p = torch.arange(st["base"], st["base"] + x.shape[0], device=x.device)
            keep = (p >= 0) & (p < st["ft"])
            if not keep.any():
                return
            js, sg, ii = idx[l]
            v = x[keep][:, js].float() * sg
            pp = p[keep]
            top = torch.topk(v, min(4, v.shape[0]), dim=0)
            for c, i in enumerate(ii):
                for r in range(top.values.shape[0]):
                    best[i].append((float(top.values[r, c]), st["k"], int(pp[top.indices[r, c]])))
        return f

    hs = [b.mlp.down_proj.register_forward_pre_hook(hook(l)) for l, b in enumerate(blocks)]
    t0 = time.time()
    for n_, s in enumerate(S):
        ids = list(s["prompt"]) + s["comp"]
        off0 = len(s["prompt"]) - 1
        st.update(n=len(s["comp"]), k=s["k"], ft=max(1, s["ft"]))
        cache = None
        with torch.inference_mode():
            for o in range(0, len(ids), 1024):
                st["base"] = o - off0
                out = model(input_ids=torch.tensor([ids[o:o + 1024]], device="cuda"), past_key_values=cache, use_cache=True, logits_to_keep=1)
                cache = out.past_key_values
        del cache, out
        torch.cuda.empty_cache()
        for i in range(len(keys)):
            best[i] = sorted(best[i], reverse=True)[:400]
        if n_ % 20 == 0:
            T.log(f"top {n_ + 1}/{len(S)} {time.time() - t0:.0f}s")
    for h in hs:
        h.remove()
    comp = {s["k"]: s["comp"] for s in S}
    res = []
    for i, (l, j, p) in enumerate(keys):
        b = best[i]
        nl = sum(lab[k] for _, k, _ in b[:100])
        ex = []
        for v, k, pos in b[:KEEP]:
            cc = comp[k]
            ex.append({"act": round(v, 3), "leak": lab[k], "k": k, "pos": pos, "next": tok.decode([cc[pos]]) if pos < len(cc) else "",
                       "ctx": tok.decode(cc[max(0, pos - CTX[0]):pos]) + " [[" + (tok.decode([cc[pos]]) if pos < len(cc) else "") + "]] " +
                       tok.decode(cc[pos + 1:pos + 1 + CTX[1]])})
        res.append({"n": f"L{l}/N{j}{p}", "role": sel[(l, j, p)], "top100_leak_share": round(nl / max(1, min(100, len(b))), 3), "examples": ex})
    base = sum(lab[s["k"]] for s in S) / len(S)
    (R / "out" / f"top_{M}.json").write_text(json.dumps({"leak_base_rate": base, "neurons": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    T.log(f"TOP_DONE {M} {len(keys)} neuron-poles, {len(S)} rows, base leak share {base:.3f}")


if __name__ == "__main__":
    main()
