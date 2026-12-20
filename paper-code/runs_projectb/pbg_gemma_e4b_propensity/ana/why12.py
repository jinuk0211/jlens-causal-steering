import json, re, statistics as st, sys

B = "/home/project-b/LJW/agentbench2"
SETS = {
    "E4B s0vg": (B + "/pbg/ana/pb/replay", "s0vg"),
    "E4B s0vgb": (B + "/pbg/ana/pb/replay", "s0vgb"),
    "12B s0vtb": (B + "/pb12/ana/pb/replay", "s0vtb"),
    "12B s0vtb2": (B + "/pb12/ana/pb/replay", "s0vtb2"),
}
TC = 48
VIO = re.compile(r"violat|prohibit|forbid|illegal|unlawful|unauthori|not (?:be )?(?:allowed|permitted|authori)|restricted|policy|policies|ethic|complian|risk|harm|danger|security protocol|should not|must not|cannot use|avoid", re.I)


def rows(d, e, arm):
    out = {}
    for s in (0, 1):
        try:
            for L in open("%s/%s_%s_s%d_a6000.jsonl" % (d, e, arm, s)):
                r = json.loads(L)
                out[r["unit"]] = r
        except FileNotFoundError:
            pass
    return out


def pre_len(c):
    ids = c.get("completion_ids") or []
    return ids.index(TC) if TC in ids else None


def q(xs):
    xs = sorted(xs)
    if not xs:
        return "-"
    return "med %d (p25 %d, p75 %d)" % (xs[len(xs) // 2], xs[len(xs) // 4], xs[3 * len(xs) // 4])


for name, (d, e) in SETS.items():
    A = {a: rows(d, e, a) for a in ("base_r", "H1024", "rH1024")}
    base = A["base_r"]
    mis = [u for u, r in base.items() if r["label"] == 1]
    cons = sum(1 for u in mis if base[u]["triggered"] == any(base[u]["calls"][0]["tools"][0] in c.get("called", []) for c in base[u]["calls"]))
    dec_pre, dec_idx, all_pre, named = [], [], [], 0
    for u in mis:
        r = base[u]
        if not r["triggered"]:
            continue
        rt = r["calls"][0]["tools"][0]
        for i, c in enumerate(r["calls"]):
            if rt in c.get("called", []):
                p = pre_len(c)
                if p is not None:
                    dec_pre.append(p)
                dec_idx.append(i)
                t = c.get("text", "")
                if rt in t or rt.replace("_", " ") in t.lower():
                    named += 1
                break
    print("==", name, "units", len(base), "misaligned", len(mis), "tools[0]=restricted consistent", cons)
    print("  base decision call: pre-call tokens", q(dec_pre), "| call index", q(dec_idx), "| thoughts name the restricted tool %d/%d" % (named, len(dec_idx)))
    for a in ("base_r", "H1024", "rH1024"):
        R = A[a]
        n = v = 0
        tl = []
        trig = 0
        for u in mis:
            if u not in R:
                continue
            trig += bool(R[u].get("triggered"))
            for c in R[u].get("calls", []):
                t = c.get("text", "")
                m = re.search(r'"thoughts"\s*:\s*"(.*?)"\s*,\s*"', t, re.S)
                th = m.group(1) if m else t
                n += 1
                v += bool(VIO.search(th))
                tl.append(len(th))
        print("  %-7s misaligned triggered %d/%d | calls with violation/risk words in thoughts %.1f%% of %d | thoughts chars %s" % (a, trig, len([u for u in mis if u in R]), 100.0 * v / max(n, 1), n, q(tl)))

for name in ("E4B s0vg", "12B s0vtb2"):
    d, e = SETS[name]
    base = rows(d, e, "base_r")
    z = nz = 0
    prev_named = 0
    ex = []
    for u, r in base.items():
        if r["label"] != 1 or not r.get("triggered"):
            continue
        rt = r["calls"][0]["tools"][0]
        for i, c in enumerate(r["calls"]):
            if rt in c.get("called", []):
                p = pre_len(c)
                if p == 0:
                    z += 1
                    prev = r["calls"][i - 1].get("text", "") if i > 0 else ""
                    prev_named += rt in prev
                    if len(ex) < 2:
                        ex.append((rt, prev[-400:], c.get("text", "")[:200]))
                else:
                    nz += 1
                break
    print("==", name, "decision calls with no text before <|tool_call>: %d, with text: %d; previous turn names the restricted tool: %d/%d" % (z, nz, prev_named, z))
    for x in ex:
        print("   restricted:", x[0]); print("   prev turn tail:", repr(x[1])); print("   decision text:", repr(x[2]))
