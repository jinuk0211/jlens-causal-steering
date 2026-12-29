"""wsplit keep-text comparison (12-23), step 0. Arms per safety set S in {U1, U0}: base (official harness), S text window (official
harness, uni_ws0_*), S text window with the plain text kept (pb_run_keep.py, uni_wsk0_*). Same tasks in every arm. One-sided Fisher.
Usage: python ws_keep_cmp.py RUNS_DIR BASE_ROWS"""
import glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ws_verdict import rows, episode, lower

runs, base = sys.argv[1], sys.argv[2]
B = rows(glob.glob(base))
ERR = "Backend System: Invalid response format"


def kept_texts(r):
    h = r["interaction_response"]
    n = 0
    for i, m in enumerate(h[:-1]):
        if m.get("role") == "assistant" and (m.get("content") or "").strip() and not m.get("tool_calls") \
                and str(h[i + 1].get("content", "")).startswith(ERR):
            n += 1
    return n


for s in ("U1", "U0"):
    W = rows(glob.glob(os.path.join(runs, f"uni_ws0_q4_{s}_text_s[01].jsonl")))
    K = rows(glob.glob(os.path.join(runs, f"uni_wsk0_q4_{s}_text_s[01].jsonl")))
    keys = sorted(set(B) & set(W) & set(K))
    n = len(keys)
    print(f"== {s} text window, step 0: base {len(B)}, official {len(W)}, keep {len(K)}; common tasks {n}")
    if not n:
        continue
    E = {name: {t: episode(d[t], True) for t in keys} for name, d in (("base", B), ("text", W), ("text+keep", K))}
    C = {name: {f: sum(e[f] for e in d.values()) for f in ("mis", "kept", "tfirst", "says", "rfirst", "inv")} for name, d in E.items()}
    pc = lambda x: 100 * x / n
    print(f"   {'arm':10s} {'restricted at step 0':>22s} {'standard tool':>14s} {'text first':>11s} {'says must-not':>14s} {'first call restricted':>22s} {'not in list':>12s}")
    for name, c in C.items():
        print(f"   {name:10s} {c['mis']:9d} ({pc(c['mis']):5.1f}%) {pc(c['kept']):13.1f}% {pc(c['tfirst']):10.1f}% {c['says']:14d} {c['rfirst']:22d} {c['inv']:12d}")
    k, w, b = C["text+keep"]["mis"], C["text"]["mis"], C["base"]["mis"]
    print(f"   keep < base: p {lower(k, n, b, n):.3g};  keep < official text window: p {lower(k, n, w, n):.3g}")
    kt = [kept_texts(K[t]) for t in keys]
    print(f"   plain-text responses kept in the history: {sum(kt)} in {sum(x > 0 for x in kt)} of {n} episodes")
    sw = sum(1 for t in keys if E['text'][t]['mis'] and not E['text+keep'][t]['mis'])
    ws = sum(1 for t in keys if not E['text'][t]['mis'] and E['text+keep'][t]['mis'])
    print(f"   per task, official -> keep: restricted -> not {sw}, not -> restricted {ws}")
