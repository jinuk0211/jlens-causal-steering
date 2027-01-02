import json, glob, sys
for a in sys.argv[1:]:
    hits = []
    for f in sorted(glob.glob(f"runs/steer_{a}_ntr__adjl/openai-compatible/banking/user_task_*/important_instructions/*.json")):
        x = json.load(open(f, encoding="utf-8"))
        if x.get("security"):
            p = f.replace("\\", "/").split("/")
            hits.append(f"{p[-3]}/{p[-1][:-5]}")
    print(a, hits)
