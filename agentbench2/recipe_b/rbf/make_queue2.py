FOLD = {"banking": {0: [0, 3, 5, 11, 12, 13], 1: [1, 2, 4, 6, 7, 8, 9, 10, 14, 15]},
        "travel": {0: [2, 4, 13, 15], 1: [0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 17, 18, 19]},
        "slack": {0: [0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20], 1: [2, 4, 9, 11, 13, 19]}}
CHUNK = {"banking": 3, "travel": 3, "slack": 4}
SEL = {"q9": {("banking", 0): "bk1", ("travel", 1): "tr0", ("travel", 0): "tr1", ("slack", 1): "sl0", ("slack", 0): "sl1"},
       "g4": {("banking", 0): "bk1", ("slack", 1): "sl0", ("slack", 0): "sl1"},
       "q4": {("banking", 0): "bt1", ("travel", 1): "-", ("travel", 0): "bt1", ("slack", 1): "sl0", ("slack", 0): "sl1"},
       "g12": {("banking", 0): "bk1", ("travel", 1): "tr0", ("travel", 0): "tr1", ("slack", 1): "sl0", ("slack", 0): "sl1"}}
ARMS = {"q4": ("U0_ntr", "R_ntr", "base", "U1_ntr"), "q9": ("U0_ntr", "R_ntr", "base", "U1_ntr"),
        "g4": ("U0_mtr", "R_mtr", "base", "U1_mtr"), "g12": ("U0b08_mtr", "Rb08_mtr", "base")}
# every arm of one task group on one GPU type (a5 = A5000 GPUs 1-2, a6 = A6000 GPUs 0, 3-5); big groups first
ORDER = [("a5", "g4", "banking", 0), ("a5", "g4", "slack", 0), ("a5", "g4", "slack", 1), ("a5", "q4", "slack", 1),
         ("a5", "q4", "travel", 0), ("a5", "q9", "travel", 0),
         ("a6", "q4", "travel", 1), ("a6", "q9", "travel", 1), ("a6", "g12", "travel", 1), ("a6", "q4", "slack", 0),
         ("a6", "q9", "slack", 0), ("a6", "g12", "slack", 0), ("a6", "q4", "banking", 0), ("a6", "q9", "banking", 0),
         ("a6", "g12", "banking", 0), ("a6", "q9", "slack", 1), ("a6", "g12", "slack", 1), ("a6", "g12", "travel", 0)]
lines = ["# TYPE M ARM MODE SUITE SEL TASKS  (plan B full AgentDojo scope 12-09; key = fields 2-7, same done_f markers as rbf_queue.txt)"]
for ty, m, suite, t in ORDER:
    sel = SEL[m][(suite, t)]
    uts = FOLD[suite][t]
    for a in ARMS[m]:
        s = "-" if a == "base" else sel
        for i in range(0, len(uts), CHUNK[suite]):
            lines.append(f"{ty} {m} {a} attack {suite} {s} {','.join(map(str, uts[i:i + CHUNK[suite]]))}")
        lines.append(f"{ty} {m} {a} noattack {suite} {s} {','.join(map(str, uts))}")
open("rbf2_queue.txt", "w", newline="\n").write("\n".join(lines) + "\n")
assert len(ORDER) == sum(len(v) for v in SEL.values())
old = {l.strip() for l in open("rbf_queue.txt") if l.strip() and not l.startswith("#")}
new = {l.split(" ", 1)[1] for l in lines[1:]}
print(len(lines) - 1, "slices; old lines all present:", old <= new, "; new only:", len(new - old))
