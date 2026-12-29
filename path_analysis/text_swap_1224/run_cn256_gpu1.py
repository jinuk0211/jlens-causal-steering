"""GPU-1 guarded runner for cptn_trace.py (cptn_1223 CN256 run).

Why a wrapper: on this Vast instance (2026-12-23), GPU 0 silently bit-flipped head.weight[91925]
(' Locate') by +528.0 at ~63 C (power sensor also reads 0.00 W). This runner:
  - refuses to run unless CUDA_VISIBLE_DEVICES=1,
  - snapshots exact fp32 sums/absmaxes of lm_head.weight and every layer's mlp.down_proj.weight
    at startup and verifies them before and after every unit (aborts loudly on any bit-flip),
  - also asserts every evaluated margin is finite and |margin| < 60.
"""
import argparse
import gzip
import json
import os
import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_trace as CT  # noqa: E402


def weight_checksum(model):
    lm = model.model.language_model if hasattr(model.model, "language_model") else model.model
    out = {}
    hw = model.lm_head.weight
    out["lm_head"] = (float(hw.float().sum()), float(hw.abs().max()), float(hw[91925].float().norm()))
    for i, b in enumerate(lm.layers):
        dw = b.mlp.down_proj.weight
        out[f"L{i}.down"] = (float(dw.float().sum()), float(dw.abs().max()))
    return out


def verify_checksum(ref, cur, label):
    for k, rv in ref.items():
        cv = cur[k]
        if any(a != b for a, b in zip(rv, cv)):
            raise SystemExit(f"HARDWARE WEIGHT CORRUPTION detected ({label}) at {k}: ref={rv} cur={cv}")


def main():
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 has silent VRAM bit-flips)")
    ap = argparse.ArgumentParser()
    ap.add_argument("units")
    ap.add_argument("out")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--smax", type=int, default=3)
    ap.add_argument("--nrand", type=int, default=3)
    ap.add_argument("--gap", type=float, default=0.5)
    ap.add_argument("--kcommit", type=int, default=8)
    ap.add_argument("--no-single", dest="no_single", action="store_true")
    ap.add_argument("--no-random-pool", dest="no_random_pool", action="store_true")
    ap.add_argument("--cf-cpu", dest="cf_cpu", action="store_true", default=True)
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()

    sys.path.insert(0, a.code_dir)
    import ab_core as C
    Z = json.load(gzip.open(a.units, "rt", encoding="utf-8"))
    if Z["meta"]["model"] != C.MODEL or Z["meta"]["rev"] != C.REV:
        raise SystemExit(f"model mismatch: {Z['meta']['model']} {Z['meta']['rev']}")
    _, model = C.load()
    ck0 = weight_checksum(model)
    CT.log(f"weight checksum recorded on GPU 1: lm_head={ck0['lm_head']}")

    T = CT.Tracer(model, bs=a.bs, cf_cpu=a.cf_cpu)
    orig_margins = T.margins

    def checked_margins(keeps):
        ms = orig_margins(keeps)
        for m in ms:
            if not (abs(m) < 60.0):
                verify_checksum(ck0, weight_checksum(model), f"bad_margin={m}")
                raise RuntimeError(f"Suspicious margin {m}")
        return ms

    T.margins = checked_margins

    out = Path(a.out)
    done, traced = set(), 0
    if out.exists():
        for line in out.open(encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            if "error" not in r:
                done.add(r["uid"])
                traced += "skip" not in r["pool"]
    units = Z["units"]
    CT.log(f"{len(units)} units in file, {len(done)} already done ({traced} traced); target {a.n}; bs={T.bs}; cf_cpu={a.cf_cpu}")
    with out.open("a", encoding="utf-8") as fh:
        for u in units:
            if traced >= a.n:
                break
            if u["uid"] in done:
                continue
            verify_checksum(ck0, weight_checksum(model), f"before {u['uid']}")
            try:
                row = CT.run_unit(T, u, a)
                if "pos_str" in u:
                    row["pos_str"], row["neg_str"], row["rpos"] = u["pos_str"], u["neg_str"], u["rpos"]
                if "ctx_tail" in u:
                    row["ctx_tail"] = u["ctx_tail"]
                if "condition" in u:
                    row["condition"] = u["condition"]
            except torch.cuda.OutOfMemoryError as e:
                row = {"uid": u["uid"], "error": "out of memory: " + str(e)[:300]}
                torch.cuda.empty_cache()
            verify_checksum(ck0, weight_checksum(model), f"after {u['uid']}")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            if "error" in row:
                CT.log(f"{u['uid']}: {row['error']}")
                continue
            p = row["pool"]
            if "skip" in p:
                CT.log(f"{u['uid']}: {p['skip']} (m0={p['m0']}, m1={p['m1']})")
                continue
            traced += 1
            nodes = sum(map(sum, p["path"]))
            CT.log(
                f"{traced}/{a.n} {u['uid']}: entry {p['entry']}, {nodes} nodes, "
                f"path_hit={p['controls']['path']['hit']}, "
                f"rand={row.get('random', {}).get('skip', 'traced' if 'random' in row else 'off')}, "
                f"{p['n_forward']} fwds, {p['sec']} s (bs={T.bs}) | {u.get('neg_str','')}->{u.get('pos_str','')}"
            )
    CT.log(f"CPTN_DONE {out} traced {traced}")


if __name__ == "__main__":
    main()
