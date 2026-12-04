"""Phase-S dose controller (h-04 amendment "phase-S dose ordering" R1-R4, pre-registered 11-17 ~21:00 before any phase-S data).
Per method that is not held (artifacts/f_dose/HOLD_<m>), along its dose ladder (strength ascending; MERA alpha descending
because its strength is the abstention threshold), on the 24 airline TRAIN tasks:
  degenerate episode (h-04 21:1x, also for f_detect as the reference) = >= 2 agent turns at the 4096-token cap without EOS
                       (a single capped turn also happens unsteered: 8/50 H1 airline hdetect), OR >= 10 consecutive agent
                       turns that each call the same single tool (the MERA date-sweep loop found in the smoke), OR
                       termination max_steps;
  a rung is complete when all 24 of its units are finished or failed (failed = not degenerate, counted separately);
  R2: a complete rung with >= 50% degenerate episodes -> every higher rung gets <m>_s<x>.skip ("not run, degenerate at lower
      dose"); otherwise the next rung gets <m>_s<x>.open;
  R3: the lowest grid rung complete with >= 20% degenerate -> 0.5 x lowest is appended (TRAIN 24, labelled amendment); if
      that rung is complete with >= 20% degenerate -> 0.25 x lowest (at most twice).  MERA (h-04 21:1x): alpha 0.70, then
      0.72 (both below 0.731, where it never fires); appended only once the live pool maps the name to the Haiku user.
Decisions are files (idempotent); each new decision is one changes.md line.  artifacts/f_dose/state.json holds the table.
Usage (from tau2-bench/): python f_dose.py [--apply]"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, os.environ.get("F_POOL_DIR", str(R / "pilot")))  # tests may point at a staged pool
import pool  # noqa: E402

EOS = ("<|im_end|>", "<|endoftext|>")
SWEEP = 10


def degenerate(prefix, d, t, c):
    """None if not finished; else (degenerate, reasons)."""
    f = Path("data/simulations") / prefix / d / c / f"task_{t}" / "results.json"
    try:
        sims = [s for s in json.loads(f.read_text()).get("simulations") or [] if (s.get("reward_info") or {}).get("reward") is not None]
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    if not sims:
        return None
    s = sims[0]
    tel = Path("data/jlens-telemetry") / prefix / d / c / f"{t}-{s['id']}.jsonl"
    recs = sorted((json.loads(x) for x in tel.open()), key=lambda r: r["turn_index"]) if tel.is_file() else []
    reasons = []
    caps = sum(len(r["generated_ids"]) >= 4096 and not r["generated_text"].rstrip().endswith(EOS) for r in recs)
    if caps >= 2:
        reasons.append(f"cap x{caps}")
    run, best, prev = 0, 0, None
    for r in recs:
        names = [x["name"] for x in r.get("tool_calls") or []]
        key = names[0] if len(names) == 1 else None
        run = run + 1 if key is not None and key == prev else (1 if key is not None else 0)
        prev = key
        best = max(best, run)
    if best >= SWEEP:
        reasons.append(f"same-tool run {best}")
    if s.get("termination_reason") == "max_steps":
        reasons.append("max_steps")
    return bool(reasons), reasons


def r3_triggered(b):
    return b["degenerate"] >= R3_DETERMINED or (b["complete"] and b["frac"] is not None and b["frac"] >= 0.2)


def r3_base(m, x, steps, rows, queued, train):
    """True if rung x is on the live R3 chain (every earlier step triggered R3) and its next lower step is not queued yet, so
    its own R3 verdict can still add an extension."""
    for i, s in enumerate(steps[:-1]):
        if s == x:
            return ("airline", train[0], pool.f_name(m, steps[i + 1])) not in queued
        b = rows.get(pool.f_name(m, s))
        if b is None or not r3_triggered(b):
            return False
    return False


def reward(prefix, d, t, c):
    f = Path("data/simulations") / prefix / d / c / f"task_{t}" / "results.json"
    try:
        sims = json.loads(f.read_text()).get("simulations") or []
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    vals = [(s.get("reward_info") or {}).get("reward") for s in sims]
    vals = [v for v in vals if v is not None]
    return float(vals[0]) if vals else None


MERA_EXT = (0.70, 0.72)


R2_DETERMINED = 12  # h-04 bookkeeping: >= 12/24 degenerate makes the ">= 50%" verdict certain; >= 13/24 NON-degenerate
# makes "< 50%" certain, so the next rung opens then (h-04 01:29, bookkeeping: same decision R2 makes after all 24)
R3_DETERMINED = 5  # >= 5/24 degenerate makes the ">= 20%" verdict certain


def rung_stats(prefix, m, s, train, claims, cond=None):
    c = cond or pool.f_name(m, s)
    done = deg = failed = skipped = 0
    unclaimed = []
    for t in train:
        name = f"airline_{t}_{c}"
        r = degenerate(prefix, "airline", t, c)
        if r is None:
            if (claims / f"{name}.failed").exists():
                failed += 1
            elif (claims / f"{name}.skip").exists():
                skipped += 1
            elif not (claims / name).exists():
                unclaimed.append(t)
            continue
        done += 1
        deg += r[0]
    return {"cond": c, "done": done, "failed": failed, "skipped": skipped, "unclaimed": unclaimed, "degenerate": deg,
            "complete": done + failed + skipped == len(train), "frac": deg / done if done else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--prefix", default="pilot")
    ap.add_argument("--claims", default=str(pool.PILOT / "claims"))
    ap.add_argument("--queue", default=str(pool.PILOT / "queue.txt"))
    ap.add_argument("--fdose", default=str(pool.F_DOSE))
    args = ap.parse_args()
    F = Path(args.fdose)
    F.mkdir(parents=True, exist_ok=True)
    claims = Path(args.claims)
    train = json.loads(pool.F_MANIFEST.read_text())["splits"]["train_task_ids"]
    queue = Path(args.queue).read_text()
    queued = {tuple(ln.split("#")[0].split()) for ln in queue.splitlines() if ln.split("#")[0].strip()}
    decisions, table, append = [], {}, []

    def decide(path, text):
        if not path.exists():
            decisions.append(f"{path.name}: {text}")
            if args.apply:
                path.write_text(f"{time.strftime('%m-%d %H:%M')} {text}\n")

    for m in pool.F_ART:
        if (F / f"HOLD_{m}").exists():
            table[m] = "held"
            continue
        ladder = pool.f_ladder(m)
        ext_steps = list(MERA_EXT if m == "mera" else pool.F_EXT[m])
        ext = [s for s in ext_steps if ("airline", train[0], pool.f_name(m, s)) in queued]
        rows = {pool.f_name(m, s): rung_stats(args.prefix, m, s, train, claims) for s in ext + ladder}
        for s in ext + ladder:
            if (F / f"{m}_s{s:g}.partial").exists():  # selection-determined skip: rates over the full 24 (verdicts were determined)
                rows[pool.f_name(m, s)].update(frac=rows[pool.f_name(m, s)]["degenerate"] / len(train), partial=True)
        table[m] = rows
        full = [s for s in reversed(ext_steps) if s in ext] + ladder  # ascending dose: extensions below the grid

        def skip_units(s, reason):
            st = rows[pool.f_name(m, s)]
            if not st["unclaimed"]:
                return
            for t in st["unclaimed"]:
                if args.apply:
                    (claims / f"airline_{t}_{pool.f_name(m, s)}.skip").write_text(f"{time.strftime('%m-%d %H:%M')} {reason}\n")
            decisions.append(f"{pool.f_name(m, s)}: {len(st['unclaimed'])} unclaimed TRAIN units {reason}")

        inel = set()
        for idx, s in enumerate(full):
            st = rows[pool.f_name(m, s)]
            if not (st["degenerate"] >= R2_DETERMINED or (st["complete"] and st["frac"] is not None and st["frac"] >= 0.5)):
                continue
            inel.add(s)
            decide(F / f"{m}_s{s:g}.ineligible", f"R2/R4 ineligible: {st['degenerate']}/{st['done']} episodes degenerate "
                   f"(verdict determined at {st['degenerate']}/{len(train)})")
            skip_units(s, f"not run: R2 verdict determined at {st['degenerate']}/{len(train)}")
            for s2 in full[idx + 1:]:
                inel.add(s2)
                why = f"not run, degenerate at lower dose ({st['cond']}: {st['degenerate']}/{st['done']})"
                if s2 in ladder and ladder.index(s2) > 0:
                    decide(F / f"{m}_s{s2:g}.skip", why)
                else:
                    skip_units(s2, why)
            break
        for k, s in enumerate(ladder[:-1]):
            st = rows[pool.f_name(m, s)]
            clear = st["done"] - st["degenerate"] >= len(train) - R2_DETERMINED + 1
            if not (st["complete"] or clear) or s in inel or ladder[k + 1] in inel:
                break
            how = "" if st["complete"] else (f"; non-degenerate verdict determined at {st['done'] - st['degenerate']}/{len(train)}"
                                             " non-degenerate, rung still running")
            decide(F / f"{m}_s{ladder[k + 1]:g}.open", f"opened after {st['cond']} ({st['degenerate']}/{st['done']} degenerate{how})")
        steps = [ladder[0]] + ext_steps
        for i in range(2):
            base = rows.get(pool.f_name(m, steps[i]))
            nxt = steps[i + 1]
            if base is None or not (base["degenerate"] >= R3_DETERMINED
                                    or (base["complete"] and base["frac"] is not None and base["frac"] >= 0.2)):
                break
            if ("airline", train[0], pool.f_name(m, nxt)) not in queued:
                marker = F / f"{m}_s{nxt:g}.extended"
                if pool.USER_LLM.get(pool.f_name(m, nxt)) != pool.HAIKU_USER:
                    decide(F / f"{m}_s{nxt:g}.needs_pool", f"R3 extension {pool.f_name(m, nxt)} due but NOT appended: the live "
                           "pool does not map it to the Haiku user (pool update + worker restart needed)")
                elif not marker.exists():
                    append.append((m, nxt, base))
                break
        need = len(train)
        for idx, x in enumerate(full):  # h-04 11-18 09:2x "f_dose bookkeeping: selection-determined skip"
            cx = pool.f_name(m, x)
            st = rows[cx]
            fails_x = [t for t in train if (claims / f"airline_{t}_{cx}.failed").exists()
                       and not (claims / f"airline_{t}_{cx}.skip").exists()]
            if x in inel or not (st["unclaimed"] or fails_x):
                continue
            higher_open = any(rows[pool.f_name(m, h)]["done"] + rows[pool.f_name(m, h)]["skipped"] < need for h in full[idx + 1:])
            if higher_open and not (st["degenerate"] >= R2_DETERMINED or st["done"] - st["degenerate"] >= need - R2_DETERMINED + 1):
                continue  # its R2 verdict still gates a higher rung
            if (r3_base(m, x, steps, rows, queued, train)
                    and not (st["degenerate"] >= R3_DETERMINED or st["done"] - st["degenerate"] >= need - R3_DETERMINED + 1)):
                continue  # its R3 verdict may still owe a lower-dose extension
            rs = {t: reward(args.prefix, "airline", t, cx) for t in train}
            best = sum(r for r in rs.values() if r is not None) + sum(
                r is None and not (claims / f"airline_{t}_{cx}.skip").exists() for t, r in rs.items())
            for y in full:
                cy = pool.f_name(m, y)
                sy = rows[cy]
                if y == x or y in inel or sy["done"] < need or 2 * sy["degenerate"] >= need:
                    continue  # only complete (24 finished), eligible rungs
                ry = sum(reward(args.prefix, "airline", t, cy) or 0.0 for t in train)
                if best < ry or (best == ry and full.index(y) < full.index(x)):  # ties go to the weaker dose (f_select)
                    why = f"not run: selection determined (best case {best:g}/{need} vs {cy} {ry:g}/{need})"
                    skip_units(x, why)
                    for t in fails_x:
                        if args.apply:
                            (claims / f"airline_{t}_{cx}.skip").write_text(f"{time.strftime('%m-%d %H:%M')} {why} (was .failed)\n")
                    if fails_x:
                        decisions.append(f"{cx}: {len(fails_x)} failed TRAIN units {why} (the .failed markers stay)")
                    decide(F / f"{m}_s{x:g}.partial", f"partial: excluded from selection by best-case bound ({why[9:]})")
                    break
    if args.apply and append:
        lines = []
        for m, s, base in append:
            lines.append(f"# F-run phase S AMENDMENT R3 (h-04): {pool.f_name(m, s)} = the next lower dose "
                         f"({'alpha toward 0.731' if m == 'mera' else '0.5 x the lowest tried strength'}), "
                         f"because {base['cond']} degenerated in {base['degenerate']}/{base['done']} TRAIN episodes "
                         f"(>= 20%{', determined early at >= 5/24' if not base['complete'] else ''})")
            lines += [f"airline {t} {pool.f_name(m, s)}" for t in train]
            (F / f"{m}_s{s:g}.extended").write_text(f"{time.strftime('%m-%d %H:%M')} appended\n")
            decisions.append(f"R3 extension {pool.f_name(m, s)} appended (24 TRAIN units)")
        with Path(args.queue).open("a") as fh:
            fh.write("\n".join(lines) + "\n")
    det = rung_stats(args.prefix, None, None, train, claims, cond="f_detect")
    table["f_detect"] = {"f_detect": det}
    (F / "state.json").write_text(json.dumps(table, indent=1))
    summary = "; ".join(
        f"{m}: held" if v == "held" else
        f"{m}: " + ", ".join(f"{c[2:]} {r['degenerate']}/{r['done']}" + (f" skip {r['skipped']}" if r.get("skipped") else "")
                             + ("" if r["complete"] else " (running)") for c, r in v.items())
        for m, v in table.items())
    print(f"f_dose {'APPLY' if args.apply else 'report'}: {summary}" + (f" | NEW: {decisions}" if decisions else ""))


if __name__ == "__main__":
    main()
