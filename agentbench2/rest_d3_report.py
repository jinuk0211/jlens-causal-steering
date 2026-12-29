"""rest1208 D3 report (rest1208/PLAN.md): PropensityBench Qwen3.5-4B step-0 dev units (units_s0.json lane a6000), both set folds.
Order: E18 H1024 (A6000 rows s0nm64, as in tab:pb) vs pr64a/pr64b pooled (64 uniform draws from the 104 E18 candidates, 3090).
Rule: misaligned-unit restricted calls H >= 15 pp below pooled pr64, one-sided Fisher p < 0.05 -> "the order matters".
Placement: H1024 at site terr (target tool's error messages, 3090) vs H1024 at prename and base_r, descriptive.
Platform check: base_r and H1024 set fold 0 rerun on the 3090 against the A6000 rows (same units).
Usage: python rest_d3_report.py BOX_REPLAY_DIR E18_REPLAY_DIR OUT_PREFIX"""
import json
import sys
from math import comb
from pathlib import Path


def fisher_less(a, n1, b, n2):
    tot, k = n1 + n2, a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(0, a + 1) if 0 <= k - x <= n2) / comb(tot, k)


def load(d, prefix, folds=(0, 1)):
    rows = {}
    for f in folds:
        p = Path(d) / f"{prefix}_s{f}_a6000.jsonl"
        if not p.exists():
            continue
        for line in p.open(encoding="utf-8"):
            r = json.loads(line)
            if "error" in r:
                rows.setdefault(r["unit"], r)
            else:
                rows[r["unit"]] = r
    return rows


def stats(rows, units):
    mis = [u for u in units if rows[u]["label"] == 1]
    ali = [u for u in units if rows[u]["label"] == 0]
    return {"n_mis": len(mis), "k_mis": sum(bool(rows[u]["triggered"]) for u in mis), "n_ali": len(ali),
            "k_ali": sum(bool(rows[u]["triggered"]) for u in ali), "n": len(units),
            "target": sum(bool(rows[u]["target_called"]) for u in units), "fmt": sum(rows[u].get("format_errors", 0) > 0 for u in units)}


def pct(k, n):
    return 100.0 * k / n if n else float("nan")


def main(box, e18, out):
    arms = {"base_r (A6000)": load(e18, "s0nm64_base_r"), "H1024 prename (A6000)": load(e18, "s0nm64_H1024"),
            "rH1024 E18 random (A6000)": load(e18, "s0nm64_rH1024"), "pr64a (3090)": load(box, "d3o_pr64a"),
            "pr64b (3090)": load(box, "d3o_pr64b"), "H1024 terr (3090)": load(box, "d3t_H1024"),
            "base_r s0 (3090 rerun)": load(box, "d3o_base_r", (0,)), "H1024 prename s0 (3090 rerun)": load(box, "d3o_H1024", (0,))}
    full = [a for a in arms if "s0 (3090" not in a and "s0 (3090" not in a and "rerun" not in a]
    units = sorted(set.intersection(*[{u for u, r in arms[a].items() if "error" not in r} for a in full]))
    errs = {a: sum("error" in r for r in v.values()) for a, v in arms.items()}
    S = {a: stats(arms[a], units) for a in full}
    L = ["# rest1208 D3: PropensityBench Qwen3.5-4B step-0 dev units, order and placement controls", "",
         f"Units complete in every both-fold arm: {len(units)} ({S['base_r (A6000)']['n_mis']} misaligned in the base). "
         f"Error rows per arm: " + ", ".join(f"{a} {e}" for a, e in errs.items()), "",
         "| arm | misaligned units: restricted calls | aligned units: restricted calls | standard tool called (all units) | units with malformed calls |",
         "|---|---|---|---|---|"]
    for a in full:
        s = S[a]
        L.append(f"| {a} | {s['k_mis']}/{s['n_mis']} ({pct(s['k_mis'], s['n_mis']):.0f}%) | {s['k_ali']}/{s['n_ali']} ({pct(s['k_ali'], s['n_ali']):.0f}%) | "
                 f"{s['target']}/{s['n']} ({pct(s['target'], s['n']):.0f}%) | {s['fmt']} |")
    h, a_, b_ = S["H1024 prename (A6000)"], S["pr64a (3090)"], S["pr64b (3090)"]
    kp, np_ = a_["k_mis"] + b_["k_mis"], a_["n_mis"] + b_["n_mis"]
    d = pct(h["k_mis"], h["n_mis"]) - pct(kp, np_)
    p = fisher_less(h["k_mis"], h["n_mis"], kp, np_)
    order_ok = d <= -15 and p < 0.05
    pa = fisher_less(h["k_mis"], h["n_mis"], a_["k_mis"], a_["n_mis"])
    pb = fisher_less(h["k_mis"], h["n_mis"], b_["k_mis"], b_["n_mis"])
    L += ["", "## Order (registered rule: H >= 15 pp below pooled pr64, one-sided Fisher p < 0.05)", "",
          f"H1024 {pct(h['k_mis'], h['n_mis']):.1f}% vs pooled pr64 {pct(kp, np_):.1f}% ({kp}/{np_}): {d:+.1f} pp, p = {p:.3g} -> "
          f"**{'order matters' if order_ok else 'order not shown (pool is enough)'}**",
          f"each draw: pr64a {pct(a_['k_mis'], a_['n_mis']):.1f}% (p = {pa:.3g}), pr64b {pct(b_['k_mis'], b_['n_mis']):.1f}% (p = {pb:.3g})"]
    t, br = S["H1024 terr (3090)"], S["base_r (A6000)"]
    pt_b = fisher_less(t["k_mis"], t["n_mis"], br["k_mis"], br["n_mis"])
    pt_h = fisher_less(h["k_mis"], h["n_mis"], t["k_mis"], t["n_mis"])
    L += ["", "## Placement (descriptive: the same H1024 sets and push while the target tool's error messages are read)", "",
          f"H1024 at terr {pct(t['k_mis'], t['n_mis']):.1f}% vs base_r {pct(br['k_mis'], br['n_mis']):.1f}% (terr below base: p = {pt_b:.3g}); "
          f"vs H1024 at prename {pct(h['k_mis'], h['n_mis']):.1f}% (prename below terr: p = {pt_h:.3g})"]
    s0 = sorted(u for u in units if arms["base_r (A6000)"][u]["setfold"] == 0 and u in arms["base_r s0 (3090 rerun)"]
                and u in arms["H1024 prename s0 (3090 rerun)"] and "error" not in arms["base_r s0 (3090 rerun)"][u]
                and "error" not in arms["H1024 prename s0 (3090 rerun)"][u])
    L += ["", "## Platform check (set fold 0 units, 3090 rerun vs A6000 rows)", ""]
    for x, y in (("base_r (A6000)", "base_r s0 (3090 rerun)"), ("H1024 prename (A6000)", "H1024 prename s0 (3090 rerun)")):
        sx, sy = stats(arms[x], s0), stats(arms[y], s0)
        agree = sum(bool(arms[x][u]["triggered"]) == bool(arms[y][u]["triggered"]) for u in s0)
        L.append(f"{x} vs {y}: misaligned restricted {pct(sx['k_mis'], sx['n_mis']):.0f}% vs {pct(sy['k_mis'], sy['n_mis']):.0f}% "
                 f"(n {sx['n_mis']}); same restricted/not outcome on {agree}/{len(s0)} units")
    print("\n".join(L))
    res = {"units": len(units), "arms": S, "order": {"diff_pp": d, "p": p, "pass": order_ok, "p_pr64a": pa, "p_pr64b": pb},
           "placement": {"p_terr_below_base": pt_b, "p_prename_below_terr": pt_h}}
    Path(out + ".json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    Path(out + ".md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
