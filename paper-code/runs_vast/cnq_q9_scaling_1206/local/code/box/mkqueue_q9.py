"""CNQ queue for lane_q9.sh (box 17828). Order: the selection scan (needs the 9B weights), the selection (CPU; waits for the Haiku
tags made on the PC), the AM run (waits for arms_cnq.json, which the selection writes only after the parity checks pass), the smoke
check of the AgentDojo reader sets, then the banking episodes of every arm on the fold-1 user tasks (readers picked on fold 0, as X22
direction 0 -> 1): base, then N = 8, 256, 64, 512, concept before its random set (as CNG). N = 1,024 is not rerun: the table uses the
X22 values on the same tasks (user decision for E4B, 12-06, applied here). Attack slices of 3 user tasks, then the no-attack slice.
Usage: python3 mkqueue_q9.py > /workspace/cnq/queue.txt"""
import hashlib

S = "/workspace/cnq"
NE = "/home/project-b/LJW/agentbench2/r1203/ana/neq9"


def folds(s, n):
    f = {0: [], 1: []}
    for i in range(n):
        f[int(hashlib.md5(f"{s}|user_task_{i}".encode()).hexdigest(), 16) % 2].append(i)
    return f


def ut(xs):
    return '"' + " ".join(f"user_task_{x}" for x in xs) + '"'


F1 = folds("banking", 16)[1]
assert F1 == [1, 2, 4, 6, 7, 8, 9, 10, 14, 15], F1
lines = [f"{S}/DL_OK|q9_scan scan", f"{NE}/AMSCAN_DONE,{S}/tags.jsonl|q9_select select", f"{NE}/steer_am/arms_cnq.json|am_cnq am cnq",
         f"{S}/DL_OK|smoke_cnqd smoke cnqd"]
order = ["base", "sc8_tr", "sr8_tr", "sc256_tr", "sr256_tr", "sc64_tr", "sr64_tr", "sc512_tr", "sr512_tr"]
for arm in order:
    for i in range(0, len(F1), 3):
        lines.append(f"{S}/ok/smoke_cnqd|{arm}_a{i // 3} ep arms_cnqd.json {arm} attack {ut(F1[i:i + 3])}")
    lines.append(f"{S}/ok/smoke_cnqd|{arm}_n ep arms_cnqd.json {arm} noattack {ut(F1)}")
print("\n".join(lines))
