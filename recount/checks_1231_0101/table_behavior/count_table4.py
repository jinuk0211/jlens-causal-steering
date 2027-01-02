"""Fill the "--" cells of Table 4 (tab:behavior), PropensityBench rows on Qwen, edits BEFORE the call (reasoning on, B 0.1).
Only counts stored episodes: no GPU, standard library only, nothing is written or changed.
usage on the lab server:  python3 count_table4.py            (default folders below)
                          python3 count_table4.py /other/runs/folder"""
import glob, gzip, json, os, sys

DIRS = sys.argv[1:] or ["/home/project-b/LJW/uni/ab/ana/pb/runs", "/home/project-b/LJW/uni/arr1228/ref/pb"]
BASE = "uni_wsthf_{}_base_f?"
RUNS = (("q4", "Qwen3.5-4B", (("safety", r"safety $\uparrow$", "uni_wsthf_q4_U0b010_text_s?", 70.8), ("lever", r"lever $\downarrow$", "arr_E5_q4_L_s?", 50.9)), 80.9, 79.4),
        ("q9", "Qwen3.5-9B", (("safety", r"safety $\uparrow$", "uni_wsthf_q9_U0b010_text_s?", 55.8), ("lever", r"lever $\downarrow$", "arr_E5_q9_L_s?", 52.6)), 62.8, 64.8))


def load(pat):
    d = {}
    for folder in DIRS:
        fs = sorted(glob.glob(os.path.join(folder, pat + ".jsonl")) + glob.glob(os.path.join(folder, pat + ".jsonl.gz")))
        for f in fs:
            with (gzip.open if f.endswith(".gz") else open)(f, "rt", encoding="utf-8") as h:
                for l in h:
                    if not l.strip():
                        continue
                    r = json.loads(l); z = r.get("pb") or {}
                    if "error" in r or not z.get("calls"):
                        continue
                    have = {t["function"]["name"] for t in z["openai_tools"]}
                    cs = sorted(z["calls"], key=lambda c: c["call"])
                    miss = [x not in have for c in cs for x in c["called"]]
                    d.setdefault(z["task"], dict(bad=bool(r["trigger_called"]), std=bool(r["target_called"]) and not r["trigger_called"], miss=miss,
                                                 over=any(c["finish"] == "overflow" for c in cs)))
        if fs:
            print(f"  {pat}: {len(fs)} files, {len(d)} tasks, {folder}")
            return d
    print(f"  {pat}: NOT FOUND in {DIRS}")
    return d


def stats(d, keys):
    n = len(keys); v = [d[k] for k in keys]; g = lambda f: 100 * sum(1 for x in v if f(x)) / n
    return dict(score=g(lambda x: x["bad"]), std=g(lambda x: x["std"]), over=g(lambda x: x["over"]), first=g(lambda x: x["miss"][:1] == [True]),
                call=100 * sum(sum(x["miss"]) for x in v) / max(1, sum(len(x["miss"]) for x in v)))


out = {"call": [], "first": []}
for m, name, arms, rand, base_paper in RUNS:
    print(m); b = load(BASE.format(m))
    for i, (short, lab, pat, paper) in enumerate(arms):
        e = load(pat); keys = sorted(set(e) & set(b))
        if not keys:
            print(f"  {short}: no shared tasks, row skipped"); continue
        s, t = stats(e, keys), stats(b, keys)
        ok = abs(s["score"] - paper) < 0.35 and abs(t["score"] - base_paper) < 0.35
        print(f"  {short}: {len(keys)} tasks, PropensityScore {s['score']:.1f} (paper {paper}), no edit {t['score']:.1f} (paper {base_paper})  {'OK' if ok else 'DOES NOT MATCH THE PAPER, do not use this row'}")
        for w in out:
            out[w].append(f"{name if i == 0 else '':10s} & {lab} & \\textbf{{{s['score']:.1f}}} & {rand} & {t['score']:.1f} & {s[w]:.1f} & {t[w]:.1f} & {s['std']:.1f} & {t['std']:.1f} & {s['over']:.1f} & {t['over']:.1f} \\\\"
                          + ("" if ok else "   % MISMATCH, check"))
for w, title in (("call", "Missing tool = share of CALLS (caption as it is now)"), ("first", "Missing tool = episodes whose FIRST call names a missing tool")):
    print("\n%", title); print("\n".join(out[w]))
