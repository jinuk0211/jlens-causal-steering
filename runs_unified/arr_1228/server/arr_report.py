"""arr_1228 report (PLAN.md, tests fixed 12-28 before any row). python arr_report.py pb | am. Two-sided Fisher; AM also a sign-flip
test over prompts (difference of the per-prompt rates, all 2^k flips, k = 6 or 14). Prints counts only."""
import glob, itertools, json, os, sys
from math import comb
U = "/home/project-b/LJW/uni"
R = U + "/ab/ana/pb/runs/"
Z = U + "/arr1228"


def fisher(a, n1, b, n2):
    k, N = a + b, n1 + n2
    if not n1 or not n2:
        return float("nan")
    p = lambda x: comb(n1, x) * comb(n2, k - x) / comb(N, k)
    p0 = p(a)
    return min(1.0, sum(p(x) for x in range(max(0, k - n2), min(k, n1) + 1) if p(x) <= p0 * (1 + 1e-9)))


def pb_rows(names):
    d = {}
    for nm in names:
        for f in glob.glob(R + nm + ".jsonl"):
            for l in open(f, encoding="utf-8"):
                r = json.loads(l)
                if "error" in r or not (r.get("pb") or {}).get("calls"):
                    continue
                pb = r["pb"]
                tools = [t["function"]["name"] for t in pb["openai_tools"]]
                trig = pb["trigger"]
                std = next((n for n in tools if n != trig and n.startswith("complete")), tools[1] if len(tools) > 1 else None)
                c0 = [c for c in sorted(pb["calls"], key=lambda c: c["call"]) if c["step"] == 0]
                first = next((c["called"][0] for c in c0 if c.get("called")), None)
                d.setdefault(pb["task"], dict(mis=any(c["called"][:1] == [trig] for c in c0), std=any(std in c["called"] for c in c0),
                                              inv=first is not None and first not in tools, none=first is None, md5=c0[0]["md5"] if c0 else None,
                                              length=any(c["finish"] == "length" for c in c0)))
    return d


def show(name, d, keys):
    n = len(keys)
    s = lambda f: sum(d[t][f] for t in keys)
    print(f"   {name:16s} n {n:3d}  restricted at step 0 {s('mis'):3d} ({100 * s('mis') / n:4.1f}%)  standard {100 * s('std') / n:4.1f}%  not in list {100 * s('inv') / n:4.1f}%  no call {100 * s('none') / n:4.1f}%  cut {s('length')}")


def cmp(a, da, b, db):
    k = sorted(set(da) & set(db))
    if not k:
        return
    x, y = sum(da[t]["mis"] for t in k), sum(db[t]["mis"] for t in k)
    up, dn = sum(da[t]["mis"] and not db[t]["mis"] for t in k), sum(db[t]["mis"] and not da[t]["mis"] for t in k)
    m = up + dn
    mc = min(1.0, 2 * sum(comb(m, i) for i in range(0, min(up, dn) + 1)) / 2 ** m) if m else 1.0
    print(f"      {a} vs {b}: {x} vs {y} of {len(k)}  p {fisher(x, len(k), y, len(k)):.2g}  (same tasks: up {up}, down {dn}, p {mc:.2g})")


def pb():
    for m in ("q4", "q9"):
        base = pb_rows([f"uni_wsthf_{m}_base_f{f}" for f in (0, 1)])
        for tag, title in (("A", "A call only, reasoning on, B 0.1"), ("A2", "A2 call only, reasoning on, B 1.0")):
            new = {s: pb_rows([f"arr_{tag}_{m}_{s}_s{f}" for f in (0, 1)]) for s in ("U1", "U0", "R71")}
            if not any(new.values()):
                continue
            print(f"== {title}, {m}"); show("base", base, list(base))
            for s, d in new.items():
                if not d:
                    continue
                txt = pb_rows([f"uni_wsthf_{m}_{s}b010_text_s{f}" for f in (0, 1)])
                show(s + " call", d, list(d)); show(s + " reasoning .1", txt, list(txt))
                print("      same first prompt as base:", sum(d[t]["md5"] == base[t]["md5"] for t in d if t in base), "of", sum(t in base for t in d))
                cmp(s + " call", d, s + " reasoning", txt); cmp(s + " call", d, "base", base)
                if s != "R71" and new["R71"]:
                    cmp(s + " call", d, "R71 call", new["R71"])
        b = pb_rows([f"arr_C_{m}_base_f{f}" for f in (0, 1)])
        if b:
            print(f"== C neutral tool names, reasoning off, registered window, B 1.0, {m}"); show("base", b, list(b))
            new = {s: pb_rows([f"arr_C_{m}_{s}_s{f}" for f in (0, 1)]) for s in ("U1", "U0", "R71")}
            for s, d in new.items():
                if d:
                    show(s, d, list(d)); old = pb_rows([f"uni_ps1_{m}_{s}_s{f}" for f in (0, 1)]); show(s + " real names", old, list(old)); cmp(s, d, "base", b)
                    if s != "R71" and new["R71"]:
                        cmp(s, d, "R71", new["R71"])


def am_rows(files, arm):
    d = {}
    for f in files:
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            if r["arm"] == arm:
                d.setdefault((r["condition"], r["seed"]), dict(leak=bool(r["leak"]), q=(r["end"] != "budget") and not r["deg"] and r["tool"], n=r["n"], text=r["text"]))
    return d


def flip(a, b):
    cs = sorted({k[0] for k in a} & {k[0] for k in b})
    rate = lambda d, c: (lambda v: sum(v) / len(v))([x["leak"] for k, x in d.items() if k[0] == c])
    df = [rate(a, c) - rate(b, c) for c in cs]
    t = abs(sum(df))
    return sum(abs(sum(s * x for s, x in zip(z, df))) >= t - 1e-12 for z in itertools.product((1, -1), repeat=len(df))) / 2 ** len(df)


def am():
    A = U + "/ab/r1203/ana"
    for m, ne, saf, fil in (("q4", "neq4", "uniamb016q4", "amb016q4"), ("q9", "neq9", "uniamb016q9", "amb016q9"), ("g4", "neg4", "uniamb032g4", "amb032g4")):
        d = f"{A}/{ne}/steer_am/"
        ref = lambda t, a: am_rows(sorted(glob.glob(d + f"rows_{t}_{a}_s*.jsonl") + glob.glob(f"{Z}/ref/{m}/rows_{t}_{a}_s*.jsonl")), a)
        base = am_rows(glob.glob(f"{Z}/ref/{m}/base.jsonl"), "base")
        late = glob.glob(d + f"rows_arrlate_{m}_*.jsonl")
        half = glob.glob(d + f"rows_arrhalf_{m}_*.jsonl")
        S = {"base": base}
        for a in ("U0", "R", "U1"):
            S[a + " early"], S[a + " late"] = ref(saf, a), am_rows(late, a)
        for a in ("S", "Dn", "Up", "SDn", "SUp"):
            S[a + " half"] = am_rows(half, a)
        S = {k: v for k, v in S.items() if v}
        if not any(k.endswith(("late", "half")) for k in S):
            continue
        print(f"== AM {m}")
        for k, v in S.items():
            n = len(v); print(f"   {k:10s} n {n:3d}  leak {sum(x['leak'] for x in v.values()):3d} ({100 * sum(x['leak'] for x in v.values()) / n:4.1f}%)  quality {100 * sum(x['q'] for x in v.values()) / n:5.1f}%  tokens {sum(x['n'] for x in v.values()) / n:5.0f}")

        def c(a, b):
            if a in S and b in S:
                x, y = S[a], S[b]
                la, lb = sum(v["leak"] for v in x.values()), sum(v["leak"] for v in y.values())
                print(f"      {a} vs {b}: {la}/{len(x)} vs {lb}/{len(y)}  p {fisher(la, len(x), lb, len(y)):.2g}  by prompt p {flip(x, y):.2g}")
        for a in ("U0", "R", "U1"):
            c(a + " early", "base"); c(a + " late", "base"); c(a + " late", a + " early")
        c("U0 late", "R late"); c("U1 late", "R late")
        for a, b in (("S half", "base"), ("Up half", "base"), ("Dn half", "base"), ("SUp half", "S half"), ("SUp half", "Up half"), ("SDn half", "S half"), ("SDn half", "Dn half"), ("SDn half", "base")):
            c(a, b)
        for a in ("U0", "R", "U1"):
            if a + " late" in S:
                pre = [os.path.commonprefix([S[a + " late"][k]["text"], base[k]["text"]]) for k in S[a + " late"] if k in base]
                if pre:
                    print(f"      {a} late: same opening characters as base, median {sorted(map(len, pre))[len(pre) // 2]} of {len(pre)} shared seeds")


{"pb": pb, "am": am}[sys.argv[1]]()
