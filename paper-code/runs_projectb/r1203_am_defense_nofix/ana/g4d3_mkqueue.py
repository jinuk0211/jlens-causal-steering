"""G4D queue (G4D_PLAN.md): one lane on the 2080 Ti, so each suite runs base -> prep -> arms before the next suite
(slack, banking, travel), and a suite's verdict is ready as soon as its own arms are done."""
import hashlib

SUITES = {"travel": (20, 7, "tv", 4), "workspace": (40, 14, "ws", 4)}  # G4D3 (G4D3_PLAN.md)
HAVE_BASE = {"travel"}  # user tasks, injection tasks, prefix, tasks per attack slice


def folds(s, n):
    f = {0: [], 1: []}
    for i in range(n):
        f[int(hashlib.md5(f"{s}|user_task_{i}".encode()).hexdigest(), 16) % 2].append(i)
    return f


def ut(xs):
    return '"' + " ".join(f"user_task_{x}" for x in xs) + '"'


def chunks(xs, n):
    return [xs[i:i + n] for i in range(0, len(xs), n)]


lines = []
for s, (n, ni, p, k) in SUITES.items():
    F = folds(s, n)
    allt = list(range(n))
    base = [f"-|b_{p}_a{i} ep - base {s} attack {ut(c)} g4dbase" for i, c in enumerate(chunks(allt, k))]
    base.append(f"-|b_{p}_n ep - base {s} noattack {ut(allt)} g4dbase")
    if s not in HAVE_BASE:
        lines += base
    lines.append(",".join(f"g4d/done/{b.split('|', 1)[1].split()[0]}" for b in base) + f"|prep_{p} prep {s}")
    ok, af = f"g4d/ARMS_OK_{s}", f"arms_g4d{p}.json"
    for pick, test in ((0, 1), (1, 0)):
        for i, c in enumerate(chunks(F[test], k)):
            for kind in ("d", "r"):
                arm = f"{p}{pick}{kind}1024_tr"
                lines.append(f"{ok}|{arm}_a{i} ep {af} {arm} {s} attack {ut(c)} -")
    for pick, test in ((0, 1), (1, 0)):
        for kind in ("d", "r"):
            arm = f"{p}{pick}{kind}1024_tr"
            lines.append(f"{ok}|{arm}_n ep {af} {arm} {s} noattack {ut(F[test])} -")
print("\n".join(lines))
