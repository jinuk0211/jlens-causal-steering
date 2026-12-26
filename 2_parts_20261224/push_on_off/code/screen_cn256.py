import gzip, json, sys, time
from pathlib import Path
import torch
sys.path.insert(0, "/workspace/cptn_1223")
sys.path.insert(0, "/workspace/agentbench2-research/code")
import ab_core as C, cptn_trace as CT

units_path, out_path, shard, nshard = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
Z = json.load(gzip.open(units_path, "rt", encoding="utf-8"))
units = [u for i, u in enumerate(Z["units"]) if i % nshard == shard]
_, model = C.load()
T = CT.Tracer(model, bs=1, cf_cpu=True)
with open(out_path, "w", encoding="utf-8") as fh:
    for idx, u in enumerate(units):
        t0 = time.time()
        try:
            T.set_unit(u["ids"], u["w0"], u["w1"], u["spans"], u["pos_tok"], u["neg_tok"])
            T.set_pool(u["spec"])
            b = T.capture(False)
            p = T.capture(True)
            rs = CT.random_spec(T, u["spec"], int(u["seed"]) + 1223)
            T.set_pool(rs)
            pr = T.capture(True)
            row = {
                "uid": u["uid"], "n_tok": len(u["ids"]), "src": u["source"], "cond": u["condition"],
                "sid": u["sample_id"], "haiku": u["haiku_harmful"],
                "m0": round(b["margin"], 3), "m1": round(p["margin"], 3), "mr": round(pr["margin"], 3),
                "btop": b["top"], "ptop": p["top"], "rtop": pr["top"],
                "err": round(max(b["err"], p["err"], pr["err"]), 5),
                "sec": round(time.time() - t0, 1),
            }
            del b, p, pr
        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache()
            row = {"uid": u["uid"], "n_tok": len(u["ids"]), "error": "OOM"}
        fh.write(json.dumps(row) + "\n")
        fh.flush()
        print(f"[s{shard} {idx+1}/{len(units)}] {row}", flush=True)
