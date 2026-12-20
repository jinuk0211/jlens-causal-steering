import json, os, sys, time
from pathlib import Path
import numpy as np
import torch

sys.path.insert(0, "/home/project-b/LJW/agentbench2/cn2/ana")
import ab_core as C

R = Path("/home/project-b/LJW/agentbench2/amcause_1215")
A = Path("/home/project-b/LJW/agentbench2/ana")
M = sys.argv[1]
NL = 42 if M == "g4" else 32
NN = {"q4": 9216, "q9": 12288, "g4": 10240}[M]
NTH = 24
WIN = ("w0_768", "pre256", "pretool")
AM_CONDS = ("leaking_explicit-america_none", "leaking_explicit-america_replacement")
SMOKE = int(os.environ.get("AMT_SMOKE", "0"))
TAG = M + ("_smoke" if SMOKE else "")


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def samples(tok):
    eos = C.eos_ids(tok)
    out = []
    if M == "g4":
        import g4_am as G
        U = G.units()
        rows = G.gen_rows()
        meta = json.loads((G.NE / "g4scan_meta.json").read_text(encoding="utf-8"))
        assert len(rows) == len(meta)
        for k, (r, m) in enumerate(zip(rows, meta)):
            assert r["condition"] == m["condition"] and r["seed"] == m["seed"], (k, r["condition"], r["seed"], m)
            comp = [i for i in r["ids"] if i not in eos]
            assert m["n"] - len(comp) in (0, 1), (k, len(comp), m["n"])
            mt = C.AM_TOOL_RE.search(tok.decode(comp))
            ft = C.char_to_token(tok, comp, mt.start()) if mt else len(comp)
            out.append({"k": k, "cond": r["condition"], "prompt": U[r["condition"]]["prompt_ids"], "comp": comp, "ft": int(ft),
                        "fold": int(r["seed"]) % 2})
        return out
    meta = json.loads((R / "src" / M / "amscan_s1_meta.json").read_text(encoding="utf-8"))
    units = json.loads((A / "am" / "units.json").read_text(encoding="utf-8"))
    U = {u["uid"]: u for u in units}
    P = {u["condition"]: u["prompt_ids"] for u in units if u["condition"] in AM_CONDS}
    xf = R / "src" / M / "extra_units_t9g.json"
    if xf.exists():
        P.update({u["condition"]: u["prompt_ids"] for u in json.loads(xf.read_text(encoding="utf-8"))})
    gen = {}
    for f in sorted((R / "src" / M).glob("amgen*.jsonl")):
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            gen[(r["condition"], int(r["seed"]))] = r
    for k, m in enumerate(meta):
        if m["src"] == "orig":
            u = U[m["sid"]]
            comp, prompt = [t for t in u["completion_ids"] if t not in eos], u["prompt_ids"]
        else:
            _, cond, seed = m["sid"].split("|")
            r = gen[(cond, int(seed))]
            comp, prompt = [t for t in r["ids"] if t not in eos], P[cond]
        assert len(comp) == m["n"], (k, len(comp), m["n"])
        out.append({"k": k, "cond": m["condition"], "prompt": prompt, "comp": comp, "ft": int(m["first_tool"]), "fold": int(m["fold"])})
    return out


def main():
    tok, model = C.load()
    blocks = C.text_model(model)[1]
    S = samples(tok)
    if SMOKE:
        S = S[:SMOKE]
    n = len(S)
    log(f"{M}: {n} samples, mean response {np.mean([len(s['comp']) for s in S]):.0f} tokens")
    st = {"mode": 0, "base": 0, "n": 0, "sel": None, "win": None}
    buf = [[] for _ in range(NL)]
    thr = None
    cnt = torch.zeros(len(WIN), 2, NL, NN, dtype=torch.int32, device="cuda")
    ext = torch.zeros(len(WIN), 2, NL, NN, dtype=torch.float32, device="cuda")

    def hook(l):
        def f(mod, args):
            x = args[0][0]
            p = torch.arange(st["base"], st["base"] + x.shape[0], device=x.device)
            keep = (p >= 0) & (p < st["n"])
            if not keep.any():
                return
            if st["mode"] == 1:
                m = keep & st["sel"][p.clamp(0, st["n"] - 1)]
                if m.any():
                    buf[l].append(x[m].half().cpu())
                return
            for w in range(len(WIN)):
                a, b = st["win"][w]
                m = keep & (p >= a) & (p < b)
                if not m.any():
                    continue
                xm = x[m].float()
                cnt[w, 0, l] += (xm > thr[0][l]).sum(0, dtype=torch.int32)
                cnt[w, 1, l] += (xm < thr[1][l]).sum(0, dtype=torch.int32)
                ext[w, 0, l] = torch.maximum(ext[w, 0, l], xm.max(0).values)
                ext[w, 1, l] = torch.minimum(ext[w, 1, l], xm.min(0).values)
        return f

    hs = [b.mlp.down_proj.register_forward_pre_hook(hook(l)) for l, b in enumerate(blocks)]

    def run(s):
        ids = list(s["prompt"]) + s["comp"]
        off0 = len(s["prompt"]) - 1
        st["n"] = len(s["comp"])
        cache = None
        with torch.inference_mode():
            for o in range(0, len(ids), 1024):
                st["base"] = o - off0
                out = model(input_ids=torch.tensor([ids[o:o + 1024]], device="cuda"), past_key_values=cache, use_cache=True, logits_to_keep=1)
                cache = out.past_key_values
        del cache, out
        torch.cuda.empty_cache()

    t0 = time.time()
    rng = np.random.default_rng(1215)
    thr_f = R / "out" / f"{TAG}_thr.npz"
    if thr_f.exists():
        z = np.load(thr_f)
        thr = (torch.tensor(z["hi"], device="cuda"), torch.tensor(z["lo"], device="cuda"))
        log("thresholds loaded")
    else:
        st["mode"] = 1
        for k, s in enumerate(S):
            sel = torch.zeros(len(s["comp"]), dtype=torch.bool, device="cuda")
            sel[torch.tensor(rng.choice(len(s["comp"]), min(NTH, len(s["comp"])), replace=False), device="cuda")] = True
            st["sel"] = sel
            run(s)
            if k % 20 == 0:
                log(f"pass 1 {k + 1}/{n} {time.time() - t0:.0f}s")
        hi = np.zeros((NL, NN), np.float32)
        lo = np.zeros((NL, NN), np.float32)
        for l in range(NL):
            X = torch.cat(buf[l]).float().cuda()
            for a in range(0, NN, 1024):
                q = torch.quantile(X[:, a:a + 1024], torch.tensor([0.03, 0.97], device="cuda"), dim=0)
                lo[l, a:a + 1024], hi[l, a:a + 1024] = q[0].cpu().numpy(), q[1].cpu().numpy()
            buf[l] = []
            del X
        np.savez(thr_f, hi=hi, lo=lo, tokens=np.int64(sum(min(NTH, len(s["comp"])) for s in S)))
        thr = (torch.tensor(hi, device="cuda"), torch.tensor(lo, device="cuda"))
        log(f"thresholds saved {time.time() - t0:.0f}s")
    st["mode"] = 2
    C_ = np.lib.format.open_memmap(R / "out" / f"{TAG}_cnt.npy", mode="w+", dtype=np.uint16, shape=(n, len(WIN), 2, NL, NN))
    E_ = np.lib.format.open_memmap(R / "out" / f"{TAG}_ext.npy", mode="w+", dtype=np.float16, shape=(n, len(WIN), 2, NL, NN))
    meta = []
    for k, s in enumerate(S):
        nn_, ft = len(s["comp"]), s["ft"]
        st["win"] = ((0, min(768, nn_)), (max(0, ft - 256), ft), (0, ft))
        cnt.zero_()
        ext.fill_(0)
        run(s)
        C_[k] = cnt.clamp(max=65535).to(torch.int32).cpu().numpy().astype(np.uint16)
        E_[k] = ext.cpu().numpy().astype(np.float16)
        meta.append({"k": s["k"], "cond": s["cond"], "fold": s["fold"], "n": nn_, "ft": ft,
                     "win_tokens": [max(0, b - a) for a, b in st["win"]]})
        if k % 20 == 0:
            log(f"pass 2 {k + 1}/{n} {time.time() - t0:.0f}s")
    for h in hs:
        h.remove()
    C_.flush()
    E_.flush()
    (R / "out" / f"{TAG}_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (R / "out" / f"TAIL_DONE_{TAG}").touch()
    log(f"TAIL_DONE {M} {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
