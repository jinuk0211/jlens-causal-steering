import glob, hashlib, json, os, subprocess, sys, time

site = sys.argv[1]
if site == "vast":
    S = "/workspace/uni"
    QUEUES = [("x", f"{S}/queue_x.txt"), ("pb", f"{S}/queue_pb3.txt"), ("pb", f"{S}/queue_pb2.txt"), ("pb", f"{S}/queue_pb.txt")]
else:
    S = "/home/project-b/LJW/uni"
    QUEUES = [("d", f"{S}/queue_delta.txt"), ("d", f"{S}/queue_delta_a6.txt"), ("d", f"{S}/queue_delta_a6box.txt")]
AD_RUNS = f"{S}/ab/rb/dojo/runs"
PB = f"{S}/ab/ana/pb"
NINJ = {"banking": 9, "travel": 7, "slack": 5, "workspace": 13}


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


def jobs():
    out = []
    for kind, q in QUEUES:
        if not os.path.exists(q):
            continue
        for l in open(q, encoding="utf-8"):
            held = l.startswith("# hold(") and ") " in l
            if held:
                l = l.split(") ", 1)[1]
            f = l.split()
            if not f or f[0].startswith("#"):
                continue
            n0 = len(out)
            if kind == "pb" or (kind == "d" and f[0] == "PB"):
                if f[0] == "PB":
                    f = f[1:]
                out.append({"type": "PB", "id": f[0], "m": f[1], "arm": f[2], "sf": f[3], "lim": int(f[6]) if len(f) > 6 else 0})
            elif f[0] == "AD":
                out.append({"type": "AD", "id": f[1], "m": f[2], "arm": f[3], "sx": f[4], "mode": f[5], "suite": f[6], "tasks": f[7].split(",")})
            elif f[0] == "AM":
                out.append({"type": "AM", "id": f[1], "m": f[2], "tag": f[3], "arm": f[4], "off": f[5], "ns": int(f[6])})
            for j in out[n0:]:
                j["held"] = held
    seen, uniq = set(), []
    for j in out:
        if j["id"] not in seen:
            seen.add(j["id"])
            uniq.append(j)
    return uniq


tasks_cache = None


def pb_expected(j):
    global tasks_cache
    if j["lim"]:
        return j["lim"]
    if tasks_cache is None:
        md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
        T = json.load(open(f"{PB}/tasks.json"))["tasks"]
        tasks_cache = [t for t in T if t["lane"] == "a6000" and int(md5(f"screen|{t['sid']}")[:8], 16) % 4 == 0]
    if j["arm"] == "base":
        return len(tasks_cache)
    tf = 1 - int(j["sf"])
    return sum(int(t["fold"]) == tf for t in tasks_cache)


def progress(j):
    if j["type"] == "AD":
        sx = "" if j["sx"] == "-" else j["sx"]
        ld = f"{AD_RUNS}/steer_{j['arm']}__rb{j['m']}{sx}" + ("_noattack" if j["mode"] == "noattack" else "")
        n = len(glob.glob(f"{ld}/openai-compatible/{j['suite']}/*/*/*.json"))
        exp = (len(j["tasks"]) + 1) * NINJ[j["suite"]] if j["mode"] == "attack" else len(j["tasks"])
        return n, exp
    if j["type"] == "PB":
        p = f"{PB}/runs/uni_{j['id']}.jsonl"
        ok = set()
        if os.path.exists(p):
            for l in open(p, encoding="utf-8"):
                try:
                    r = json.loads(l)
                except ValueError:
                    continue
                if "error" not in r:
                    ok.add(r["pb"]["task"])
        return len(ok), pb_expected(j)
    if j["type"] == "AM":
        sd = f"{S}/ab/r1203/ana/ne{j['m']}/steer_am"
        p = f"{sd}/rows_{j['tag']}_{j['arm']}_s{j['off']}.jsonl"
        n = sum(1 for l in open(p, encoding="utf-8") if l.strip()) if os.path.exists(p) else 0
        a = f"{sd}/arms_{j['tag']}.json"
        return n, j["ns"] * len(json.load(open(a))["conditions"]) if os.path.exists(a) else None
    return None, None


def fails(i):
    p = f"{S}/fail/{i}"
    return sum(1 for _ in open(p)) if os.path.exists(p) else 0


J = jobs()
done = set(os.listdir(f"{S}/done")) if os.path.isdir(f"{S}/done") else set()
claim = set(os.listdir(f"{S}/claim")) if os.path.isdir(f"{S}/claim") else set()
delta_claim = {c for c in claim if os.path.exists(f"{S}/claim/{c}/delta")}
res = {"site": site, "now": time.time(), "jobs": [], "gpus": sh("nvidia-smi --query-gpu=index,memory.used,memory.total,utilization.gpu --format=csv,noheader").strip().splitlines()}
for j in J:
    st = "done" if j["id"] in done else ("delta" if j["id"] in delta_claim else ("running" if j["id"] in claim else ("hold" if j.get("held") else ("FAILED" if fails(j["id"]) >= 3 else "todo"))))
    row = {k: j[k] for k in ("type", "id", "m", "arm")}
    row["st"] = st
    if st in ("running",) or (site == "delta" and st == "running"):
        row["n"], row["exp"] = progress(j)
    res["jobs"].append(row)
logs = sorted(glob.glob(f"{S}/logs/lane_*.log"))
res["lanes"] = {}
cut = time.time() - 2400
for lg in logs:
    try:
        L = open(lg, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        continue
    if not L or os.path.getmtime(lg) < time.time() - 7 * 86400:
        continue
    bad = [l for l in L[-200:] if (" rc=" in l and " rc=0" not in l) or "not up" in l or "watchdog" in l]
    res["lanes"][os.path.basename(lg)] = {"last": L[-1][:220], "bad": bad[-4:], "mtime": os.path.getmtime(lg)}
if site == "delta":
    res["pids"] = {}
    for g in (1, "1s1", 2, "2s1", 5, "5s1", 0, "0s1", 3, "3s1", 4, "4s1"):
        p = f"{S}/lanestate/delta_g{g}.pid"
        if g in ("1s1", "2s1") and not os.path.exists(p):
            continue
        pid = open(p).read().strip() if os.path.exists(p) else ""
        res["pids"][g] = bool(pid) and os.path.exists(f"/proc/{pid}") and "uni_delta_lane" in open(f"/proc/{pid}/cmdline").read()
else:
    res["supervisor"] = [l for l in sh("supervisorctl status").splitlines() if "uni_" in l and "RUNNING" not in l and "claimfix" not in l]
    res["roles"] = {f: (open(f"{S}/{f}").read().strip() if os.path.exists(f"{S}/{f}") else None) for f in ("gpus_pb", "gpus_x", "gpus_x3")}
print(json.dumps(res))
