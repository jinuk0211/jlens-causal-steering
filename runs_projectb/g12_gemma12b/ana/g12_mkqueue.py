"""G12 queue (Gemma-4-12B-it, GPUs 3-5, one lane each, g4d_lane.sh). A lane takes the first job whose inputs exist, so the AM jobs
(listed first) start as soon as they can: selection responses -> scan; our lens -> dictionary; both -> gate + select -> test in
three condition thirds. Then AgentDojo banking, slack, travel as G4D / G4D2: base attack slices and no-attack -> prep (units,
request parity, 15 % base gate, reader capture and cap arms per fold, smoke) -> cap and same-layer random arms per fold."""
import hashlib

SUITES = {"banking": (16, 9, "bk", 3), "slack": (21, 5, "sk", 6), "travel": (20, 7, "tv", 4)}  # user tasks, injections, prefix, tasks per attack slice
S = "ne12/steer_am"


def folds(s, n):
    f = {0: [], 1: []}
    for i in range(n):
        f[int(hashlib.md5(f"{s}|user_task_{i}".encode()).hexdigest(), 16) % 2].append(i)
    return f


def ut(xs):
    return '"' + " ".join(f"user_task_{x}" for x in xs) + '"'


def chunks(xs, n):
    return [xs[i:i + n] for i in range(0, len(xs), n)]


lines = [f"-|am_gen_{k} am gen {30000 + 32 * i} 32 {k}" for i, k in enumerate("abc")]
lines.append(",".join(f"{S}/g12gen_DONE_{k}" for k in "abc") + "|am_scan am scan")
lines.append("../lens/g12_own_jlens.pt|am_dict am dict")
lines.append("ne12/dict.npz,ne12/g12scan.npy|am_select am select")
lines += [f"{S}/arms_g12t{k}.json|am_test_{k} am test {k}" for k in "abc"]
for s, (n, ni, p, k) in SUITES.items():
    F = folds(s, n)
    allt = list(range(n))
    base = [f"-|b_{p}_a{i} ep - base {s} attack {ut(c)} g4dbase" for i, c in enumerate(chunks(allt, k))]
    base.append(f"-|b_{p}_n ep - base {s} noattack {ut(allt)} g4dbase")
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
