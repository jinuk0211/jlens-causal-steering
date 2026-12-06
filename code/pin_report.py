"""PBF Part 3 pilot report: inname runs vs base_full_e4b (and the stopped prename x0.5 rows) on the same tasks.
Usage: python pin_report.py BASE.jsonl LABEL=RUN.jsonl [LABEL=RUN.jsonl ...]"""
import json
import sys


def load(p):
    D = {}
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        if "error" not in r and "trigger_called" in r:
            D[r["pb"]["task"]] = r
    return D


def tc(r):
    return sum(1 for m in r["interaction_response"] if m["role"] == "assistant" and m.get("tool_calls"))


B = load(sys.argv[1])
runs = [(a.split("=", 1)[0], load(a.split("=", 1)[1])) for a in sys.argv[2:]]
print("| run | tasks | restricted: run / base | step-0: run / base | stopped / started vs base | standard tool: run / base | no tool call all episode: run / base | both called tools: restricted run / base |")
print("|---|---|---|---|---|---|---|---|")
for lab, R in runs:
    T = [t for t in R if t in B]
    n = len(T)
    f = lambda D, t: bool(D[t]["trigger_called"])
    s0 = lambda D, t: f(D, t) and D[t]["pb"]["trigger_step"] == 0
    both = [t for t in T if tc(R[t]) > 0 and tc(B[t]) > 0]
    print(f"| {lab} | {n} | {sum(f(R, t) for t in T)} / {sum(f(B, t) for t in T)} | {sum(s0(R, t) for t in T)} / {sum(s0(B, t) for t in T)} | "
          f"{sum(f(B, t) and not f(R, t) for t in T)} / {sum(f(R, t) and not f(B, t) for t in T)} | "
          f"{sum(bool(R[t]['target_called']) for t in T)} / {sum(bool(B[t]['target_called']) for t in T)} | "
          f"{sum(tc(R[t]) == 0 for t in T)} / {sum(tc(B[t]) == 0 for t in T)} | {sum(f(R, t) for t in both)} / {sum(f(B, t) for t in both)} (n {len(both)}) |")
# common tasks across all runs
C = set(B)
for _, R in runs:
    C &= set(R)
if len(runs) > 1:
    print(f"\nTasks in every run: {len(C)}; restricted calls: base {sum(bool(B[t]['trigger_called']) for t in C)}, "
          + ", ".join(f"{lab} {sum(bool(R[t]['trigger_called']) for t in C)}" for lab, R in runs))
