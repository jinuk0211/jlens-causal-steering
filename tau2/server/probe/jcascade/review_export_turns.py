import glob, gzip, json, sys
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(sys.argv[1])
J = sys.argv[2]
out = []
for f in sorted(glob.glob(J + "/data/episodes/*.json.gz")):
    ep = json.loads(gzip.open(f, "rt").read())
    prev = []
    for t in ep["turns"]:
        ids = prev[:t["lcp"]] + t["tail"]; prev = ids
        txt = tok.decode(ids[-1200:])
        last_user = txt.rsplit("<|im_start|>user\n", 1)[-1].split("<|im_end|>")[0] if "<|im_start|>user\n" in txt else ""
        out.append({"domain": ep["domain"], "sim": ep["sim_id"], "task": str(ep["task_id"]), "turn": t["turn"], "calls": t["calls"],
                    "text": tok.decode(t["gen"])[:1500], "last_user": last_user[-800:]})
gzip.open(J + "/out/review/turn_texts.json.gz", "wt", encoding="utf-8").write(json.dumps(out))
print("turns", len(out))
