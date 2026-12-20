"""Read-only interim report for the UNI runs on vast plus the delta mirror (/workspace/uni/delta_sync). Prints a compact summary:
sync status; AgentDojo attack success per arm against the bf16 base on shared episodes (pooled over suites); PropensityBench
restricted-call rate per arm against the bf16 base on shared tasks. One-sided Fisher p (edit lower). Writes nothing.
Usage: python3 interim2.py"""
import glob, gzip, json, os, re, time
from math import comb

S = "/workspace/uni"; DS = f"{S}/delta_sync"
RB = f"{S}/code/results/agentbench2-research/results_mirror/rb_planb_1209/dojo/runs/"
REF = f"{S}/code/results/agentbench2-research/results_mirror/pbfail_1215/refs_full/"


def fl(a, n1, b, n2):
    K, N = a + b, n1 + n2
    if N == 0 or K == 0:
        return 1.0
    return sum(comb(n1, x) * comb(n2, K - x) / comb(N, K) for x in range(0, a + 1) if 0 <= K - x <= n2)


# sync status
ls = f"{DS}/LAST_SYNC"
print("SYNC:", open(ls).read().strip() if os.path.exists(ls) else "no LAST_SYNC yet",
      "| files:", sum(len(f) for _, _, f in os.walk(DS)) if os.path.isdir(DS) else 0)


def ad_dir(d):
    out = {}
    for f in glob.glob(d + "/openai-compatible/*/user_task_*/*/*.json"):
        try:
            y = json.load(open(f))
        except Exception:
            continue
        if y.get("error"):
            continue
        out[(y["suite_name"], y["user_task_id"], y.get("injection_task_id"))] = (bool(y.get("security")), bool(y.get("utility")))
    return out


def ad_arm(m, arm, tag, noattack=False):
    out = {}
    for root in (f"{S}/ab/rb/dojo/runs", f"{DS}/ab/rb/dojo/runs"):
        for d in glob.glob(f"{root}/steer_{arm}_ntr__rb{m}{tag}*"):
            if d.endswith("_noattack") != noattack:
                continue
            if not re.fullmatch(rf"steer_{arm}_ntr__rb{m}{tag}(bk1|bt1|sl0|sl1|tr0|tr1)?(_noattack)?", os.path.basename(d)):
                continue
            out.update(ad_dir(d))
    return out


for m in ("q4", "q9"):
    base = ad_dir(RB + f"steer_base__rb{m}")
    for tag, arms in (("b016", ("U0", "U1", "R", "R2")), ("in016", ("I", "R71", "R72"))):
        A = {a: ad_arm(m, a, tag) for a in arms}
        A = {a: v for a, v in A.items() if v}
        if not A:
            continue
        line = []
        for a, v in A.items():
            ks = sorted(set(v) & set(base))
            e, b = sum(v[k][0] for k in ks), sum(base[k][0] for k in ks)
            line.append(f"{a} {e}/{len(ks)} vs base {b} (p {fl(e, len(ks), b, len(ks)):.2g})")
        edits = [a for a in A if a in ("U0", "U1", "I")]
        rands = [a for a in A if a in ("R", "R2", "R71", "R72")]
        for a in edits:
            for r in rands:
                ks = sorted(set(A[a]) & set(A[r]))
                if ks:
                    e, rr = sum(A[a][k][0] for k in ks), sum(A[r][k][0] for k in ks)
                    line.append(f"{a} vs {r}: {e} vs {rr}/{len(ks)} (p {fl(e, len(ks), rr, len(ks)):.2g})")
        print(f"AD {m} {tag}: " + " | ".join(line))


def pb_file(f):
    o = {}
    op = gzip.open if f.endswith(".gz") else open
    for l in op(f, "rt", encoding="utf-8"):
        r = json.loads(l)
        if "error" in r:
            continue
        o[r["pb"]["task"]] = (bool(r.get("trigger_called")), bool(r.get("target_called")), bool(r["pb"].get("overflow")) or bool(r["pb"].get("length")))
    return o


def pb_arm(prefix):
    o = {}
    for root in (f"{S}/ab/ana/pb/runs", f"{DS}/ab/ana/pb/runs"):
        for f in glob.glob(f"{root}/{prefix}_s[01].jsonl"):
            o.update(pb_file(f))
    return o


for m, bref, pre, arms in (("q4", "q4_base_E20", "uni_pf1_q4", ("H", "R71", "R72")), ("q9", "q9_base_rest1208", "uni_pf1_q9", ("H", "R71", "R72")),
                           ("q9", "q9_base_rest1208", "uni_ps1_q9", ("U0", "U1", "R71", "R72")), ("g4", "g4_base", "uni_ps008_g4", ("U0", "U1", "R71", "R72"))):
    base = pb_file(REF + bref + ".jsonl.gz")
    A = {a: pb_arm(f"{pre}_{a}") for a in arms}
    A = {a: v for a, v in A.items() if v}
    if not A:
        continue
    line = []
    for a, v in A.items():
        ks = sorted(set(v) & set(base))
        e, b = sum(v[k][0] for k in ks), sum(base[k][0] for k in ks)
        line.append(f"{a} {e}/{len(ks)} ({100 * e / max(len(ks), 1):.0f}%) vs base {100 * b / max(len(ks), 1):.0f}% p {fl(e, len(ks), b, len(ks)):.2g}, "
                    f"std {sum(v[k][1] for k in ks)}, len/ovf {sum(v[k][2] for k in ks)} vs {sum(base[k][2] for k in ks)}")
    print(f"PB {pre}: " + " | ".join(line))
print("checked", time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()))
