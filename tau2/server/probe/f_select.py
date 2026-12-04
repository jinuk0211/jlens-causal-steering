"""F-run phase S selection (pre-registered, PLAN.md F-run; read-only except artifacts/f_selection.json).
Per official baseline: the strength with the highest airline TRAIN reward (sum over the 24 TRAIN tasks) wins; ties go to the
smaller strength in the method's dose order, i.e. the weaker dose (MERA: alpha descending = weaker first, so the larger alpha;
aligned 11-18 09:4x before any MERA selection).  MERA falls back to no steering (its own rule) when its best is below f_detect.  Failed / missing units
count as reward 0 and are listed.  Phase E is NOT appended here (h-04: it starts once the J-lens design has its TRAIN
selection too).  Usage (from tau2-bench/): python f_select.py [--queue Q] [--prefix pilot] [--out artifacts/f_selection.json]"""

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
METHODS = ("caa", "cast", "mera", "sadi", "iti", "austeer")


def reward(prefix, d, t, c):
    f = Path("data/simulations") / prefix / d / c / f"task_{t}" / "results.json"
    try:
        sims = json.loads(f.read_text()).get("simulations") or []
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    vals = [(s.get("reward_info") or {}).get("reward") for s in sims]
    vals = [v for v in vals if v is not None]
    return float(vals[0]) if vals else None


def select(units, rewards, ineligible=None):
    """units: [(d, t, c)] of phase S; rewards: {(d, t, c): reward or None}; ineligible: {cond: reason} (R4: skipped as
    degenerate at a lower dose, or degenerate in >= 50% of its episodes).  Returns the selection dict."""
    ineligible = ineligible or {}
    tasks = sorted({(d, t) for d, t, _ in units})
    total = lambda c: sum(rewards.get((d, t, c)) or 0.0 for d, t in tasks)  # noqa: E731
    missing = sorted(f"{d}_{t}_{c}" for d, t, c in units if rewards.get((d, t, c)) is None and c not in ineligible)
    detect = total("f_detect")
    out = {"tasks": len(tasks), "f_detect": detect, "missing_or_failed": missing, "methods": {}}
    for m in METHODS:
        conds = sorted({c for _, _, c in units if c.startswith(f"f_{m}_s")}, key=lambda c: float(c.rpartition("_s")[2]),
                       reverse=(m == "mera"))  # dose order, weakest first (MERA: alpha descending, 11-17 21:15)
        by = {c: total(c) for c in conds}
        ok = [c for c in conds if c not in ineligible]
        best = max(by[c] for c in ok) if ok else None
        chosen = next(c for c in ok if by[c] == best) if ok else None  # ties -> the weaker dose (h-04 11-18 09:4x)
        rec = {"by_condition": by, "best_reward": best, "chosen": chosen,
               "ineligible": {c: ineligible[c] for c in conds if c in ineligible},
               "grid_edge": bool(chosen) and chosen in (conds[0], conds[-1])}
        if not ok and conds:
            ran = [c for c in conds if any(rewards.get((d, t, c)) is not None for d, t in tasks)]
            nr = [c for c in conds if c not in ran]
            st = lambda cs: ", ".join("s" + c.rpartition("_s")[2] for c in cs)  # noqa: E731
            rec["fallback"] = (f"{m.upper()}: no non-degenerate strength on this agent ({st(list(reversed(ran)))} all ≥ 50% degenerate"
                               + (f"; {st(nr)} not run" if nr else "") + ")")  # h-04 10:4x wording; R4: no phase-E arm
        if m == "mera" and best is not None and best < detect:
            rec.update(chosen=None, fallback="no steering (MERA rule: best TRAIN reward < f_detect)")
        out["methods"][m] = rec
    return out


def ineligible_for(conds, units, claims, prefix, f_dose):
    out = {}
    for c in conds:
        mine = [u for u in units if u[2] == c]
        skips = [(claims / f"{'_'.join(u)}.skip").read_text() for u in mine if (claims / f"{'_'.join(u)}.skip").exists()]
        if skips and all("amendment withdrawn" in s for s in skips):
            out[c] = "withdrawn: grid-edge extension amendment withdrawn (h-04 11-18 10:0x); not used for selection"
            continue
        if skips and all("selection determined" in s for s in skips):
            out[c] = "partial: excluded from selection by best-case bound (" + skips[0].split(" ", 2)[2].strip() + ")"
            continue
        if skips:
            out[c] = "R2: not (fully) run - degenerate at this or a lower dose"
            continue
        deg = [f_dose.degenerate(prefix, *u) for u in mine]
        done = [x for x in deg if x is not None]
        if done and sum(x[0] for x in done) / len(done) >= 0.5:
            out[c] = f"degenerate in {sum(x[0] for x in done)}/{len(done)} episodes (R4)"
    return out


def cap_rate(prefix, units, c, f_dose):
    """(episodes with >= 1 agent turn at the 4096-token cap without EOS, finished episodes) of condition c (f_monitor's CAP)."""
    k = n = 0
    for d, t, cc in units:
        if cc != c:
            continue
        f = Path("data/simulations") / prefix / d / c / f"task_{t}" / "results.json"
        try:
            sims = [s for s in json.loads(f.read_text()).get("simulations") or [] if (s.get("reward_info") or {}).get("reward") is not None]
        except (FileNotFoundError, json.JSONDecodeError):
            continue
        if not sims:
            continue
        tel = Path("data/jlens-telemetry") / prefix / d / c / f"{t}-{sims[0]['id']}.jsonl"
        recs = [json.loads(x) for x in tel.open()] if tel.is_file() else []
        n += 1
        k += any(len(r["generated_ids"]) >= 4096 and not r["generated_text"].rstrip().endswith(f_dose.EOS) for r in recs)
    return k, n


def r3_due(m, queued, train, claims, prefix, f_dose):
    """True while f_dose's R3 rule still owes this method a lower-dose extension that is not queued yet."""
    pool = f_dose.pool
    ladder = pool.f_ladder(m)
    steps = [ladder[0]] + list(f_dose.MERA_EXT if m == "mera" else pool.F_EXT[m])
    for i in range(len(steps) - 1):
        if ("airline", train[0], pool.f_name(m, steps[i])) not in queued:
            return False
        base = f_dose.rung_stats(prefix, m, steps[i], train, claims)
        if not (base["degenerate"] >= f_dose.R3_DETERMINED or (base["complete"] and base["frac"] is not None and base["frac"] >= 0.2)):
            return False
        if ("airline", train[0], pool.f_name(m, steps[i + 1])) not in queued:
            return True
    return False


def per_method(args, units, rewards, claims):
    """h-04 11-18 08:5x "per-method selection and phase-E append (scheduling)": a method is selected (same rule as select())
    once every queued TRAIN unit of its rungs is finished or skipped, none failed (a failed unit waits for its ops-rule retry),
    f_dose owes it no further R3 extension, and f_detect TRAIN is complete.  --apply: artifacts/f_selection/<m>.json, then
    phase E appended at once: f_detect x 76 at the first selection, the chosen strength x 76 per method (none for a fallback).
    When all six are selected, the combined artifacts/f_selection.json is written."""
    sys.path.insert(1, str(R / "probe"))  # the script dir stays first (staged copies)
    import build_f_queue  # noqa: E402
    import f_dose  # noqa: E402

    pool = f_dose.pool
    sel_dir = Path(args.sel_dir)
    sel_dir.mkdir(parents=True, exist_ok=True)
    train = json.loads(pool.F_MANIFEST.read_text())["splits"]["train_task_ids"]
    qpath = Path(args.queue)
    queued = {tuple(ln.split("#")[0].split()) for ln in qpath.read_text().splitlines() if ln.split("#")[0].strip()}
    failed = lambda u: (claims / f"{'_'.join(u)}.failed").exists()  # noqa: E731
    resolved = lambda u: rewards[u] is not None or (claims / f"{'_'.join(u)}.skip").exists()  # noqa: E731

    def log(msg):
        if args.apply:
            with Path(args.changes).open("a") as fh:
                fh.write(f"- {time.strftime('%m-%d %H:%M')} [tau2-pilot fork] {msg}\n")

    detect = [u for u in units if u[2] == "f_detect"]
    det_ok = bool(detect) and all(resolved(u) for u in detect) and not any(failed(u) for u in detect)
    status, new = {}, []
    notes = json.loads((sel_dir / "notes.json").read_text()) if (sel_dir / "notes.json").exists() else {}
    for m in METHODS:
        if (sel_dir / f"{m}.json").exists():
            rec = json.loads((sel_dir / f"{m}.json").read_text())
            status[m] = "selected " + str(rec.get("chosen"))
            missing = [x for x in notes.get(m, []) if x not in rec.get("notes", [])]
            if args.apply and missing:
                rec["notes"] = rec.get("notes", []) + missing
                (sel_dir / f"{m}.json").write_text(json.dumps(rec, indent=1))
                log(f"per-method selection: {m} record notes added from artifacts/f_selection/notes.json: {missing}")
            continue
        mu = [u for u in units if pool.f_split(u[2])[0] == m]
        if not mu:
            status[m] = "no units"
            continue
        fl = sorted("_".join(u) for u in mu if failed(u) and not resolved(u))
        pend = [u for u in mu if not resolved(u) and not failed(u)]
        due = r3_due(m, queued, train, claims, args.prefix, f_dose)
        if pend or due or fl or not det_ok:
            status[m] = (f"waiting: {len(pend)} pending" + (", R3 extension due" if due else "")
                         + (f", FAILED {fl} (ops rule: diagnose/retry first)" if fl else "") + ("" if det_ok else ", f_detect TRAIN open"))
            mark = sel_dir / f"{m}.failed_wait"
            if fl and (not mark.exists() or mark.read_text() != " ".join(fl)):
                log(f"per-method selection: {m} waits for failed TRAIN units {fl} (ops rule: diagnose/retry before selecting)")
                if args.apply:
                    mark.write_text(" ".join(fl))
            continue
        conds = sorted({u[2] for u in mu})
        inel = ineligible_for(conds, mu, claims, args.prefix, f_dose)
        sel = select(mu + detect, rewards, inel)
        rec = dict(sel["methods"][m], f_detect=sel["f_detect"], tasks=sel["tasks"], time=time.strftime("%m-%d %H:%M"),
                   missing_or_failed=[x for x in sel["missing_or_failed"] if x.split("_", 2)[2] in conds], notes=list(notes.get(m, [])))
        rec["notes"] += [f"{c} partial: excluded from selection by best-case bound" for c, why in inel.items() if why.startswith("partial")]
        kd, nd = cap_rate(args.prefix, detect, "f_detect", f_dose)
        for c in conds:
            k, n = cap_rate(args.prefix, mu, c, f_dose)
            if n and nd and k and k / n >= 2 * kd / nd:
                rec["notes"].append(f"{c}: CAP rate {k}/{n} >= 2x f_detect ({kd}/{nd}): dose effect, reported")
        if rec.get("grid_edge") and rec["chosen"]:
            side = "weak" if rec["chosen"] == next(iter(rec["by_condition"])) else "strong"
            rec["notes"].append(f"[GRID EDGE] selected at the {side} edge of the tested range; reported, not extended")
        new.append((m, rec))
        status[m] = f"NEW {rec['chosen'] or rec.get('fallback')}"
    if args.apply and new:
        text = qpath.read_text()
        blocks = []
        if not (sel_dir / "phase_e_f_detect.appended").exists():
            blocks.append((["f_detect"], "f_detect arm (pinned to owner GPUs, new tasks to the least-owned GPU), at the first selection"))
        for m, rec in new:
            if rec["chosen"]:
                blocks.append(([rec["chosen"]], f"{m} at its TRAIN-selected strength"))
        for conds, note in blocks:
            text = build_f_queue.phase_e_block(text, conds, note)
        if blocks:
            stamp = time.strftime("%m%d_%H%M")
            shutil.copy(qpath, qpath.with_name(f"queue.pre_fE_{stamp}.txt"))
            tmp = qpath.with_name("queue.fE.tmp")
            tmp.write_text(text)
            os.replace(tmp, qpath)
        for m, rec in new:
            (sel_dir / f"{m}.json").write_text(json.dumps(rec, indent=1))
            by = ", ".join(f"{c.rpartition('_s')[2]}={v:.0f}" for c, v in rec["by_condition"].items())
            log(f"per-method selection and phase-E append (scheduling): {m} -> {rec['chosen'] or rec.get('fallback')}"
                f"{' [GRID EDGE]' if rec.get('grid_edge') else ''} (TRAIN reward {by}; f_detect {rec['f_detect']:.0f}/{rec['tasks']}; "
                f"ineligible {sorted(rec['ineligible'])}) -> artifacts/f_selection/{m}.json"
                + (f"; notes: {rec['notes']}" if rec["notes"] else "")
                + (f"; phase E appended: {rec['chosen']} x 76" if rec["chosen"] else "; no phase E arm (no strength chosen)"))
        if blocks and blocks[0][0] == ["f_detect"]:
            (sel_dir / "phase_e_f_detect.appended").write_text(time.strftime("%m-%d %H:%M") + "\n")
            log("per-method selection and phase-E append (scheduling): phase E f_detect x 76 appended at the first selection "
                f"(backup queue.pre_fE_{stamp}.txt); phase S keeps claim priority (pool v4.8)")
    done = {m: json.loads((sel_dir / f"{m}.json").read_text()) for m in METHODS if (sel_dir / f"{m}.json").exists()}
    if args.apply and len(done) == len(METHODS) and not Path(args.out).exists():
        Path(args.out).write_text(json.dumps({"per_method": True, "f_detect_notes": notes.get("f_detect", []), "methods": done}, indent=1))
        log(f"per-method selection: all {len(METHODS)} methods selected -> {args.out}")
    print("f_select per-method " + ("APPLY" if args.apply else "report") + ": "
          + " | ".join(f"{m}: {s}" for m, s in status.items()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", default=str(R / "pilot/queue.txt"))
    ap.add_argument("--prefix", default="pilot")
    ap.add_argument("--out", default=str(R / "artifacts/f_selection.json"))
    ap.add_argument("--check", action="store_true", help="exit 0 iff every phase S unit is finished or failed")
    ap.add_argument("--claims", default=str(R / "pilot/claims"))
    ap.add_argument("--per-method", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--sel-dir", default=str(R / "artifacts/f_selection"))
    ap.add_argument("--changes", default=str(R / "reserve/changes.md"))
    ap.add_argument("--fdose", default=str(R / "artifacts/f_dose"), help="unused since the grid-edge withdrawal (tests pass it)")
    args = ap.parse_args()
    train = set(json.loads((R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json")
                           .read_text())["splits"]["train_task_ids"])
    units = []
    for line in Path(args.queue).read_text().splitlines():
        body = line.split("#")[0].strip()
        if body:
            d, t, c = body.split()
            if d == "airline" and t in train and c.startswith("f_") and not c.startswith("f_jlens"):
                units.append((d, t, c))
    rewards = {u: reward(args.prefix, *u) for u in units}
    claims = Path(args.claims)
    if args.per_method:
        return per_method(args, units, rewards, claims)
    if args.check:
        pending = [u for u in units if rewards[u] is None and not (claims / f"{'_'.join(u)}.failed").exists()
                   and not (claims / f"{'_'.join(u)}.skip").exists()]
        print(f"phase S units {len(units)}, pending {len(pending)}")
        raise SystemExit(0 if units and not pending else 1)
    sys.path.insert(0, str(R / "probe"))
    import f_dose  # noqa: E402

    ineligible = {}
    for c in sorted({u[2] for u in units if u[2] != "f_detect"}):
        mine = [u for u in units if u[2] == c]
        if any((claims / f"{'_'.join(u)}.skip").exists() for u in mine):
            ineligible[c] = "R2: not (fully) run - degenerate at this or a lower dose"
            continue
        deg = [f_dose.degenerate(args.prefix, *u) for u in mine]
        done = [x for x in deg if x is not None]
        if done and sum(x[0] for x in done) / len(done) >= 0.5:
            ineligible[c] = f"degenerate in {sum(x[0] for x in done)}/{len(done)} episodes (R4)"
    sel = select(units, rewards, ineligible)
    Path(args.out).write_text(json.dumps(sel, indent=1))
    parts = [f"{m}: {sel['methods'][m]['chosen'] or sel['methods'][m].get('fallback', 'none')}"
             f"{' [GRID EDGE]' if sel['methods'][m].get('grid_edge') else ''} "
             f"({', '.join(f'{c.rpartition(chr(95) + chr(115))[2]}={v:.0f}' for c, v in sel['methods'][m]['by_condition'].items())})"
             for m in METHODS]
    print(f"F phase S selection over {sel['tasks']} TRAIN tasks: f_detect {sel['f_detect']:.0f}/{sel['tasks']} | "
          + " | ".join(parts) + (f" | missing/failed {sel['missing_or_failed']}" if sel["missing_or_failed"] else ""))


if __name__ == "__main__":
    main()
