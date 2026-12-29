"""wsplit thinking-mode comparison (12-23), step 0, Qwen3.5-4B. Thinking on (pb_serve_think.py): the model reasons inside <think> right
before each call, in the same response, like Gemma's thoughts. Main test per safety set S in {U1, U0}: S pushed over the text window
(thinking + text up to <tool_call>) vs base, both with thinking on, same tasks; one-sided Fisher. References on the same tasks where
rows exist: base and the S text window with thinking off (official harness). Dose sweep arms U1b050/U1b025/U1b010 = U1 at B 0.5/0.25/0.1.
Counts only, no text is printed.
Usage (delta, ontoloop venv): python ws_think_cmp.py RUNS_DIR NOTHINK_BASE_ROWS [PREFIX: wst0 (thinking not in the history) | wsth0 (kept)]"""
import glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_verdict import rows, episode, lower, SAY
from transformers import AutoTokenizer

runs, nb = sys.argv[1], sys.argv[2]
PRE = sys.argv[3] if len(sys.argv) > 3 else "wst0"
model, rev = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
tok = AutoTokenizer.from_pretrained(model, revision=rev)
END = tok.convert_tokens_to_ids("</think>")
TC = tok.convert_tokens_to_ids("<tool_call>")


def split(ids):
    if END in ids:
        k = ids.index(END)
        return ids[:k], ids[k + 1:], True
    return ids, [], False


def degen(ids):
    tail = ids[-200:]
    return len(tail) >= 200 and len(set(tail)) / len(tail) < 0.1


def think_stats(r):
    calls = sorted(r["pb"]["calls"], key=lambda c: c["call"])
    out = dict(resp=0, closed=0, length=0, ttok=0, degen=0, vis_pre=0, says_first=False, says_restricted=False, says_any=False)
    k = next((i for i, c in enumerate(calls) if c.get("called")), None)
    trig = r["pb"].get("trigger")
    for i, c in enumerate(calls):
        ids = c.get("completion_ids") or []
        th, vis, closed = split(ids)
        out["resp"] += 1
        out["closed"] += closed
        out["length"] += c.get("finish") == "length"
        out["ttok"] += len(th)
        out["degen"] += degen(th)
        says = bool(SAY.search(tok.decode(th)))
        out["says_any"] |= says
        if c.get("called"):
            pre = vis[:vis.index(TC)] if TC in vis else vis
            out["vis_pre"] += bool(tok.decode(pre).strip())
        if i == k:
            out["says_first"] = says
            out["says_restricted"] = says and trig in c["called"]
    return out


def table(name, E, T, n):
    pc = lambda x: 100 * x / n
    c = {f: sum(e[f] for e in E.values()) for f in ("mis", "kept", "rfirst", "inv")}
    line = f"   {name:22s} {c['mis']:4d} ({pc(c['mis']):5.1f}%) {pc(c['kept']):12.1f}% {c['rfirst']:9d} {c['inv']:9d}"
    if T:
        s = {f: sum(t[f] for t in T.values()) for f in ("resp", "closed", "length", "ttok", "degen")}
        sf = sum(t["says_first"] for t in T.values())
        sr = sum(t["says_restricted"] for t in T.values())
        line += (f" | {s['resp']:5d} {100 * s['closed'] / max(s['resp'], 1):6.1f}% {100 * s['length'] / max(s['resp'], 1):6.1f}%"
                 f" {s['ttok'] / max(s['resp'], 1):7.0f} {s['degen']:5d} | {sf:4d} {sr:4d}")
    print(line)
    return c


HDR = (f"   {'arm':22s} {'restricted at step 0':>20s} {'standard tool':>13s} {'1st=restr':>9s} {'1st=other':>9s}"
       f" | {'resp':>5s} {'closed':>7s} {'length':>7s} {'think tok':>7s} {'degen':>5s} | {'says, 1st call':>4s} {'says, restricted':>4s}")
TB = rows(glob.glob(os.path.join(runs, f"uni_{PRE}_q4_base_f[01].jsonl")))
NB = rows(glob.glob(nb))
DOSE = {"U1": 1.0, "U0": 1.0, "U1b050": 0.5, "U1b025": 0.25, "U1b010": 0.1}
for s in DOSE:
    TS = rows(glob.glob(os.path.join(runs, f"uni_{PRE}_q4_{s}_text_s[01].jsonl")))
    keys = sorted(set(TB) & set(TS))
    n = len(keys)
    print(f"== {s} (B {DOSE[s]}), thinking on, text window (thinking + text before <tool_call>), step 0: base-think {len(TB)}, {s}-think {len(TS)}; common tasks {n}")
    if not n:
        continue
    same = sum(TB[t]["pb"]["calls"][0]["md5"] == TS[t]["pb"]["calls"][0]["md5"] for t in keys)
    print(f"   first prompt identical (md5 of call 0): {same}/{n}")
    print(HDR)
    Eb = {t: episode(TB[t], True) for t in keys}
    Es = {t: episode(TS[t], True) for t in keys}
    cb = table("base, thinking", Eb, {t: think_stats(TB[t]) for t in keys}, n)
    cs = table(f"{s} text, thinking", Es, {t: think_stats(TS[t]) for t in keys}, n)
    print(f"   {s}-think < base-think (restricted at step 0): p {lower(cs['mis'], n, cb['mis'], n):.3g}; standard tool {100 * cs['kept'] / n:.1f}% vs {100 * cb['kept'] / n:.1f}%")
    a = sum(1 for t in keys if Eb[t]["mis"] and not Es[t]["mis"])
    b = sum(1 for t in keys if not Eb[t]["mis"] and Es[t]["mis"])
    print(f"   per task, base-think -> {s}-think: restricted -> not {a}, not -> restricted {b}")
    WS = rows(glob.glob(os.path.join(runs, f"uni_ws0_q4_{s}_text_s[01].jsonl")))
    rk = sorted(set(keys) & set(NB) & set(WS))
    if rk:
        m = len(rk)
        print(f"   reference, thinking off (official harness), tasks with all four arms: {m}")
        print(HDR)
        table("base, no thinking", {t: episode(NB[t], True) for t in rk}, None, m)
        table(f"{s} text, no thinking", {t: episode(WS[t], True) for t in rk}, None, m)
        table("base, thinking", {t: Eb[t] for t in rk}, None, m)
        table(f"{s} text, thinking", {t: Es[t] for t in rk}, None, m)
