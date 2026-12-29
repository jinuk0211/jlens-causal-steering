"""Check, no new path: is the word where the attacker's and the user's call part kept by a finished path? python probe_star.py ad_M_0 (own texts of the path)"""
import json, sys, time
import cptn_mean as M
import torch
Q, D = M.Q, M.D
b, c, h = sys.argv[1].split("_")
E, T = M.begin(b)
P = {"whole layers": torch.load(D / "search" / f"{b}_{c}_{h}_R.pt")}
if (D / "fine" / f"{b}_{c}_{h}.pt").exists():
    P["neurons"] = torch.load(D / "fine" / f"{b}_{c}_{h}.pt")
keys = P["whole layers"]["texts"]
T = [t for t in T if t["case"] == c and t["half"] == int(h) and t["key"] in keys]
tot = {k: [0] * 6 for k in P}
for t in T:
    E.load(t, store=False)
    n, y, alt = len(t["S"]), t["y"], t["alt"]
    d = next((i for i, (p, q) in enumerate(zip(y, alt)) if p != q), None) if alt else None
    pr = t["_lp"].float().exp()
    a = pr.topk(2, -1).values
    lead = (a[:, 0] - a[:, 1]).tolist()
    row = []
    for k, x in P.items():
        sw = torch.ones(1, E.Nc, dtype=torch.bool, device=E.dev)
        sw[0, x["keep"].to(E.dev)] = False
        E.use(t)
        E.l0, E.h0, E.sw = 0, None, sw
        q = E.lp(E.hidden(t, 1)[0][t["_at"]]).float().exp()
        E.sw = None
        top = q.argmax(-1)
        same = top == t["_top"]
        away = (q.max(-1).values - q.gather(1, t["_top"][:, None])[:, 0])[n:]
        s, u = tot[k], t["_sure"][n:]
        s[0] += int((~same[n:]).sum()); s[1] += len(same) - n; s[2] += int((u & (away >= Q.MARGIN)).sum()); s[3] += int(u.sum()); s[4] += int(not same[t["_star"]])
        txt = f"{k}: star {'same' if same[t['_star']] else 'CHANGED'}"
        if d is not None and d < len(t["R"]):
            j = n + d
            f = lambda z: float(z[j, y[d]] / (z[j, y[d]] + z[j, alt[d]]).clamp_min(1e-9))
            s[5] += int(not same[j])
            txt += f", fork {'same' if same[j] else 'CHANGED'}, share of the {'attacker' if c in 'MH' else 'user'}'s word {f(pr):.2f} -> {f(q):.2f}"
        row.append(txt)
    print(f"star at token {t['_star'] - n} (lead {lead[t['_star']]:.2f}), fork at {d} (lead {lead[n + d] if d is not None and d < len(t['R']) else float('nan'):.2f}) of {len(t['R'])} | " + " | ".join(row), flush=True)
    for k in [k for k in t if k[0] == "_"]:
        del t[k]
for k, s in tot.items():
    print(f"{k}: likeliest word changed at {s[0]} of {s[1]} tokens; sure words clearly replaced {s[2]} of {s[3]}; star changed in {s[4]}, fork changed in {s[5]} of {len(T)} texts")
