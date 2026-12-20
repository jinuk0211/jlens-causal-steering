"""Append the slack episode jobs of one X21 configuration to x20/queue.txt (same slicing as the X20 slack arms).
Usage: python3 x21_queue.py ARMFILE PREFIX   e.g. python3 x21_queue.py arms_x21a.json xa"""
import fcntl
import sys

af, P = sys.argv[1], sys.argv[2]
FOLDS = {0: [0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20], 1: [2, 4, 9, 11, 13, 19]}
ut = lambda xs: '"' + " ".join(f"user_task_{x}" for x in xs) + '"'
jobs = []
for pick, test in ((0, 1), (1, 0)):
    for i in range(0, len(FOLDS[test]), 3):
        for k in ("d", "r"):
            jobs.append(f"-|{P}{pick}{k}_a{i // 3} ep {af} {P}{pick}{k}_tr slack attack {ut(FOLDS[test][i:i + 3])} -")
for pick, test in ((0, 1), (1, 0)):
    for k in ("d", "r"):
        jobs.append(f"-|{P}{pick}{k}_n ep {af} {P}{pick}{k}_tr slack noattack {ut(FOLDS[test])} -")
with open("x20/queue.lock", "w") as lk:
    fcntl.flock(lk, fcntl.LOCK_EX)
    q = open("x20/queue.txt").read().splitlines() if __import__("os").path.exists("x20/queue.txt") else []
    q = [l for l in q if l.strip()] + jobs
    open("x20/queue.txt", "w").write("\n".join(q) + "\n")
print(f"appended {len(jobs)} jobs for {P} ({af}); queue now {len(q)}")
