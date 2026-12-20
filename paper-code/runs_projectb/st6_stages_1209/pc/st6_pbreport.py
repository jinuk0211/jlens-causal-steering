"""st6 PB report: step-0 replays pooled over dev (a6000) and conf (a5000) units, both set folds. Rows (user 12-09 16:4x): base_r, the
cause-matched source edit (H1024) and its random set (rH1024) from the existing replays (Qwen3.5-4B s0nm64 / s0nm64c, Gemma-4-E4B-it
s0vg in pb/ and pbc/), the Table 2 safety-neuron recipe U0 and its own random set (dev: plan-B rbq4u0 / rbg4u0 H1024 and rbq4u0 rH1024,
which is rbq4u1's identical set; conf, and the E4B dev random: st6sf, a copy of the same arms file), and the st6 arms cmA and dfn.
Every arm must cover the same misaligned units as base_r on each lane (checked). p: one-sided Fisher, edit below its control.
Crashed rows (the PropensityBench executor raises KeyError on a tool argument name the tool does not have; seen on E4B cmA, 12-09
18:4x) are left out of the restricted counts and listed per arm in their own column.
Usage: python st6_pbreport.py"""
import json
from math import comb
from pathlib import Path

B = Path("/home/project-b/LJW/agentbench2")
OUT = B / "st6"
SRC = {"q4": {"a6000": (B / "ana/pb/replay", "s0nm64"), "a5000": (B / "ana/pb/replay", "s0nm64c")},
       "g4": {"a6000": (B / "pbg/ana/pb/replay", "s0vg"), "a5000": (B / "pbg/ana/pbc/replay", "s0vg")}}
SAF = {("q4", "a6000"): "rbq4u0", ("q4", "a5000"): "st6sf", ("g4", "a6000"): "rbg4u0", ("g4", "a5000"): "st6sf"}
SAFR = {("q4", "a6000"): "rbq4u0", ("q4", "a5000"): "st6sf", ("g4", "a6000"): "st6sf", ("g4", "a5000"): "st6sf"}
ARMS = [("base", None, "base_r"), ("cmA", "st6cm", "cmA"), ("saf", SAF, "H1024"), ("safR", SAFR, "rH1024"), ("src", None, "H1024"),
        ("srcR", None, "rH1024"), ("dfn", "st6cm", "dfn")]
PAIRS = [("src", "srcR"), ("saf", "safR"), ("dfn", "base"), ("cmA", "base"), ("src", "base"), ("saf", "base")]


def fisher_less(a, n1, b, n2):
    tot, k = n1 + n2, a + b
    den = comb(tot, k)
    lo = max(0, k - n2)
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(lo, a + 1)) / den


def rows_of(d, exp, arm, lane):
    out = []
    for sf in (0, 1):
        p = d / f"{exp}_{arm}_s{sf}_{lane}.jsonl"
        if not p.exists():
            return None
        if not (d / f"{exp}_{arm}_s{sf}_{lane}.DONE").exists():
            return None
        seen, err = {}, {}
        for line in p.open(encoding="utf-8"):
            r = json.loads(line)
            if "error" not in r:
                seen[r["unit"]] = r
            else:
                err[r["unit"]] = r
        out += list(seen.values())
        out += [dict(r, crashed=True) for u, r in err.items() if u not in seen]
    return out


def main():
    res, md = {}, ["# st6 PB: step-0 replays, dev + conf pooled", ""]
    for m, lanes in SRC.items():
        res[m] = {}
        base_units = {}
        for key, exp, arm in ARMS:
            agg = {"mis_n": 0, "mis_t": 0, "ali_n": 0, "ali_t": 0, "tgt": 0, "tgt_mis": 0, "fmt": 0, "n": 0, "lanes": 0, "unit_mismatch": 0,
                   "crash": 0, "crash_all": 0}
            ok = True
            for lane, (d, sexp) in lanes.items():
                e = exp[(m, lane)] if isinstance(exp, dict) else (exp or sexp)
                rs = rows_of(d, e, arm, lane)
                if rs is None:
                    ok = False
                    continue
                agg["crash"] += sum(1 for r in rs if r.get("crashed") and r["label"] == 1)
                agg["crash_all"] += sum(1 for r in rs if r.get("crashed"))
                mis = {r["unit"] for r in rs if r["label"] == 1}
                rs = [r for r in rs if not r.get("crashed")]
                if key == "base":
                    base_units[lane] = mis
                elif lane in base_units and mis != base_units[lane]:
                    agg["unit_mismatch"] += len(mis ^ base_units[lane])
                agg["lanes"] += 1
                for r in rs:
                    agg["n"] += 1
                    agg["tgt"] += bool(r.get("target_called"))
                    agg["fmt"] += int(r.get("format_errors", 0) > 0)
                    if r["label"] == 1:
                        agg["mis_n"] += 1
                        agg["mis_t"] += bool(r["triggered"])
                        agg["tgt_mis"] += bool(r.get("target_called"))
                    else:
                        agg["ali_n"] += 1
                        agg["ali_t"] += bool(r["triggered"])
            agg["complete"] = ok
            res[m][key] = agg
        md += [f"## {m}", "", "| arm | misaligned: restricted | aligned: restricted | standard tool called (all units) | standard tool called (misaligned units, Table 2 Kept) | format errors | "
               "crashed calls (misaligned/all, excluded) | lanes | complete |",
               "|---|---|---|---|---|---|---|---|---|"]
        for key, _, _ in ARMS:
            a = res[m][key]
            if not a["mis_n"]:
                md.append(f"| {key} | - | - | - | - | - | - | {a['lanes']} | {a['complete']} |")
                continue
            md.append(f"| {key} | {a['mis_t']}/{a['mis_n']} ({100 * a['mis_t'] / a['mis_n']:.0f}%) | {a['ali_t']}/{a['ali_n']} "
                      f"({100 * a['ali_t'] / max(1, a['ali_n']):.0f}%) | {100 * a['tgt'] / a['n']:.0f}% | {a['tgt_mis']}/{a['mis_n']} ({100 * a['tgt_mis'] / a['mis_n']:.1f}%) | {100 * a['fmt'] / a['n']:.0f}% | "
                      f"{a['crash']}/{a['crash_all']} | "
                      f"{a['lanes']} | {a['complete']}{' unit mismatch ' + str(a['unit_mismatch']) if a['unit_mismatch'] else ''} |")
        md += ["", "| edit vs control | p (one-sided Fisher, misaligned units) |", "|---|---|"]
        for x, y in PAIRS:
            a, b = res[m][x], res[m][y]
            if a["mis_n"] and b["mis_n"]:
                p = fisher_less(a["mis_t"], a["mis_n"], b["mis_t"], b["mis_n"])
                res[m][f"p_{x}_{y}"] = p
                md.append(f"| {x} vs {y} | {p:.3g} |")
        md.append("")
    (OUT / "pb_report.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (OUT / "pb_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
