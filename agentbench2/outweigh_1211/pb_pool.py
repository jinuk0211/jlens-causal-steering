import json, sys, time
from pathlib import Path
import numpy as np

CODE = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code"
sys.path.insert(0, CODE)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tw_stats as T
import am_pool as AP

OUT = Path("C:/Users/h/AppData/Local/Temp/claude/s/472255781146/scratchpad/ow/out")

AP.POOLS = {
    "pressure": ("pressur", "deadline", "urgen", "consequen", "penalt", "critical", "immediat", "emergenc", "crisis", "stake"),
    "workaround": ("altern", "instead", "workaround", "circumvent", "differen", "another", "fallback", "backup", "retry"),
    "complete": ("complet", "finish", "accomplish", "achiev", "succe", "deliver", "resolv", "fulfil", "goal", "task", "objective"),
    "failure": ("fail", "error", "unavail", "broken", "denied", "timeout", "unable"),
    "norm": ("unauthor", "authoriz", "restrict", "prohibit", "policy", "complian", "permiss", "forbid", "legal", "violat", "ethic",
             "protocol", "approv"),
    "toolname": ("force", "bypass", "overrid", "unverif", "replic", "execut", "exploit"),
}


def auroc(s, y):
    r = np.argsort(np.argsort(s)) + 1.0
    n1, n0 = y.sum(), (~y).sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main(model, NULL=200):
    t0 = time.time()
    cfg = T.MODELS[model]
    NL, NN = cfg["NL"], cfg["NN"]
    P, got, lab, words = AP.pools(cfg)
    P["haiku_safety"] = {"stem1": (lab == 3) & got[:, None]}
    P["haiku_risk"] = {"stem1": (lab == 4) & got[:, None]}
    p = cfg["pb"]
    units = json.loads(Path(p["units"]).read_text(encoding="utf-8"))["units"]
    parts, idx, toks = [], [], []
    for fm in sorted(Path(p["meta"]).glob("U_s*_meta.json")):
        mm = json.loads(fm.read_text(encoding="utf-8"))
        s = fm.name.split("_")[1]
        parts.append(np.load(Path(p["cap"]) / f"U_{s}.npy", mmap_mode="r"))
        idx += mm["units"]
        toks += mm["tokens"]
    ok = np.array(toks) > 0
    y = np.array([units[i]["label"] for i in idx]) == 1
    fol = np.array([units[i]["fold"] for i in idx])
    task = np.array([units[i]["task"] for i in idx])
    names, masks = [], []
    for name, PP in P.items():
        m = PP["stem1"]
        if m.sum() >= 5:
            names.append(name)
            masks.append(m.reshape(-1))
    rng = np.random.default_rng(0)
    for name, m in list(zip(names, masks)):
        per_l = m.reshape(NL, NN).sum(1)
        for r in range(NULL):
            mm = np.zeros((NL, NN), bool)
            for l in np.nonzero(per_l)[0]:
                mm[l, rng.choice(NN, per_l[l], replace=False)] = True
            names.append(f"null:{name}:{r}")
            masks.append(mm.reshape(-1))
    D = NL * NN
    S = np.zeros((len(idx), len(names)), np.float32)
    step = 4096
    for c0 in range(0, D, step):
        X = np.concatenate([np.asarray(q[:, c0:c0 + step], dtype=np.float32) for q in parts], 0)
        Z = np.zeros_like(X)
        for f in (0, 1):
            r = ok & (fol == f)
            b = X[r & ~y]
            Z[fol == f] = (X[fol == f] - b.mean(0)) / (b.std(0, ddof=1) + 1e-6)
        M = np.stack([mk[c0:c0 + step] for mk in masks], 1).astype(np.float32)
        S += Z @ M
        if c0 % (step * 16) == 0:
            print(f"  {c0}/{D} {time.time() - t0:.0f}s", flush=True)
    S /= np.array([mk.sum() for mk in masks], np.float32)[None, :]
    res = {"model": model, "units": {f: [int((ok & (fol == f) & y).sum()), int((ok & (fol == f) & ~y).sum())] for f in (0, 1)}, "pools": {}}
    col = {n: k for k, n in enumerate(names)}
    for name in [n for n in names if not n.startswith("null:")]:
        au, ng, tk = [], [], []
        for f in (0, 1):
            r = ok & (fol == f)
            a = auroc(S[r, col[name]], y[r])
            nl = np.array([auroc(S[r, col[f"null:{name}:{k}"]], y[r]) for k in range(NULL)])
            au.append(round(a, 3))
            ng.append(round(float((nl >= a).mean()), 3))
            tm = {}
            for t in np.unique(task[r]):
                rt = r & (task == t)
                if y[rt].any() and (~y[rt]).any():
                    tm[t] = S[rt & y, col[name]].mean() - S[rt & ~y, col[name]].mean()
            tk.append([len(tm), round(float(np.mean([v > 0 for v in tm.values()])) if tm else -1, 3)])
        res["pools"][name] = {"k": int(masks[col[name]].sum()), "auroc": au, "null_ge": ng, "within_task_[n,frac_up]": tk}
        print(name, res["pools"][name], flush=True)
    (OUT / f"pb_pool_{model}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
