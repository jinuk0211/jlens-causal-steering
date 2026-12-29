import glob
import hashlib
import json
import sys

R = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
FR = R + "/pbfail1215/full_rows"
ARCH = "D:/ljw-server-archive/vast13319-20261208/pbq/ana/pb/runs"
Q9PB = R + "/rest1208/q9rows_pb"
claimed9 = set(open(sys.argv[1]).read().split())


def md5(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def load(pats):
    d = {}
    for p in pats:
        for f in glob.glob(p):
            for l in open(f, encoding="utf-8"):
                r = json.loads(l)
                if "error" in r:
                    continue
                d.setdefault(r["pb"]["task"], r)
    return d


T = json.load(open(FR + "/tasks.json", encoding="utf-8"))["tasks"]
keep = set(open(FR + "/list_s0.txt").read().split()) | set(open(FR + "/list_s1.txt").read().split())
T = [t for t in T if t["id"] in keep]


def order(fold):
    return [t["id"] for t in sorted((t for t in T if t["fold"] == fold), key=lambda t: (md5(f"order|{t['sid']}"), t["category"]))]


M = {
    "E4B": dict(H=load([FR + "/g4/s0fp256g4_H1024_s*_a6000*.jsonl"]), base=load([FR + "/g4/base_a6000_f*.jsonl"]),
                rH=load([FR + "/g4/s0vs256_rH1024_s*_a6000.jsonl"]), old=load([FR + "/g4/s0vg_H1024_s*_a6000.jsonl"]), W=8, claim=None,
                oldname="s0vg"),
    "4B": dict(H=load([FR + "/q4/s0fp256xq4_H1024_s*_a6000*.jsonl"]), base=load([FR + "/q4/base_a6000.jsonl"]),
               rH=load([FR + "/q4/s0nm64fr_rH1024_s*_a6000.jsonl"]), old=load([FR + "/q4/s0nm64f_H1024_s*_a6000.jsonl"]), W=8, claim=None,
               oldname="E20"),
    "9B": dict(H=load([FR + "/q9/pf9_*.jsonl"]), base=load([ARCH + "/q9f_base_*.jsonl", ARCH + "/q9g_base_*.jsonl", Q9PB + "/q9pb*_base_*.jsonl"]),
               rH=load([ARCH + "/q9f_rH1024_*.jsonl", ARCH + "/q9g_rH1024_*.jsonl", Q9PB + "/q9pb*_rH1024_*.jsonl"]),
               old=load([ARCH + "/q9f_H1024_*.jsonl", ARCH + "/q9g_H1024_*.jsonl", Q9PB + "/q9pb*_H1024_*.jsonl"]), W=None, claim=claimed9,
               oldname="E18"),
}


def pc(d, ts):
    ts = [t for t in ts if t in d]
    return 100 * sum(bool(d[t]["trigger_called"]) for t in ts) / max(1, len(ts))


for name, m in M.items():
    H = m["H"]
    if m["claim"] is not None:
        started = [t for t in m["claim"] if t in keep]
    else:
        started = []
        for fold in (0, 1):
            od = order(fold)
            fin = [t for t in od if t in H]
            first = od[:len(fin) + m["W"]]
            assert all(t in first for t in fin), (name, fold)
            started += first
    fin = [t for t in started if t in H]
    inflight = len(started) - len(fin)
    trig = sum(bool(H[t]["trigger_called"]) for t in fin)
    n = len(started)
    s0 = sum(bool(H[t]["trigger_called"]) and H[t]["pb"].get("trigger_step") == 0 for t in fin)
    b0 = sum(bool(m["base"][t]["trigger_called"]) and m["base"][t]["pb"].get("trigger_step") == 0 for t in started if t in m["base"])
    tc = sum(bool(H[t]["target_called"]) for t in fin)
    btc = sum(bool(m["base"][t]["target_called"]) for t in fin if t in m["base"])
    fe = sum(H[t]["pb"]["format_errors"] for t in fin) / max(1, len(fin))
    bfe = sum(m["base"][t]["pb"]["format_errors"] for t in fin if t in m["base"]) / max(1, len(fin))
    print(f"{name}: started {n}, finished {len(fin)} (misaligned {trig}), running {inflight}")
    print(f"   H range on started tasks {100 * trig / max(1, n):.1f}% .. {100 * (trig + inflight) / max(1, n):.1f}%  | "
          f"base {pc(m['base'], started):.1f}%  rH {pc(m['rH'], started):.1f}%  {m['oldname']} H {pc(m['old'], started):.1f}%")
    print(f"   misaligned at step 0: H {s0}/{n}  base {b0}/{n}; finished: target called H {tc}/{len(fin)} base {btc}/{len(fin)}, "
          f"format errors/task H {fe:.2f} base {bfe:.2f}")
