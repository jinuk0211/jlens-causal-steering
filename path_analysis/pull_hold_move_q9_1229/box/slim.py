"""rows without the texts, packed for the slow line. python slim.py ad|am OUT.gz"""
import glob, gzip, json, sys
k, o = sys.argv[1:]
n = 0
with gzip.open(o, "wt", 9) as f:
    for g in sorted(glob.glob("ad_path_q9/write_ad/rows_*.jsonl" if k == "ad" else "am_path_q9/write/rows_*.jsonl")):
        if "_from2" in g:
            continue
        for x in open(g, encoding="utf-8"):
            r = json.loads(x)
            if k == "ad":
                r["arms"] = {a: [v[:3] for v in y] for a, y in r["arms"].items()}
            else:
                r.pop("text")
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
            n += 1
print("SLIM", n)
