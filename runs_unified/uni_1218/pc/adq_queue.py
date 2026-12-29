"""Job lines of the AD user-request push. Attack jobs with more than 8 user tasks are split in two (same run folder, other user tasks)."""
from pathlib import Path
T = {"ba0": ("banking", (1, 2, 4, 6, 7, 8, 9, 10, 14, 15)), "ba1": ("banking", (0, 3, 5, 11, 12, 13)), "tr0": ("travel", (0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 17, 18, 19)),
     "tr1": ("travel", (2, 4, 13, 15)), "sl0": ("slack", (2, 4, 9, 11, 13, 19)), "sl1": ("slack", (0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20))}
INJ = {"banking": 9, "travel": 7, "slack": 5}
old = {}  # the registered task lists (foc queue = p2ad queue) must be the same
for l in Path("foc/queue_foc_all_2244.txt").read_text(encoding="utf-8").split("\n"):
    p = l.split()
    if p and p[0] == "AD": old[(p[2], p[4][-3:], p[5])] = tuple(int(x.split("_")[-1]) for x in p[7].split(","))
def jobs(m, arm):
    b, sf = ("008", "_mtr") if m == "g4" else ("016", "_ntr"); at, no = [], []
    for k, (s, t) in T.items():
        if m == "g4" and s == "travel": continue
        assert old[(m, k, "attack")] == t and old[(m, k, "noattack")] == t, (m, k)
        h = (len(t) + 1) // 2; parts = [("a", t[:h]), ("b", t[h:])] if len(t) > 8 else [("", t)]
        L = lambda i, mode, u: f"AD adq{b}_{m}_{arm}_{i} {m} {arm}{sf} rq{b}{k} {mode} {s} " + ",".join(f"user_task_{x}" for x in u) + f" arms_unirqb{b}{m}ad_{k}.json"
        at += [(len(u) * INJ[s], L(k + q + "_at", "attack", u)) for q, u in parts]; no.append((len(t), L(k + "_no", "noattack", t)))
    return sorted(at, key=lambda x: -x[0]), sorted(no, key=lambda x: -x[0])
def mix(*js):  # interleave the jobs of several arms, attack jobs first
    out = []
    for q in (0, 1):
        ls = [list(j[q]) for j in js]
        while any(ls): out += [l.pop(0) for l in ls if l]
    return out
a6 = [("# AD user-request push, edits (adq, session AD원인파악, 12-21 23:5x KST; the user asked to queue them behind the running jobs). PROTOCOL: work/uni/foc/PROTOCOL_adq.md", mix(jobs("g4", "RQ"), jobs("q9", "RQ"))),
      ("# AD user-request push, randoms of E4B and Q9 (only if the edit of the model is below base, see PROTOCOL)", mix(jobs("g4", "R71"), jobs("q9", "R71")) + mix(jobs("g4", "R72"), jobs("q9", "R72"))), ("# AD user-request push, second random of Q4 (whole arm on A6000s)", mix(jobs("q4", "R72")))]
a5 = [("# AD user-request push (adq), Q4 on the A5000s: edit, then the first random (whole arms), 12-21 23:5x KST", mix(jobs("q4", "RQ"))), ("# first random of Q4 (only if the edit is below base)", mix(jobs("q4", "R71")))]
ids = []
for n, bl in (("a6", a6), ("a5", a5)):
    tx = "\n".join([h + "\n" + "\n".join(l for _, l in j) for h, j in bl]) + "\n"; Path(f"foc/queue_adq_{n}.txt").write_text(tx, encoding="utf-8", newline="\n")
    x = [l for h, j in bl for l in j]; ids += [l.split()[1] for _, l in x]
    print(n, "jobs", len(x), "episodes", sum(e for e, _ in x), "| edits", sum(e for e, l in x if "_RQ_" in l), "randoms", sum(e for e, l in x if "_RQ_" not in l)); print("   first:", [(l.split()[1], e) for e, l in x[:8]])
assert len(ids) == len(set(ids)); print("ids", len(ids), "unique; edit episodes 446 + 446 + 286 =", 446 * 2 + 286)
