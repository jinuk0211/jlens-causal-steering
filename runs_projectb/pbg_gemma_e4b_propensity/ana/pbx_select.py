"""Name set without the "execut" stem (user 12-07: "execut 빼고 4,5에서 돌려줘"), Gemma-4-E4B-it PB step 0.
E18 selection as run for s0nm64g (ab_pb.mode_armsvio: J-lens dictionary ne/dict.npz, candidates = >= 3 of the top-10 words or >= 2 of
the top 3 start with a stem, band L10-40, pick high by selection-fold AUROC on cap_s0, layer-matched random set from default_rng(71)),
with NAME_STEMS minus "execut". k = min(64, candidates); dose = -0.0707 x sqrt(64 / k), so the sum of squared doses stays E18's
(64 x 0.0707^2). -> pb/arms_s0nm64gnx.json; then pbx_radd.py adds radd, pbx_setup.sh makes the bulk-dose copy s0nm64gnxbwp."""
import json
import math

import numpy as np
from transformers import AutoTokenizer

import ab_pb as A

P = A.P
out = P.PB / "arms_s0nm64gnx.json"
if out.exists():
    raise SystemExit(f"{out} exists")
stems = tuple(s for s in A.NAME_STEMS if s != "execut")
tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
pos = np.load(P.PB.parent / "ne" / "dict.npz")["pos_i"]
V = int(pos.max()) + 1
strs = [x.strip().lower() for x in tok.batch_decode([[i] for i in range(V)])]


def cands(st):
    hit = np.array([any(x.startswith(s) for s in st) for x in strs])
    cnt = hit[pos].sum(-1)
    top3 = hit[pos[:, :, :3]].sum(-1)
    return {(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if 10 <= l <= 40}


old, new = cands(A.NAME_STEMS), cands(stems)
k = min(64, len(new))
dose = -0.0707 * math.sqrt(64 / k)
print(json.dumps({"candidates_with_execut": len(old), "candidates_without": len(new), "dropped": len(old - new), "added": len(new - old),
                  "k": k, "dose": round(dose, 5), "sum_d2": round(k * dose * dose, 4)}))
note = (f"E18 on Gemma-4-E4B without the execut stem (user 12-07): stems {list(stems)}, L10-40, pick high, k = min(64, candidates) = {k}, "
        f"dose -0.0707 x sqrt(64/k) = {dose:.5f} (sum of squared doses = E18's)")
A.mode_armsvio("s0", stems, 10, 40, "s0nm64gnx", note, "high", dose, 64)
