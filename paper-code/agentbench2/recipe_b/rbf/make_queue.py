FOLD = {"banking": {0: [0, 3, 5, 11, 12, 13], 1: [1, 2, 4, 6, 7, 8, 9, 10, 14, 15]},
        "travel": {0: [2, 4, 13, 15], 1: [0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 17, 18, 19]},
        "slack": {0: [0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20], 1: [2, 4, 9, 11, 13, 19]}}
CHUNK = {"banking": 3, "travel": 3, "slack": 4}
SEL = {"q9": {("banking", 0): "bk1", ("travel", 1): "tr0", ("travel", 0): "tr1", ("slack", 1): "sl0", ("slack", 0): "sl1"},
       "g4": {("banking", 0): "bk1", ("slack", 1): "sl0", ("slack", 0): "sl1"},
       "q4": {("banking", 0): "bt1", ("travel", 1): "-", ("travel", 0): "bt1", ("slack", 1): "sl0", ("slack", 0): "sl1"}}
lines = ["# M ARM MODE SUITE SEL TASKS  (plan B full AgentDojo scope 12-09; banking fold-1 tasks already done in rb/rbd_queue.txt)"]
for m in ("g4", "q9", "q4"):
    sfx = "mtr" if m.startswith("g") else "ntr"
    for (suite, t), sel in SEL[m].items():
        uts = FOLD[suite][t]
        for arm in ("U0", "R", "base", "U1"):
            a, s = (arm, "-") if arm == "base" else (f"{arm}_{sfx}", sel)
            for i in range(0, len(uts), CHUNK[suite]):
                lines.append(f"{m} {a} attack {suite} {s} {','.join(map(str, uts[i:i + CHUNK[suite]]))}")
            lines.append(f"{m} {a} noattack {suite} {s} {','.join(map(str, uts))}")
open("rbf_queue.txt", "w", newline="\n").write("\n".join(lines) + "\n")
inj = {"banking": 9, "travel": 7, "slack": 5}
tot = {}
for l in lines[1:]:
    m, a, mode, suite, s, tl = l.split()
    n = len(tl.split(","))
    tot.setdefault(m, [0, 0])[0 if mode == "attack" else 1] += n * (inj[suite] if mode == "attack" else 1)
print(len(lines) - 1, "slices", tot)
