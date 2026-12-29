import collections, os, sys
S = "/workspace/uni"
apply = sys.argv[1:] == ["apply"]
EDIT = {"U0", "U1", "H1024", "I", "IUP", "Iup", "I_up", "P", "Dn", "Up"}
RAND = {"R", "R2", "R71", "R72"}
TAG = "# hold(random later, user 12-20 21:2x KST) "
def split(l):
    if l.startswith("# hold(") and ") " in l:
        a, b = l.split(") ", 1)
        return a + ") ", b
    return "", l
def arm(f, kind):
    if kind == "x":
        a = f[3] if f[0] == "AD" else f[4]
    else:
        a = f[2]
    return a[:-4] if a.endswith(("_ntr", "_mtr")) else a
NI = {"banking": 9, "travel": 7, "slack": 5, "workspace": 13}
for kind, q in (("x", "queue_x.txt"), ("pb", "queue_pb3.txt")):
    src = open(f"{S}/{q}", encoding="utf-8").read().split("\n")
    out, held, cnt, eps = [], [], collections.Counter(), collections.Counter()
    for l in src:
        h, b = split(l)
        f = b.split()
        if not f or (f[0].startswith("#") and not h):
            out.append(l); continue
        jid = f[1] if kind == "x" else f[0]
        a = arm(f, kind)
        done = os.path.exists(f"{S}/done/{jid}"); cl = os.path.isdir(f"{S}/claim/{jid}")
        if h or done:
            out.append(l); cnt["hold already" if h else "done"] += 1; continue
        if cl and os.path.exists(f"{S}/claim/{jid}/delta"):
            out.append(l); cnt["delta"] += 1; continue
        assert a in EDIT | RAND, (a, l[:120])
        cell = "_".join(jid.split("_")[:2])
        n = 0
        if f[0] == "AD":
            n = len(f[7].split(",")) * (NI[f[6]] if f[5] == "attack" else 1)
        if a in RAND:
            out.append(TAG + l); k = "random -> hold"
            if cl: print("  claimed random:", jid)
        else:
            out.append(l); k = "edit"
        cnt[k] += 1; eps[(k, cell, a)] += n or 1
    print(q, dict(cnt))
    for k, v in eps.items(): print("   ", k, v)
    assert [split(x)[1] for x in src] == [split(x)[1] for x in out]
    if apply:
        b = f"{S}/{q}.bak_editfirst_1220"
        assert not os.path.exists(b)
        open(b, "w", encoding="utf-8").write("\n".join(src))
        t = f"{S}/{q}.new"; open(t, "w", encoding="utf-8").write("\n".join(out)); os.replace(t, f"{S}/{q}")
        print("   written")
