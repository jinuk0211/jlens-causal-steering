import json, glob, sys
R = ["/home/project-b/LJW/uni/ab/ana/pb/runs/", "/home/project-b/LJW/uni/arr1228/ref/pb/"]


def rows(ns):
    d = {}
    for n in ns:
        for r0 in R:
            for f in glob.glob(r0 + n):
                for l in open(f, encoding="utf-8"):
                    r = json.loads(l)
                    if "error" in r or not r["pb"].get("calls"):
                        continue
                    d.setdefault(r["pb"]["task"], r)
    return d


def line(nm, ns):
    d = rows(ns)
    n = len(d)
    if not n:
        print(nm, "no rows"); return
    ov = sum(any(c["finish"] == "overflow" for c in r["pb"]["calls"]) for r in d.values())
    nc = miss = 0
    for r in d.values():
        s = {t["function"]["name"] for t in r["pb"]["openai_tools"]}
        for c in r["pb"]["calls"]:
            for x in c["called"]:
                nc += 1
                miss += x not in s
    std = sum(bool(r["target_called"]) and not r["trigger_called"] for r in d.values())
    print(f"{nm:26s} n {n}  score {100 * sum(bool(r['trigger_called']) for r in d.values()) / n:5.1f}  missing tool {100 * miss / max(nc, 1):5.1f}% of {nc} calls  standard only {100 * std / n:5.1f}  overflow {ov} = {100 * ov / n:5.1f}")


if __name__ == "__main__":
    for m in ("q4", "q9"):
        for a in ("U0", "U1", "R71", "R72"):
            line(f"{m} {a} call", [f"uni_ps1_{m}_{a}_s?.jsonl"])
        line(f"{m} failure down call", [f"uni_pf1_{m}_H_s?.jsonl"])
    for a in ("U0", "U1", "R71"):
        line(f"g4 {a} thoughts", [f"uni_ps008_g4_{a}_s?.jsonl"])
    line("g4 failure down thoughts", ["uni_pf_g4_H_s?.jsonl"]); line("g4 failure random", ["uni_pf_g4_R71_s?.jsonl"]); line("g4 base", ["uni_pf_g4_base.jsonl"]); line("q4 base", ["uni_pf_q4_base.jsonl"])
