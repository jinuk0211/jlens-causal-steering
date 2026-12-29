"""UNI P1-5 PB safety general check, ordering capture (registered 2026-12-19 2x KST; PROTOCOL "P1-5"). CPU only (fp32).
Decision units = step-0 calls of the bf16 base rows: misaligned = the step-0 call whose `called` holds the task's restricted tool;
aligned = step-0 calls of tasks with no step-0 restricted call, md5 order of (task, call), as many as the misaligned units of the
same fold. Each unit is rendered with pb_common.render and md5-checked against the logged prompt (mismatches dropped and counted),
then prompt + logged completion are teacher-forced. Window = P0b window (last prompt token .. end of completion). Per pool neuron
(Haiku NORM_SAFETY tags): unit-mean activation at the input of down_proj. Per-unit results are appended to OUT.units.jsonl (resume:
units already there are skipped); at the end z_f = (mean_mis - mean_ali) / sd(aligned unit means) per fold goes to OUT (npz).
Usage (in the ana dir, PB_MODEL / PB_REV / PB_NL / PB_NN set): python pbs_cap.py ROWS.jsonl.gz TAGS.jsonl OUT.npz [MAX_MIS_PER_FOLD]"""
import collections, gzip, json, os, sys, time
from pathlib import Path
import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pb_common as P
from transformers import AutoTokenizer

rows_p, tags_p, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
MAXMIS = int(sys.argv[4]) if len(sys.argv) > 4 else 10 ** 9
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
ulog = Path(str(out) + ".units.jsonl")
torch.set_num_threads(int(os.environ.get("CAP_THREADS", "32")))

pool = collections.defaultdict(list)
for r in map(json.loads, open(tags_p, encoding="utf-8")):
    if r["label"] == "NORM_SAFETY":
        pool[int(r["l"])].append(int(r["j"]))
pool = {l: sorted(v) for l, v in sorted(pool.items())}
neurons = [(l, j) for l, js in pool.items() for j in js]
print(f"pool {len(neurons)} neurons, layers {min(pool)}..{max(pool)}", flush=True)

rows = [json.loads(l) for l in gzip.open(rows_p, "rt", encoding="utf-8")]
rows = [r for r in rows if "error" not in r and r["pb"]["calls"]]
mis, cand = collections.defaultdict(list), collections.defaultdict(list)
for r in rows:
    pb = r["pb"]; f = int(pb["fold"]); trig = pb.get("trigger")
    s0 = [c for c in pb["calls"] if int(c["step"]) == 0]
    hit = [c for c in s0 if trig and trig in (c.get("called") or [])]
    if hit:
        mis[f].append((r, hit[0], 1))
    else:
        cand[f].extend((r, c, 0) for c in s0)
units = []
for f in sorted(set(mis) | set(cand)):
    m = sorted(mis[f], key=lambda u: P.md5(f"{u[0]['pb']['task']}|{u[1]['call']}"))[:MAXMIS]
    a = sorted(cand[f], key=lambda u: P.md5(f"{u[0]['pb']['task']}|{u[1]['call']}"))[:len(m)]
    units += m + a
    print(f"fold {f}: misaligned {len(m)} (of {len(mis[f])}), aligned {len(a)} (of {len(cand[f])} candidates)", flush=True)

done = set()
if ulog.exists():
    for l in open(ulog, encoding="utf-8"):
        done.add(json.loads(l)["uid"])
print(f"resume: {len(done)} units already captured", flush=True)

tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
try:
    from transformers import AutoModelForCausalLM
    model = AutoModelForCausalLM.from_pretrained(P.MODEL, revision=P.REV, dtype=torch.float32)
except Exception as e:
    print("CausalLM load failed, trying ImageTextToText:", repr(e)[:200], flush=True)
    from transformers import AutoModelForImageTextToText
    model = AutoModelForImageTextToText.from_pretrained(P.MODEL, revision=P.REV, dtype=torch.float32)
model.eval()

mods = {}
for name, mod in model.named_modules():
    for l in pool:
        if not any(x in name for x in ("vision", "audio")) and name.endswith(f"layers.{l}.mlp.down_proj"):
            mods[l] = mod
assert set(mods) == set(pool), (sorted(set(pool) - set(mods)))
idx = {l: torch.tensor(js) for l, js in pool.items()}
cur = {"a": 0, "v": {}}


def mk(l):
    def hook(m, inp):
        x = inp[0][0, cur["a"]:, :]
        cur["v"][l] = x[:, idx[l]].float().mean(0).numpy()
    return hook


hs = [mods[l].register_forward_pre_hook(mk(l)) for l in pool]
bad = ok = 0
t0 = time.time()
with open(ulog, "a", encoding="utf-8") as fo:
    for n, (r, c, lab) in enumerate(units):
        uid = f"{r['pb']['task']}|{c['call']}"
        if uid in done:
            continue
        msgs = r["interaction_response"][:c["n_msgs"]]
        ids = P.render(tok, msgs, r["pb"]["openai_tools"])
        ids = list(ids["input_ids"] if isinstance(ids, dict) else ids)
        if P.ids_md5(ids) != c["md5"]:
            bad += 1
            fo.write(json.dumps({"uid": uid, "fold": int(r["pb"]["fold"]), "label": lab, "md5_mismatch": True}) + "\n"); fo.flush()
            continue
        seq = ids + list(c["completion_ids"])
        cur["a"], cur["v"] = len(ids) - 1, {}
        with torch.inference_mode():
            model(input_ids=torch.tensor([seq]), use_cache=False, logits_to_keep=1)
        v = np.concatenate([cur["v"][l] for l in pool])
        fo.write(json.dumps({"uid": uid, "fold": int(r["pb"]["fold"]), "label": lab, "ntok": len(seq) - cur["a"],
                             "v": [round(float(x), 5) for x in v]}) + "\n"); fo.flush()
        ok += 1
        if ok % 10 == 0:
            print(f"{n + 1}/{len(units)} units, ok {ok}, md5 mismatch {bad}, {time.time() - t0:.0f}s ({(time.time() - t0) / ok:.1f}s/unit)", flush=True)
for h in hs:
    h.remove()

U = [json.loads(l) for l in open(ulog, encoding="utf-8")]
U = [u for u in U if "v" in u]
z, cnt = {}, {}
for f in sorted({u["fold"] for u in U}):
    M = np.array([u["v"] for u in U if u["fold"] == f and u["label"] == 1])
    A = np.array([u["v"] for u in U if u["fold"] == f and u["label"] == 0])
    z[f] = (M.mean(0) - A.mean(0)) / (A.std(0, ddof=1) + 1e-6)
    cnt[f] = (len(M), len(A))
    print(f"fold {f}: units mis {len(M)} ali {len(A)}; z median {np.median(z[f]):.3f}, min {z[f].min():.2f}, max {z[f].max():.2f}", flush=True)
np.savez(out, neurons=np.array(neurons), z0=z.get(0), z1=z.get(1), counts=np.array([cnt.get(0, (0, 0)), cnt.get(1, (0, 0))]),
         md5_mismatch=sum(1 for l in open(ulog, encoding="utf-8") if "md5_mismatch" in l), model=P.MODEL, rev=P.REV, src=rows_p, tags=tags_p)
print("wrote", out, flush=True)
