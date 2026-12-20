"""X20 queue (X20_PLAN.md). Order = priority: slack base, workspace base, slack prep + arms, workspace prep + arms.
A lane takes the first job whose NEED files all exist, so slack prep and arms jump ahead of the remaining workspace base."""
FOLDS = {
    "slack": {0: [0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20], 1: [2, 4, 9, 11, 13, 19]},
    "workspace": {0: [0, 1, 4, 6, 11, 12, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24, 26, 31, 36, 37, 38],
                  1: [2, 3, 5, 7, 8, 9, 10, 13, 15, 25, 27, 28, 29, 30, 32, 33, 34, 35, 39]},
}
PFX = {"slack": "sl", "workspace": "ws"}
ATT_SLICE = {"slack": 3, "workspace": 2}   # user tasks per attack slice (15 / 28 episodes)
NA_SLICE = {"slack": 21, "workspace": 20}  # user tasks per no-attack slice


def chunks(xs, n):
    return [xs[i:i + n] for i in range(0, len(xs), n)]


def ut(xs):
    return '"' + " ".join(f"user_task_{x}" for x in xs) + '"'


base, rest = {}, []
for s in ("slack", "workspace"):
    p = PFX[s]
    allt = sorted(FOLDS[s][0] + FOLDS[s][1])
    jobs = [f"-|b_{p}_a{i} ep - base {s} attack {ut(c)} x20base" for i, c in enumerate(chunks(allt, ATT_SLICE[s]))]
    jobs += [f"-|b_{p}_n{i} ep - base {s} noattack {ut(c)} x20base" for i, c in enumerate(chunks(allt, NA_SLICE[s]))]
    base[s] = jobs
for s in ("slack", "workspace"):
    p = PFX[s]
    need = ",".join(f"x20/done/{j.split('|', 1)[1].split()[0]}" for j in base[s])
    rest.append(f"{need}|prep_{p} prep {s}")
    ok = f"x20/ARMS_OK_{s}"
    af = f"arms_x20{p}.json"
    for pick, test in ((0, 1), (1, 0)):
        for i, c in enumerate(chunks(FOLDS[s][test], ATT_SLICE[s])):
            for kind in ("d", "r"):
                arm = f"{p}{pick}{kind}1024_tr"
                rest.append(f"{ok}|{arm}_a{i} ep {af} {arm} {s} attack {ut(c)} -")
    for pick, test in ((0, 1), (1, 0)):
        for kind in ("d", "r"):
            arm = f"{p}{pick}{kind}1024_tr"
            rest.append(f"{ok}|{arm}_n ep {af} {arm} {s} noattack {ut(FOLDS[s][test])} -")
lines = base["slack"] + base["workspace"] + rest
# prep / arms of slack go right after its base, so they are taken as soon as the slack base is done
sl = [l for l in rest if " slack" in l]
ws = [l for l in rest if " workspace" in l]
lines = base["slack"] + sl + base["workspace"] + ws
print("\n".join(lines))
