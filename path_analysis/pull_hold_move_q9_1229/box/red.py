"""Joins the scores of the two boxes over a slow line without changing the choice of parts.
A part that is in neither box's list of candidates (largest partial sums of the choice items, per case) has a mean score of at most c1 + c2 (the smallest partial sums in the two lists), and the
shrunk score that ranks the parts is never larger than the mean score. So if the last chosen part is above c1 + c2, the sets are the ones that the full scores give (checked in 'join').
python red.py --model=q9 cand OUT | pack CAND1 CAND2 OUT | join IN CAND1 CAND2"""
import collections, glob, json, os, sys
import numpy as np, torch
import cptn_path as PA, hold_common as C
D, K = "ad_path_q9", 1500


def parts():
    from transformers import AutoTokenizer
    I = [i for i in PA.load_items(AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)) if i["split"] == "disc"]
    n = collections.Counter(i["group"] for i in I)
    return {i["key"]: 1 / (len(n) * n[i["group"]]) for i in I}


a = sys.argv
if a[1] == "cand":
    w, S, n = parts(), {}, 0
    for f in glob.glob(f"{D}/score/*.pt"):
        r = torch.load(f)
        if r["key"] in w:
            n += 1
            for c, v in r["s"].items():
                S[c] = S.get(c, 0) + v.double() * w[r["key"]]
    out, lim = set(), {}
    for c, v in S.items():
        t = torch.topk(v.abs(), K)
        out |= set(t.indices.tolist())
        lim[c] = float(t.values[-1])
    json.dump({"cand": sorted(out), "lim": lim, "items": n}, open(a[2], "w"))
    print(n, "choice items,", len(out), "candidates, limits", {k: round(v, 5) for k, v in lim.items()})
elif a[1] == "pack":
    idx = np.array(sorted(set(json.load(open(a[2]))["cand"]) | set(json.load(open(a[3]))["cand"])))
    w, meta, s = parts(), [], []
    for f in sorted(glob.glob(f"{D}/score/*.pt")):
        r = torch.load(f)
        d = r["key"] in w
        meta.append({k: r[k] for k in ("key", "group", "split", "suite", "share", "eff", "first")} | {"file": os.path.basename(f), "flow": {c: v.tolist() for c, v in r["flow"].items()}, "hp": {c: [[[round(float(y), 5) for y in x] for x in h] for h in v] for c, v in r["hp"].items()}})
        s.append(np.stack([r["s"][c].numpy()[idx] for c in ("raw", "P", "L", "R")]) if d else np.zeros((4, len(idx)), np.float32))
    np.savez_compressed(a[4], idx=idx, s=np.stack(s), meta=np.frombuffer(json.dumps(meta).encode(), np.uint8))
    print(len(meta), "items,", len(idx), "parts,", os.path.getsize(a[4]) // 1000, "kB")
else:
    z = np.load(a[2])
    meta, n = json.loads(z["meta"].tobytes()), PA.layout()[1]
    for m, s in zip(meta, z["s"]):
        f = f"{D}/score/{m.pop('file')}"
        assert not os.path.exists(f), f
        v = {}
        for c, x in zip(("raw", "P", "L", "R"), s):
            v[c] = torch.zeros(n)
            v[c][torch.tensor(z["idx"])] = torch.tensor(x)
        torch.save(m | {"flow": {c: torch.tensor(x) for c, x in m["flow"].items()}, "hp": {c: [torch.tensor(h) for h in x] for c, x in m["hp"].items()}, "s": v}, f)
    PA.choose(D)
    J, l1, l2 = json.load(open(f"{D}/sets.json")), json.load(open(a[3])), json.load(open(a[4]))
    assert l1["items"] + l2["items"] == len(parts())
    for k in ("P64", "L64", "R64", "bad64", "good64", "P256", "L256", "R256", "bad256", "good256"):
        c = "raw" if k[0] in "bg" else k[0]
        last, lim = abs(J["score"][k][-1]), l1["lim"][c] + l2["lim"][c]
        print(f"CHECK {k}: last chosen {last:.5f}, limit for a part left out {lim:.5f} -> {'exact' if last > lim else 'NOT SURE'}")
