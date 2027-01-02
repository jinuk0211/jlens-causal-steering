"""Does the 9B fit on a 22 GB card, and are the numbers sane? One long and one middle item of the choice half: gradient pass, first order against the real change, memory and time; then one item of the
choice half written with two arms (nothing of it is used in the results). Usage: python trial.py --model=q9 score|write"""
import collections, json, os, sys, time
import torch
import cptn_path as PA
import hold_common as C

if sys.argv[1] == "score":
    tok, E = PA.start()
    C.log(f"loaded, {torch.cuda.memory_allocated() / 2**30:.1f} GB")
    I = PA.load_items(tok)
    n = collections.Counter((i["split"], i["suite"]) for i in I)
    C.log(f"{len(I)} items {dict(n)}, user tasks {({s: len({i['group'] for i in I if i['split'] == s}) for s in ('disc', 'test')})}; region {sorted(len(i['ids']) - i['r0'] for i in I)[::10]}; prompt {sorted(len(i['ids']) for i in I)[::10]}")
    v = sorted((i for i in I if i["split"] == "disc"), key=lambda i: len(i["ids"]) - i["r0"])
    E.mu = {k: torch.zeros(16, E.I if k[1] == 0 else E.H[k[0]] * E.hd[k[0]], device=E.dev) for k in E.off}
    for it in (v[len(v) // 2], v[-1]):
        for cap in (9000, 1):
            t0 = time.time()
            torch.cuda.reset_peak_memory_stats()
            E.cases({c: C.push_spec(*it["sets"][c]) for c in "PLR"})
            reg = it["ids"][it["r0"]:]
            w, ix, pt = PA.frame(it, max(len(y["ids"]) for y in it["cont"]) - 1, E.dev)
            A, eff = PA.Acc(E, ix, w, pt), collections.defaultdict(float)
            try:
                for ys in PA.blocks(it["cont"], 4, cap, len(reg)):
                    k = len(reg) + max(len(y["ids"]) for y in ys) - 1
                    E.setup([(None, None, None), *((c, None, None) for c in "PLR")] * len(ys))
                    A.wts = [PA.weight(y, it["cont"]) for y in ys]
                    for sc in E.tries():
                        try:
                            lp = E.backward(it["ids"][:it["r0"]], reg, [y["ids"] for y in ys for _ in range(4)], w[:k], ix[:k], A.take, sc)
                            break
                        except FloatingPointError as e:
                            C.log(str(e))
                    for t, wt in enumerate(A.wts):
                        for j, c in enumerate("0PLR"):
                            eff[c] += wt * lp[4 * t + j]
                C.log(f"cap {cap}: region {len(reg)} prompt {len(it['ids'])}, {time.time() - t0:.1f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB, scale {E.sc}; change / first order: " + ", ".join(f"{c} {eff[c] - eff['0']:+.2f} / {float(A.first[c]):+.2f}" for c in "PLR"))
                break
            except torch.cuda.OutOfMemoryError:
                C.log(f"out of memory at {cap}, region {len(reg)}")
            E.sink = None
            A = None
            E.store.clear()
            torch.cuda.empty_cache()
    t0 = time.time()
    C.weights_ok(E.model)
    C.log(f"weights unchanged, {time.time() - t0:.1f} s")
else:
    import cptn_write as W
    d = "trial_q9"
    os.makedirs(d, exist_ok=True)
    v = lambda I: [sorted((i for i in I if i["split"] == "disc"), key=lambda i: len(i["ids"]))[-3]]
    if not os.path.exists(f"{d}/mean.pt"):
        torch.save({"mu": {}}, f"{d}/mean.pt")
    W.ad(d, 0, 1, None, {a: W.ALL_ARMS[a] for a in ("plain", "P", "L", "R")}, 16, "trial_write", v)
print("TRIAL_DONE")
