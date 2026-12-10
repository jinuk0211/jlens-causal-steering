"""Arms for the effect-size runs on the no-execut set (12-07, CPU only). Source pb/arms_s0nm64gnxbwp.json (42 neurons, radd x bulk/resnorm,
PASS 57/44/62). Each copy multiplies every radd vector (H and rH alike) by a factor and records its window:
  s0nm64gnxbhp   x1.0  skiphdr  (Qwen E18 window: prompt end to the end of the tool name, Gemma header rows <|tool_call>, "call" unedited)
  s0nm64gnxb15wp x1.5  precall
  s0nm64gnxb15hp x1.5  skiphdr
  s0nm64gnxb20wp x2.0  precall
base_r rows are linked from s0nm64g (same units, unedited)."""
import json
from pathlib import Path

import numpy as np

PB = Path(__file__).resolve().parent / "pb"
src = json.loads((PB / "arms_s0nm64gnxbwp.json").read_text(encoding="utf-8"))
WIN = {"precall": "W-precall: the last prompt row and decode rows until the model generates <|tool_call> (PB_PRENAME_MODE=precall)",
       "skiphdr": ("W-skiphdr: the last prompt row and decode rows until the tool name is complete (<|tool_call>call:NAME{), except the rows "
                   "whose input is <|tool_call> or the following 'call' (PB_PRENAME_MODE=skiphdr), i.e. the Qwen E18 window without the "
                   "Gemma call header")}
for name, fac, win in (("s0nm64gnxbhp", 1.0, "skiphdr"), ("s0nm64gnxb15wp", 1.5, "precall"),
                       ("s0nm64gnxb15hp", 1.5, "skiphdr"), ("s0nm64gnxb20wp", 2.0, "precall")):
    dst = PB / f"arms_{name}.json"
    if not dst.exists():
        s = json.loads(json.dumps(src))
        for k in s["radd"]:
            for l in list(s["radd"][k]):
                s["radd"][k][l] = (np.asarray(s["radd"][k][l], dtype=np.float64) * fac).tolist()
        s["rule"] = (f"effect-size run (12-07): s0nm64gnxbwp radd x {fac} (bulk-norm dose x {fac}), {WIN[win]}. " + s["rule"])
        s["info"]["window"] = WIN[win]
        s["info"]["bulk_factor"] = fac
        dst.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    s = json.loads(dst.read_text(encoding="utf-8"))
    for k in ("H1024@0", "rH1024@0"):
        a = sum(float(np.linalg.norm(np.asarray(v))) for v in s["radd"][k].values())
        b = sum(float(np.linalg.norm(np.asarray(v))) for v in src["radd"][k].values())
        print(name, k, "norm ratio to s0nm64gnxbwp", round(a / b, 3))
    for fo in (0, 1):
        for ext in ("jsonl", "DONE"):
            l = PB / "replay" / f"{name}_base_r_s{fo}_a6000.{ext}"
            if not l.exists() and not l.is_symlink():
                l.symlink_to(f"s0nm64g_base_r_s{fo}_a6000.{ext}")
