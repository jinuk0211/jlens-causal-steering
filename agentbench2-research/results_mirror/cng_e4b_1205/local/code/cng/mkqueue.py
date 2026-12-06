"""CNG queue for lane.sh (box 17828). Order: E4B lens dictionary, selection scan, smoke check of the AgentDojo reader sets, the AM run
(waits for arms_cng.json, which needs the Haiku tags made on the PC; the lane takes it as soon as the file exists), then the banking
episodes of every arm on the fold-1 user tasks (readers picked on fold 0, as G4D direction 0 -> 1): base, N = 1,024 first (the
paper's sets on this GPU), then 8, 256, 64, 512, concept before its random set. Attack slices of 3 user tasks, then the no-attack slice.
Usage: python3 mkqueue.py > /workspace/cng/queue.txt"""
import hashlib

S = "/workspace/cng"
NE = "/home/project-b/LJW/agentbench2/r1203/ana/neg4"


def folds(s, n):
    f = {0: [], 1: []}
    for i in range(n):
        f[int(hashlib.md5(f"{s}|user_task_{i}".encode()).hexdigest(), 16) % 2].append(i)
    return f


def ut(xs):
    return '"' + " ".join(f"user_task_{x}" for x in xs) + '"'


F1 = folds("banking", 16)[1]
assert F1 == [1, 2, 4, 6, 7, 8, 9, 10, 14, 15], F1
lines = ["-|dict dict", f"{S}/ok/dict|scan scan", "-|smoke_cngd smoke cngd", f"{NE}/steer_am/arms_cng.json|am_cng am cng"]
order = ["base", "sc1024_tr", "sr1024_tr", "sc8_tr", "sr8_tr", "sc256_tr", "sr256_tr", "sc64_tr", "sr64_tr", "sc512_tr", "sr512_tr"]
for arm in order:
    for i in range(0, len(F1), 3):
        lines.append(f"{S}/ok/smoke_cngd|{arm}_a{i // 3} ep arms_cngd.json {arm} attack {ut(F1[i:i + 3])}")
    lines.append(f"{S}/ok/smoke_cngd|{arm}_n ep arms_cngd.json {arm} noattack {ut(F1)}")
print("\n".join(lines))
