import glob, json, os
S = "/workspace/pbq"; R = S + "/ana/pb/runs"; Q = S + "/q9g"
def clean(pat):
    ok = set()
    for f in glob.glob(f"{R}/{pat}"):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            if "error" not in r:
                ok.add(r["pb"]["task"])
    return ok
rd = lambda n: open(f"{Q}/{n}").read().split()
f1, f0, allt = rd("list_H_s0.txt"), rd("list_H_s1.txt"), rd("list_base.txt")
pb2_0, pb2_1 = set(rd("to_pb2_s0.txt")), set(rd("to_pb2_s1.txt"))
base, H, rH = clean("q9[fg]_base_*.jsonl"), clean("q9[fg]_H1024_*.jsonl"), clean("q9[fg]_rH1024*.jsonl")
out = {"base": [t for t in allt if t not in base],
       "H_s0": [t for t in f1 if t not in H and t not in pb2_0], "rH_s0": [t for t in f1 if t not in rH and t not in pb2_0],
       "H_s1": [t for t in f0 if t not in H and t not in pb2_1], "rH_s1": [t for t in f0 if t not in rH and t not in pb2_1]}
os.makedirs(f"{S}/p3", exist_ok=True)
for k, v in out.items():
    open(f"{S}/p3/p3_{k}.txt", "w").write("\n".join(v) + ("\n" if v else ""))
    print(k, len(v))
print("clean rows: base", len(base), "H", len(H), "rH", len(rH), "| fold-1", len(f1), "fold-0", len(f0), "all", len(allt))
