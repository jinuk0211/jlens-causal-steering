"""M1b good-kept re-check for the T-name / T-args groups. M1b scored "good kept" as m' > 0 with g = runner-up, and that
runner-up was often a spelling variant of the chosen token, which made "kept" too easy. This re-runs only the good test
units of those groups under the SAME ablation sets (the plan is rebuilt with the identical code and seed as m1_ablate.py)
and scores: kept_top1 = the chosen token is still the argmax; kept_rc = m' > 0 against the re-contrast g from out_rc2.
GPU 2. Output probe/m1/out/m1b_goodkept.json, m1b_goodkept.md"""
import copy
import hashlib
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "probe/topk"))
import build_topk as bt

OUT = R / "probe/m1/out"
RC2 = R / "probe/m1/out_rc2"
KS = (16, 64, 256)
CHUNK = 4096
MIN_BAD = 8


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def fold(task_key):
    return int(hashlib.md5(task_key.encode()).hexdigest(), 16) % 2


def main():
    uuid = str(torch.cuda.get_device_properties(0).uuid)
    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or "4c593ff4" not in uuid:
        log(f"wrong GPU {uuid}; exiting")
        return 2
    os.chdir(R / "tau2-bench")
    units = [u for u in json.loads((OUT / "units.json").read_text(encoding="utf-8")) if (OUT / f"u_{u['k']}.npz").is_file()]
    by_group = defaultdict(list)
    for u in units:
        if u["label"] == "bad":
            by_group[f"{u['kind']}:{u['ptype']}"].append(u)
            by_group[f"all:{u['ptype']}"].append(u)
    groups = {g: us for g, us in by_group.items() if len(us) >= MIN_BAD}
    goods = defaultdict(list)
    for u in units:
        if u["label"] == "good":
            goods[u["ptype"]].append(u)
    acts = {}

    def act(u):
        if u["k"] not in acts:
            z = np.load(OUT / f"u_{u['k']}.npz")
            acts[u["k"]] = (z["act"].astype(np.float32), z["grad"].astype(np.float32))
        return acts[u["k"]]

    mu = {pt: np.mean([act(u)[0] for u in us], axis=0) for pt, us in goods.items()}
    nl, nn = next(iter(mu.values())).shape
    rng = np.random.default_rng(0)
    plan = []
    for g, us in groups.items():
        pt = g.split(":")[1]
        if pt not in mu:
            continue
        for f in (0, 1):
            sel_units = [u for u in us if fold(f"{u['domain']}|{u['task']}") == f]
            test_bad = [u for u in us if fold(f"{u['domain']}|{u['task']}") != f]
            test_good = [u for u in goods[pt] if fold(f"{u['domain']}|{u['task']}") != f]
            if not sel_units or not test_bad:
                continue
            score = np.mean([act(u)[1] * (act(u)[0] - mu[pt]) for u in sel_units], axis=0).ravel()
            order = np.argsort(-score)
            for K in KS:
                top = order[:K]
                layers = top // nn
                rand = np.array([int(l) * nn + int(rng.integers(nn)) for l in layers])
                for tag, idx in (("top", top), ("random", rand)):
                    plan.append({"group": g, "ptype": pt, "fold": f, "K": K, "set": tag, "idx": idx.tolist(),
                                 "good": [u["k"] for u in test_good]})
    old = json.loads((OUT / "m1b.json").read_text(encoding="utf-8"))["rows"]
    assert len(old) == len(plan), (len(old), len(plan))
    for o, p in zip(old, plan):
        assert (o["group"], o["fold"], o["K"], o["set"]) == (p["group"], p["fold"], p["K"], p["set"])
        assert o["layers"] == sorted({int(x) // nn for x in p["idx"]}), "plan differs from m1_ablate.py"
    plan = [p for p in plan if p["ptype"] in ("T-name", "T-args")]
    rc = {r["k"]: r for r in json.loads((RC2 / "rows.json").read_text(encoding="utf-8"))}
    byk = {u["k"]: u for u in units}
    need = sorted({k for p in plan for k in p["good"]})
    missing = [k for k in need if k not in rc]
    log(f"{len(plan)} ablation sets on T-name/T-args, {len(need)} good units, {len(missing)} without re-contrast g")
    want = {(byk[k]["cond"], byk[k]["sim"], byk[k]["turn"]) for k in need}
    seqs = {}
    for domain in ("airline", "retail", "telecom"):
        conds = sorted({byk[k]["cond"] for k in need if byk[k]["domain"] == domain})
        if not conds:
            continue
        for domain_, cond, task, sim, tel in bt.episodes(Path("data/simulations/pilot"), Path("data/jlens-telemetry/pilot"), [domain], conds):
            for line in tel.open(encoding="utf-8"):
                rec = json.loads(line)
                key = (cond, sim["id"], int(rec["turn_index"]))
                if key in want:
                    seqs[key] = (rec["input_ids"], rec["generated_ids"])
    tok, model = bt.load_model(os.environ["JC_MODEL"], "cuda")
    blocks = model.model.layers
    state = {"abl": None}

    def pre_down(i):
        def f(module, args):
            if state["abl"] is not None and i in state["abl"]:
                x = args[0].clone()
                idx, val = state["abl"][i]
                x[0, -1, idx] = val
                return (x,)
        return f

    for i, b in enumerate(blocks):
        b.mlp.down_proj.register_forward_pre_hook(pre_down(i))

    def abl_of(p):
        d = defaultdict(list)
        for x in p["idx"]:
            d[int(x) // nn].append(int(x) % nn)
        pt = p["ptype"]
        return {l: (torch.tensor(ns, device="cuda"), torch.tensor(mu[pt][l, ns], device="cuda", dtype=torch.bfloat16)) for l, ns in d.items()}

    by_unit = defaultdict(list)
    for pi, p in enumerate(plan):
        for k in p["good"]:
            by_unit[k].append(pi)
    res = defaultdict(dict)
    base = {}
    t0 = time.time()
    for n, (k, pis) in enumerate(sorted(by_unit.items())):
        u = byk[k]
        inp, gen = seqs[(u["cond"], u["sim"], u["turn"])]
        seq = list(inp) + list(gen[:u["d"]])
        g2 = rc[k]["g_rc_id"] if k in rc else u["g"]
        with torch.no_grad():
            cache = None
            for s in range(0, len(seq) - 1, CHUNK):
                ids = torch.tensor([seq[s:min(s + CHUNK, len(seq) - 1)]], device="cuda")
                cache = model.model(input_ids=ids, past_key_values=cache, use_cache=True).past_key_values

            def one(abl):
                state["abl"] = abl
                out = model.model(input_ids=torch.tensor([[seq[-1]]], device="cuda"), past_key_values=copy.deepcopy(cache), use_cache=True)
                state["abl"] = None
                lg = model.lm_head(out.last_hidden_state[0, -1]).float()
                return int(lg.argmax()) == u["c"], float(lg[u["c"]] - lg[g2]), float(lg[u["c"]] - lg[u["g"]])

            base[k] = one(None)
            for pi in pis:
                res[pi][k] = one(abl_of(plan[pi]))
        del cache
        if n % 20 == 0:
            log(f"units {n}/{len(by_unit)}, {time.time() - t0:.0f}s")
    log(f"baseline: top1 {np.mean([b[0] for b in base.values()]):.3f}, m_rc>0 {np.mean([b[1] > 0 for b in base.values()]):.3f}, "
        f"m_orig>0 {np.mean([b[2] > 0 for b in base.values()]):.3f}")
    rows = []
    for pi, p in enumerate(plan):
        r = res[pi]
        ks = p["good"]
        rows.append({k: p[k] for k in ("group", "ptype", "fold", "K", "set")} | {
            "n_good": len(ks),
            "kept_top1": float(np.mean([r[k][0] for k in ks])) if ks else None,
            "kept_rc": float(np.mean([r[k][1] > 0 for k in ks])) if ks else None,
            "kept_orig": float(np.mean([r[k][2] > 0 for k in ks])) if ks else None,
            "base_top1": float(np.mean([base[k][0] for k in ks])) if ks else None})
    bad_rows = {(o["group"], o["fold"], o["K"], o["set"]): o for o in old}
    agg = defaultdict(lambda: defaultdict(list))
    for r in rows:
        agg[(r["group"], r["K"])][r["set"]].append(r)

    def wavg(rs, key, nkey):
        den = sum(x[nkey] for x in rs)
        return sum((x[key] or 0) * x[nkey] for x in rs) / den if den else None

    md = ["# M1b good-kept re-check (T-name / T-args groups; same ablation sets as m1b.md)", "",
          "kept_top1 = chosen token still argmax after ablation. kept_rc = m' > 0 vs the re-contrast alternative (out_rc2). "
          "kept_orig = the original M1b criterion (runner-up, often a spelling variant).", "",
          "| group | K | bad flip (top) | bad flip (random) | kept_top1 (top) | kept_rc (top) | kept_orig (top) | kept_top1 (random) | localized (re-scored)? |",
          "|---|---|---|---|---|---|---|---|---|"]
    verdict = {}
    for (g, K), d in sorted(agg.items()):
        tb = [bad_rows[(x["group"], x["fold"], x["K"], "top")] for x in d["top"]]
        rb = [bad_rows[(x["group"], x["fold"], x["K"], "random")] for x in d["random"]]
        fb, fr = wavg(tb, "bad_flip", "n_bad"), wavg(rb, "bad_flip", "n_bad")
        k1, krc, kor = wavg(d["top"], "kept_top1", "n_good"), wavg(d["top"], "kept_rc", "n_good"), wavg(d["top"], "kept_orig", "n_good")
        k1r = wavg(d["random"], "kept_top1", "n_good")
        loc = fb is not None and fb >= 0.30 and (fr or 0) <= 0.05 and (k1 or 0) >= 0.90
        verdict[g] = verdict.get(g, False) or loc
        md.append(f"| {g} | {K} | {fb:.2f} | {fr:.2f} | {k1:.2f} | {krc:.2f} | {kor:.2f} | {k1r:.2f} | {'YES' if loc else 'no'} |")
    md += ["", f"- good units: {len(by_unit)}; without re-contrast g (fell back to the original g): {len(missing)}", "",
           "## Re-scored verdict (flip >= 30 %, random <= 5 %, kept_top1 >= 90 % at some K)", ""]
    md += [f"- {g}: {'LOCALIZED' if v else 'not localized'}" for g, v in sorted(verdict.items())]
    (OUT / "m1b_goodkept.json").write_text(json.dumps({"rows": rows, "verdict": verdict}, indent=1), encoding="utf-8")
    (OUT / "m1b_goodkept.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log("GOODKEPT_DONE")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
