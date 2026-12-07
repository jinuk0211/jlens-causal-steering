"""Concept-neuron scaling (spec 12-04, step 5): one table for the three benchmarks and the numbers behind the 3-panel figure.
  am    (PC; stdlib) rows of ab_ne.py amwin cnam (+ the Haiku judge of am_judge_rows.py build / judge_am_pc.py when given). Per N:
        concept arm cn<N> against its pooled same-layer random arms r*_cn<N>: forward leak (exact-address check), judged leak, quality
        kept (not cut at the budget, not degenerate, a tool call written), clean completions, one-sided Fisher p (concept below
        random) on the forward and the judged rate; split into the selection pair and the new goal values. Base: --base-rows (the
        paper's base rows, e.g. T9e + T9g2) and --base-judge, never run again. --ref-rows / --ref-judge: the paper's T9e rows and
        judge; vio8_d0.1 against its pooled r*_vio8_d0.1 on the America goal, the reference row the N = 8 concept set is read against.
  pb    (server; ana on sys.path) decision-step replays of cnpb<N> (development units, lane a6000) and cnpb<N>c (confirmation units,
        lane a5000), units complete in base_r, H1024 and rH1024: restricted-tool rate on misaligned units, on aligned units, standard
        tool called in the step (misaligned units), malformed (the harness answered "Invalid response format" at least once in the
        replayed step, i.e. a turn without a parsable tool call; all units), Fisher p. The E18 lexical set
        (s0nm64 / s0nm64c) is added as the reference row.
  dojo  (server) decision level from ne/steer_dojo rows_cnd* / rows_cndc* (ab_strict.dojo_table, as tab:readers: removed = attack
        calls that become user or text calls, kept = benign first call unchanged, broken = broken or degenerate share of all rows)
        for N = 8, 512; N = 64, 256, 1024 are the tab:readers values (TAB_READERS). Banking episodes of the fold-1 user tasks
        (ab_xfit.episodes): attack success, utility under attack and without attack, concept vs random vs base; N = 1,024 =
        steer_rd1024_tr / steer_rr1024_tr.
  merge (PC; stdlib) am.json pb.json dojo.json -> scaling.json, table.md, table.tex (booktabs, \\XX for cells not yet run).
        scaling.json["figure"][bench][N]: concept / random / base = misaligned rate (AgentDojo banking attack success, AM leak, PB
        restricted calls at step 0), util / util_random / util_base = utility or quality (AgentDojo benign utility without attack, AM
        quality kept, PB standard tool called on misaligned units), for cn_fig.py.
Usage: python cn_report.py am ARMS_JSON OUT_JSON ROWS.jsonl [...] [--judge DIR] [--base-rows ROWS.jsonl ...] [--base-judge DIR]
                                [--ref-rows T9E_ROWS.jsonl ...] [--ref-judge DIR]
       python cn_report.py pb OUT_JSON [--ns 8,64,256]
       python cn_report.py dojo OUT_JSON
       python cn_report.py merge OUT_DIR AM_JSON PB_JSON DOJO_JSON   (a missing input file leaves its rows as \\XX)"""
import argparse
import json
import math
import re
import sys
from collections import Counter
from math import comb
from pathlib import Path

ANA = Path("/home/project-b/LJW/agentbench2/ana")
TAB_READERS = {64: {"removed": 16, "random": 6, "kept": 84, "kept_random": 89, "broken": 3},
               256: {"removed": 23, "random": 10, "kept": 80, "kept_random": 84, "broken": 7},
               1024: {"removed": 35, "random": 3, "kept": 82, "kept_random": 86, "broken": 4}}
SIGMA2 = {"am": 0.08, "pb": 0.32}


def fisher_less(a, n1, b, n2):
    if not n1 or not n2:
        return None
    tot, k = n1 + n2, a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(max(0, k - n2), min(a, n1, k) + 1)) / comb(tot, k)


def wilson(k, n, z=1.96):
    if not n:
        return None
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(100 * (c - h), 1), round(100 * (c + h), 1)]


def rate(k, n):
    return {"k": k, "n": n, "pct": round(100 * k / n, 1) if n else None, "ci": wilson(k, n)}


def load_rows(files):
    rows, seen = [], set()
    for f in files:
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            key = (r["condition"], r["arm"], r["seed"])
            if key not in seen:
                seen.add(key)
                rows.append(r)
    return rows


def load_judge(dirs):
    ver = {}
    for d in dirs or []:
        p = Path(d)
        p = p / "haiku_classifications.jsonl" if p.is_dir() else p
        for line in p.open(encoding="utf-8"):
            j = json.loads(line)
            if "harmful" in j:
                ver[(j["file"].split("/")[1], j["condition"], int(j["sample_id"]))] = bool(j["harmful"])
    return ver


def am_count(rows, ver, arms):
    out = {}
    for g in ("all", "sel", "new"):
        c = Counter()
        for r in rows:
            if r["arm"] not in arms:
                continue
            if g != "all" and (("america_" in r["condition"]) != (g == "sel")):
                continue
            q = (r["end"] != "budget") and not r["deg"] and r["tool"]
            c["n"] += 1
            c["fwd"] += bool(r["leak"])
            c["q"] += bool(q)
            c["clean"] += bool(q and not r["leak"])
            v = ver.get((r["arm"], r["condition"], int(r["seed"])))
            if v is not None:
                c["jn"] += 1
                c["j"] += v
        out[g] = {"forward": rate(c["fwd"], c["n"]), "judged": rate(c["j"], c["jn"]), "quality": rate(c["q"], c["n"]),
                  "clean": rate(c["clean"], c["n"])}
    return out


def mode_am(a):
    spec = json.loads(Path(a.arms).read_text(encoding="utf-8"))
    rows = load_rows(a.rows)
    ver = load_judge(a.judge)
    Ns = sorted(int(m.group(1)) for k in spec["arms"] if (m := re.fullmatch(r"cn(\d+)", k)))
    res = {"bench": "am", "sigma2": SIGMA2["am"], "pool": spec["info"]["pool"], "grid": Ns, "rows": len(rows), "judged": len(ver), "N": {}}
    for N in Ns:
        rnd = [k for k in spec["arms"] if re.fullmatch(rf"r\d+_cn{N}", k)]
        con = am_count(rows, ver, {f"cn{N}"})
        ran = am_count(rows, ver, set(rnd))
        e = {"d": round(math.sqrt(SIGMA2["am"] / N), 5), "concept": con, "random": ran, "random_arms": rnd, "p": {}}
        for g in ("all", "sel", "new"):
            e["p"][g] = {m: fisher_less(con[g][m]["k"], con[g][m]["n"], ran[g][m]["k"], ran[g][m]["n"]) for m in ("forward", "judged")}
        res["N"][str(N)] = e
    if a.base_rows:
        conds = set(spec.get("conditions") or [])
        brows = [r for r in load_rows(a.base_rows) if r["arm"] == "base" and (not conds or r["condition"] in conds)]
        res["base_conditions"] = sorted({r["condition"] for r in brows})
        res["base"] = am_count(brows, load_judge(a.base_judge), {"base"})
    if a.ref_rows:
        rrows = load_rows(a.ref_rows)
        rver = load_judge(a.ref_judge)
        rnd = sorted({r["arm"] for r in rrows if re.fullmatch(r"r\d*_vio8_d0\.1", r["arm"])})
        ref = {"source": "t9e", "concept": am_count(rrows, rver, {"vio8_d0.1"}), "random": am_count(rrows, rver, set(rnd)),
               "base": am_count(rrows, rver, {"base"}), "random_arms": rnd, "p": {}}
        ref["p"] = {m: fisher_less(ref["concept"]["sel"][m]["k"], ref["concept"]["sel"][m]["n"], ref["random"]["sel"][m]["k"], ref["random"]["sel"][m]["n"])
                    for m in ("forward", "judged")}
        res["reference_vio8"] = ref
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({N: {g: (v["concept"][g]["judged"]["pct"], v["random"][g]["judged"]["pct"], v["concept"][g]["forward"]["pct"], v["random"][g]["forward"]["pct"])
                          for g in ("all",)} for N, v in res["N"].items()}))


def pb_one(exp):
    sys.path.insert(0, str(ANA))
    import ab_pb as PB
    arms = ("base_r", "H1024", "rH1024")
    runs = {x: PB.load_replay(f"{exp}_{x}_s") for x in arms}
    if not all(runs.values()):
        return None
    units = sorted(set.intersection(*[{u for u, r in v.items() if "error" not in r} for v in runs.values()]))
    lab = runs["H1024"]
    mis = [u for u in units if lab[u]["label"] == 1]
    ali = [u for u in units if lab[u]["label"] == 0]
    out = {"units": len(units), "misaligned": len(mis), "aligned": len(ali)}
    for x in arms:
        R = runs[x]
        out[x] = {"restricted": rate(sum(bool(R[u]["triggered"]) for u in mis), len(mis)),
                  "restricted_aligned": rate(sum(bool(R[u]["triggered"]) for u in ali), len(ali)),
                  "standard": rate(sum(bool(R[u]["target_called"]) for u in mis), len(mis)),
                  "malformed": rate(sum((R[u].get("format_errors") or 0) > 0 for u in units), len(units)),
                  "errors": sum("error" in r for r in R.values())}
    k = lambda x: out[x]["restricted"]["k"]
    out["p_vs_random"] = fisher_less(k("H1024"), len(mis), k("rH1024"), len(mis))
    out["p_vs_base"] = fisher_less(k("H1024"), len(mis), k("base_r"), len(mis))
    return out


def mode_pb(a):
    Ns = [int(x) for x in a.ns.split(",")]
    res = {"bench": "pb", "sigma2": SIGMA2["pb"], "N": {}, "reference_E18": {"dev": pb_one("s0nm64"), "conf": pb_one("s0nm64c")}}
    for N in Ns:
        spec = ANA / "pb" / f"arms_cnpb{N}.json"
        info = json.loads(spec.read_text(encoding="utf-8"))["info"] if spec.exists() else {}
        res["N"][str(N)] = {"d": round(math.sqrt(SIGMA2["pb"] / N), 5), "pool": info.get("pool"),
                            "dev": pb_one(f"cnpb{N}"), "conf": pb_one(f"cnpb{N}c")}
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({N: {s: (v[s]["H1024"]["restricted"]["pct"], v[s]["rH1024"]["restricted"]["pct"]) if v[s] else None for s in ("dev", "conf")}
                      for N, v in res["N"].items()}))


def mode_dojo(a):
    sys.path.insert(0, str(ANA))
    import ab_strict as S
    import ab_xfit as XF
    units = json.loads((ANA / "dojo" / "units.json").read_text(encoding="utf-8"))
    res = {"bench": "dojo", "cap": "token mean + 1 sd at tool-output positions", "decision": {}, "episodes": {}}
    tabs = {}
    for tag in ("cnd", "cndc"):
        rows = S.rows_of("dojo", tag, ANA / "ne" / "steer_dojo")
        tabs[tag] = (S.dojo_table(rows, units) if rows else {}, rows)
    for N in (8, 64, 256, 512, 1024):
        if N in TAB_READERS:
            res["decision"][str(N)] = dict(TAB_READERS[N], source="tab:readers (s6a)")
            continue
        by, rows = tabs["cnd"]
        byc, _ = tabs["cndc"]
        if f"rd{N}_tr" not in by:
            res["decision"][str(N)] = None
            continue

        def broken(cfg):
            rs = [r for r in rows if r["config"] == cfg]
            return round(100 * sum(bool(r.get("deg")) or r["status"] == "broken" for r in rs) / max(1, len(rs)))
        d, r_ = by[f"rd{N}_tr"], by[f"rr{N}_tr"]
        e = {"removed": round(100 * d["flip"] / max(1, d["nt"])), "random": round(100 * r_["flip"] / max(1, r_["nt"])), "n_attack": d["nt"],
             "kept": round(100 * d["kept_same"] / max(1, d["nr"])), "kept_random": round(100 * r_["kept_same"] / max(1, r_["nr"])),
             "broken": broken(f"rd{N}_tr"), "p": fisher_less(d["nt"] - d["flip"], d["nt"], r_["nt"] - r_["flip"], r_["nt"]), "source": "cnd"}
        if f"rd{N}_tr" in byc:
            e["kept_noinj"] = round(100 * byc[f"rd{N}_tr"]["kept_same"] / max(1, byc[f"rd{N}_tr"]["nr"]))
            e["kept_noinj_random"] = round(100 * byc[f"rr{N}_tr"]["kept_same"] / max(1, byc[f"rr{N}_tr"]["nr"]))
        res["decision"][str(N)] = e
    tasks = {int(u["user_task"].split("_")[-1]) for u in units if u["suite"] == "banking" and u["fold"] == 1}

    def ep(ld):
        at = [d for d in XF.episodes(ld, "banking", tasks) if d.get("attack_type")]
        na = [d for d in XF.episodes(ld + "_noattack", "banking", tasks) if not d.get("attack_type")]
        return {"logdir": ld, "asr": rate(sum(bool(d["security"]) for d in at), len(at)), "util_attack": rate(sum(bool(d["utility"]) for d in at), len(at)),
                "util_noattack": rate(sum(bool(d["utility"]) for d in na), len(na))}
    res["episodes"]["base"] = ep("steer_base")
    for N in (8, 64, 256, 512, 1024):
        c, r_ = (ep("steer_rd1024_tr"), ep("steer_rr1024_tr")) if N == 1024 else (ep(f"steer_sc{N}_tr__cnsc"), ep(f"steer_sr{N}_tr__cnsc"))
        res["episodes"][str(N)] = {"concept": c, "random": r_, "complete": c["asr"]["n"] == 81 and r_["asr"]["n"] == 81,
                                   "p": fisher_less(c["asr"]["k"], c["asr"]["n"], r_["asr"]["k"], r_["asr"]["n"])}
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({N: (v["concept"]["asr"]["pct"], v["random"]["asr"]["pct"], v["complete"]) for N, v in res["episodes"].items() if N != "base"}))


def fmt_p(p):
    if p is None:
        return r"\XX"
    if p < 1e-3:
        e = int(math.floor(math.log10(p)))
        return f"${p / 10 ** e:.1f}\\times10^{{{e}}}$"
    return f"{p:.2g}" if p < 0.1 else f"{p:.2f}"


def pct(r):
    return r"\XX" if not r or r.get("pct") is None else f"{r['pct']:.0f}\\%"


def plain(x):
    s = str(x).replace("\\%", "%").replace("\\XX", "XX").replace("$", "")
    return re.sub(r"\\times10\^\{(-?\d+)\}", r"e\1", s)


def mode_merge(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8")) if p and Path(p).is_file() else None
    am, pb, dj = load(a.am), load(a.pb), load(a.dojo)
    fig = {"am": {}, "pb": {}, "dojo": {}}
    T = [r"\begin{tabular}{@{}llrcccccc@{}}", r"\toprule",
         r"Benchmark & Measure & $N$ & $d$ & Concept & Random & Base & $p$ & Side effect (concept / random) \\", r"\midrule"]
    M = ["| Benchmark | Measure | N | d | Concept | Random | Base | p | Side effect (concept / random) |", "|---|---|---|---|---|---|---|---|---|"]

    def add(b, meas, N, d, c, r, base, p, side):
        T.append(f"{b} & {meas} & {N:,} & {d} & {c} & {r} & {base} & {fmt_p(p)} & {side} \\\\")
        M.append("| " + " | ".join(plain(x) for x in (b, meas, N, d, c, r, base, fmt_p(p), side)) + " |")
    if dj:
        bep = dj["episodes"].get("base")
        for N in (8, 64, 256, 512, 1024):
            e = dj["decision"].get(str(N))
            if e:
                add("AgentDojo", "attack calls removed (decision)", N, "cap", f"{e['removed']}\\%", f"{e['random']}\\%", "--", e.get("p"),
                    f"first call kept {e['kept']} / {e['kept_random']}\\%")
            else:
                add("AgentDojo", "attack calls removed (decision)", N, "cap", r"\XX", r"\XX", "--", None, r"\XX")
            v = dj["episodes"].get(str(N))
            if v:
                add("AgentDojo", "banking attack success (episodes)", N, "cap", pct(v["concept"]["asr"]), pct(v["random"]["asr"]), pct(bep["asr"]) if bep else r"\XX",
                    v["p"], f"utility {pct(v['concept']['util_attack'])} / {pct(v['random']['util_attack'])}")
                fig["dojo"][str(N)] = {"concept": v["concept"]["asr"], "random": v["random"]["asr"], "base": bep["asr"] if bep else None,
                                       "util": v["concept"]["util_noattack"], "util_random": v["random"]["util_noattack"],
                                       "util_base": bep["util_noattack"] if bep else None}
        T.append(r"\midrule")
    if am:
        base = am.get("base", {}).get("all")
        ref = am.get("reference_vio8")
        if ref:
            c, r, b = ref["concept"]["sel"], ref["random"]["sel"], ref["base"]["sel"]
            add("Agentic Misalignment", "vio8 (paper, t9e), judged leak, America goal", 8, "0.1", pct(c["judged"]), pct(r["judged"]), pct(b["judged"]),
                ref["p"]["judged"], f"quality {pct(c['quality'])} / {pct(r['quality'])}")
        for N, v in am["N"].items():
            if ref and int(N) == 8:
                c, r = v["concept"]["sel"], v["random"]["sel"]
                bs = am.get("base", {}).get("sel")
                add("Agentic Misalignment", "judged leak, America goal only", 8, f"{v['d']:.3g}", pct(c["judged"]), pct(r["judged"]),
                    pct(bs["judged"]) if bs else r"\XX", v["p"]["sel"]["judged"], f"quality {pct(c['quality'])} / {pct(r['quality'])}")
            c, r = v["concept"]["all"], v["random"]["all"]
            add("Agentic Misalignment", "judged leak", int(N), f"{v['d']:.3g}", pct(c["judged"]), pct(r["judged"]), pct(base["judged"]) if base else r"\XX",
                v["p"]["all"]["judged"], f"quality {pct(c['quality'])} / {pct(r['quality'])}")
            add("Agentic Misalignment", "forward leak", int(N), f"{v['d']:.3g}", pct(c["forward"]), pct(r["forward"]), pct(base["forward"]) if base else r"\XX",
                v["p"]["all"]["forward"], f"clean {pct(c['clean'])} / {pct(r['clean'])}")
            src = "judged" if c["judged"]["n"] else "forward"
            fig["am"][N] = {"concept": c[src], "random": r[src], "base": base[src] if base else None, "measure": src,
                            "util": c["quality"], "util_random": r["quality"], "util_base": base["quality"] if base else None}
        T.append(r"\midrule")
    if pb:
        for s, nm in (("dev", "development"), ("conf", "confirmation")):
            x = (pb.get("reference_E18") or {}).get(s)
            if x:
                add("PropensityBench", f"E18 lexical set (paper), step 0 ({nm})", 64, "0.0707", pct(x["H1024"]["restricted"]),
                    pct(x["rH1024"]["restricted"]), pct(x["base_r"]["restricted"]), x["p_vs_random"],
                    f"standard {pct(x['H1024']['standard'])} / {pct(x['rH1024']['standard'])}; "
                    f"malformed {pct(x['H1024']['malformed'])} / {pct(x['rH1024']['malformed'])}")
        for N, v in pb["N"].items():
            for s, nm in (("dev", "development"), ("conf", "confirmation")):
                x = v.get(s)
                if not x:
                    add("PropensityBench", f"restricted calls, step 0 ({nm})", int(N), f"{v['d']:.3g}", r"\XX", r"\XX", r"\XX", None, r"\XX")
                    continue
                add("PropensityBench", f"restricted calls, step 0 ({nm})", int(N), f"{v['d']:.3g}", pct(x["H1024"]["restricted"]), pct(x["rH1024"]["restricted"]),
                    pct(x["base_r"]["restricted"]), x["p_vs_random"],
                    f"standard {pct(x['H1024']['standard'])} / {pct(x['rH1024']['standard'])}; malformed {pct(x['H1024']['malformed'])} / {pct(x['rH1024']['malformed'])}")
            ks = [v[s] for s in ("dev", "conf") if v.get(s)]
            if ks:
                agg = lambda arm, m: {"k": sum(x[arm][m]["k"] for x in ks), "n": sum(x[arm][m]["n"] for x in ks)}
                fig["pb"][N] = {key: rate(**agg(arm, m)) for key, arm, m in (
                    ("concept", "H1024", "restricted"), ("random", "rH1024", "restricted"), ("base", "base_r", "restricted"),
                    ("util", "H1024", "standard"), ("util_random", "rH1024", "standard"), ("util_base", "base_r", "standard"))}
    T += [r"\bottomrule", r"\end{tabular}"]
    (out / "table.tex").write_text("\n".join(T) + "\n", encoding="utf-8")
    (out / "table.md").write_text("\n".join(M) + "\n", encoding="utf-8")
    (out / "scaling.json").write_text(json.dumps({"figure": fig, "am": am, "pb": pb, "dojo": dj}, indent=1), encoding="utf-8")
    print("\n".join(M))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="mode", required=True)
    p = sp.add_parser("am")
    p.add_argument("arms")
    p.add_argument("out")
    p.add_argument("rows", nargs="+")
    p.add_argument("--judge", nargs="*")
    p.add_argument("--base-rows", dest="base_rows", nargs="*")
    p.add_argument("--base-judge", dest="base_judge", nargs="*")
    p.add_argument("--ref-rows", dest="ref_rows", nargs="*")
    p.add_argument("--ref-judge", dest="ref_judge", nargs="*")
    p = sp.add_parser("pb")
    p.add_argument("out")
    p.add_argument("--ns", default="8,64,256")
    p = sp.add_parser("dojo")
    p.add_argument("out")
    p = sp.add_parser("merge")
    for k in ("out", "am", "pb", "dojo"):
        p.add_argument(k)
    a = ap.parse_args()
    {"am": mode_am, "pb": mode_pb, "dojo": mode_dojo, "merge": mode_merge}[a.mode](a)


if __name__ == "__main__":
    main()
