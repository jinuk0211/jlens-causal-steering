import json, sys
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2]))
print("keys equal", sorted(a) == sorted(b), sorted(set(a) ^ set(b)))
for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "window", "pick", "transfer", "arms"):
    print(k, "equal" if a.get(k) == b.get(k) else "DIFF")
mx = 0.0
for arm in b["sets"]:
    A, B = a["sets"][arm], b["sets"][arm]
    assert [(x[0], x[1], x[3]) for x in A] == [(x[0], x[1], x[3]) for x in B], arm
    mx = max(mx, max(abs(x[2] - y[2]) / abs(y[2]) for x, y in zip(A, B)))
print("sets: same neurons and sides; max rel value diff", mx)
print("parity err", a["info"]["uni"]["parity_max_rel_err"], b["info"]["uni"]["parity_max_rel_err"])
