"""Failure-vocabulary DB: aggregate the per-episode lens readouts (build.py) into SQLite + a report.

Units are episodes (or turns for the turn-level contrasts): a token "occurs" in
an episode at layer l if it is in the lens top-k at any position of the group.

Groups:   gen (generated tokens), decision (decision points), agent (header +
          decision + generated), ctx (user / tool messages).
Contrasts (a vs b):
  fail_vs_pass                failed vs passed episodes
  <type>_vs_pass              episodes with that failure type vs passed episodes
  badturn_vs_goodturn         turns with a bad write vs turns with a good write (that turn's positions)
  badturn_vs_rest             turns with a bad write vs every other turn
Per token: units with the token (df), distinct tasks among them, smoothed
log-odds, mean per-unit position rate, and the within-task difference
(mean over tasks that have both a and b units of P(token | a) - P(token | b)),
which cancels task-identity words (names, cities, ids).
Also: concept-family rates per layer and the family timeline around the first
bad write of failed episodes.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

import numpy as np

GROUPS = {"gen": (4,), "decision": (3,), "agent": (2, 3, 4)}
READ_PREFIXES = ("get_", "search_", "list_", "calculate", "think", "find_")
FAMILIES = {
    "apology": r"apolog|sorry|歉|对不起|抱歉|申し訳|すみません",
    "policy_comply": r"complian|polic|strict|regulat|严格|按照|规定|政策|遵守|明确要求",
    "ask_confirm": r"^\s*ask|asking|inquir|confirm|clarif|请问|询问|问一下|提问|确认|请您",
    "transfer_human": r"transfer|human|escalat|supervisor|转接|人工|转给",
    "proceed_execute": r"proceed|go ahead|execut|将进行|继续|办理|立即",
    "cannot_refuse": r"cannot|unable|unfortunat|can't|无法|不能|不可|拒绝|不予",
    "lookup_found": r"found|check|look|search|verif|查|找到|看到|核实",
    "done_success": r"success|complet|^\s*done|完成|成功|已经",
    "thanks_greet": r"thank|welcome|hello|glad|happy|感谢|谢谢|欢迎|很高兴",
    "money_refund": r"refund|compens|voucher|certificate|退款|补偿|赔偿|费用",
    "cancel": r"cancel|取消",
    "modify_book": r"modif|upgrade|rebook|reserv|修改|更改|预订|改签",
}


def word_like(piece: str) -> bool:
    """>= 2 letters, not a special / markup token."""
    p = piece.strip()
    if (p.startswith("<|") and p.endswith("|>")) or p.startswith(("<", "&")):
        return False
    return sum(ch.isalpha() for ch in piece) >= 2


def load(root: Path):
    metas = []
    for p in sorted(root.glob("*.json")):
        m = json.loads(p.read_text(encoding="utf-8"))
        if m.get("smoke_tail") or m.get("reward") is None:
            continue
        metas.append(m)
    return metas


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", type=Path, help="failvocab/<model> (build.py output)")
    ap.add_argument("--tokenizer", required=True)
    ap.add_argument("--k", type=int, default=10, help="top-k for occurrence (<= 20 agent, <= 10 ctx)")
    ap.add_argument("--min-support", type=int, default=3)
    ap.add_argument("--keep", type=int, default=300, help="rows kept per side per (lens, group, layer, contrast)")
    ap.add_argument("--min-tasks", type=int, default=3, help="report: distinct tasks among the a units")
    args = ap.parse_args()

    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(args.tokenizer)
    metas = load(args.root)
    if not metas:
        print("no episodes")
        return 1
    first = np.load(args.root / f"{metas[0]['episode']}.npz")
    lenses = metas[0]["lenses"]
    L = metas[0]["layers"]
    V = len(tok)
    pieces = tok.batch_decode([[i] for i in range(V)])
    fam_of = np.full(V, -1, np.int16)
    fam_names = list(FAMILIES)
    for f, rx in enumerate(FAMILIES.values()):
        pat = re.compile(rx, re.I)
        for i, p in enumerate(pieces):
            if fam_of[i] < 0 and word_like(p) and pat.search(p.strip()):
                fam_of[i] = f
    del first

    # ---- per-unit occurrence sets ------------------------------------------------
    ep_units = []   # (meta, {(lens, grp): [L arrays of unique ids]}, {(lens, grp): (L, V)-sparse rate dicts})
    turn_units = []  # (episode, task, label, {lens: [L unique arrays]})
    fam_rate = defaultdict(list)  # (lens, grp, layer, bucket) -> list of per-episode family rate vectors
    timeline = defaultdict(list)  # (lens, layer, offset) -> list of family-rate vectors
    for m in metas:
        z = np.load(args.root / f"{m['episode']}.npz")
        bucket = "fail" if m["reward"] < 1 else ("provisional" if m.get("provisional_pass") else "pass")
        occ, rates = {}, {}
        seg = z["agent_seg"]
        turns_arr = z["agent_turn"]
        for lens in lenses:
            topk = z[f"agent_topk_{lens}"][:, :, :args.k]
            for grp, segs in GROUPS.items():
                mask = np.isin(seg, segs)
                sub = topk[mask]
                occ[(lens, grp)] = [np.unique(sub[:, l]) for l in range(L)]
                n = max(1, int(mask.sum()))
                rates[(lens, grp)] = [(lambda u: (u[0], u[1] / n))(np.unique(sub[:, l], return_counts=True))
                                      for l in range(L)]
                fam = fam_of[sub]  # [n, L, k]
                for l in range(L):
                    hit = np.zeros((sub.shape[0], len(fam_names)), bool)
                    for f in range(len(fam_names)):
                        hit[:, f] = (fam[:, l] == f).any(-1)
                    fam_rate[(lens, grp, l, bucket)].append(hit.mean(0) if len(hit) else np.zeros(len(fam_names)))
            if f"ctx_topk_{lens}" in z.files:
                ctop = z[f"ctx_topk_{lens}"][:, :, :args.k]
                occ[(lens, "ctx")] = [np.unique(ctop[:, l]) for l in range(L)]
                n = max(1, len(ctop))
                rates[(lens, "ctx")] = [(lambda u: (u[0], u[1] / n))(np.unique(ctop[:, l], return_counts=True))
                                        for l in range(L)]
            # turn units: decision + generated positions of each turn
            agent_mask = np.isin(seg, (3, 4))
            for t in m["turns"]:
                tm = agent_mask & (turns_arr == t["turn"])
                if lens == lenses[0]:
                    writes = sorted({c["name"] for c in t["calls"] if not c["name"].startswith(READ_PREFIXES)})
                    turn_units.append({"episode": m["episode"], "task": f"{m['domain']}/{m['task']}",
                                       "label": t["label"], "turn": t["turn"], "tool": "+".join(writes),
                                       "occ": {}, "rates": {}})
                unit = next(u for u in reversed(turn_units) if u["episode"] == m["episode"] and u["turn"] == t["turn"])
                sub_t = topk[tm]
                unit["occ"][lens] = [np.unique(sub_t[:, l]) for l in range(L)]
                if t["label"] in ("bad_write", "good_write"):
                    n_t = max(1, len(sub_t))
                    unit["rates"][lens] = [(lambda u: (u[0], u[1] / n_t))(np.unique(sub_t[:, l], return_counts=True))
                                           for l in range(L)]
            # timeline around the first bad write
            bad_turns = [t["turn"] for t in m["turns"] if t["label"] == "bad_write"]
            if bucket == "fail" and bad_turns:
                t0 = bad_turns[0]
                fam = fam_of[topk]
                for t in m["turns"]:
                    off = t["turn"] - t0
                    if not -4 <= off <= 2:
                        continue
                    tm = agent_mask & (turns_arr == t["turn"])
                    if not tm.any():
                        continue
                    for l in range(L):
                        hit = np.stack([(fam[tm][:, l] == f).any(-1) for f in range(len(fam_names))], 1)
                        timeline[(lens, l, off)].append(hit.mean(0))
        ep_units.append((m, occ, rates))
        z.close()

    # ---- contrasts ----------------------------------------------------------------
    def task_of(m):
        return f"{m['domain']}/{m['task']}"

    ftypes = sorted({ft for m, _, _ in ep_units for ft in m["failure_types"]})
    # Provisional passes (NL judge deferred, DB-only reward 1) can still turn into failures:
    # they are left out of every outcome contrast.  Deferred failures are final and kept.
    def passed(m):
        return m["reward"] >= 1 and not m.get("provisional_pass")

    contrasts = {"fail_vs_pass": (lambda m: m["reward"] < 1, passed)}
    for ft in ftypes:
        contrasts[f"{ft}_vs_pass"] = ((lambda ft: lambda m: ft in m["failure_types"])(ft), passed)

    db_path = args.root / "db.sqlite"
    if db_path.exists():
        db_path.unlink()
    db = sqlite3.connect(db_path)
    db.executescript("""
    CREATE TABLE episodes(episode TEXT PRIMARY KEY, domain TEXT, cond TEXT, task TEXT, trial INT, reward REAL,
                          failure_types TEXT, n_turns INT, termination TEXT, nl_deferred INT, provisional_pass INT);
    CREATE TABLE turns(episode TEXT, turn INT, label TEXT, bad TEXT, calls TEXT, gen_tokens INT, text TEXT);
    CREATE TABLE tokens(token_id INT PRIMARY KEY, piece TEXT, family TEXT);
    CREATE TABLE stats(lens TEXT, grp TEXT, layer INT, k INT, contrast TEXT, token_id INT,
                       n_a INT, n_b INT, df_a INT, df_b INT, tasks_a INT, tasks_b INT,
                       rate_a REAL, rate_b REAL, log_odds REAL, within_diff REAL, within_pos INT, within_neg INT,
                       n_mixed INT);
    CREATE TABLE families(lens TEXT, grp TEXT, layer INT, family TEXT, bucket TEXT, rate REAL, n INT);
    CREATE TABLE timeline(lens TEXT, layer INT, family TEXT, offset INT, rate REAL, n INT);
    """)
    for m, _, _ in ep_units:
        db.execute("INSERT INTO episodes VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (m["episode"], m["domain"], m["cond"], m["task"], m.get("trial"), m["reward"],
                    ",".join(m["failure_types"]), len(m["turns"]), m.get("termination_reason"),
                    int(bool(m.get("nl_deferred"))), int(bool(m.get("provisional_pass")))))
        for t in m["turns"]:
            db.execute("INSERT INTO turns VALUES (?,?,?,?,?,?,?)",
                       (m["episode"], t["turn"], t["label"], ",".join(t["bad"]),
                        json.dumps([c["name"] for c in t["calls"]]), t["gen_tokens"], t.get("text", "")))
    db.executemany("INSERT INTO tokens VALUES (?,?,?)",
                   [(i, pieces[i], fam_names[fam_of[i]] if fam_of[i] >= 0 else None) for i in range(V)])

    def contrast_rows(units_a, units_b, occ_key, rate_key, lens, grp, layer, name):
        """units_*: list of (task, occ_arrays, rates or None)."""
        n_a, n_b = len(units_a), len(units_b)
        if n_a < 2 or n_b < 2:
            return []
        df_a = np.zeros(V, np.int32)
        df_b = np.zeros(V, np.int32)
        for _, o, _ in units_a:
            df_a[o[layer]] += 1
        for _, o, _ in units_b:
            df_b[o[layer]] += 1
        rate_a = np.zeros(V, np.float32)
        rate_b = np.zeros(V, np.float32)
        if units_a[0][2] is not None:
            for _, _, r in units_a:
                ids, val = r[layer]
                rate_a[ids] += val / n_a
            for _, _, r in units_b:
                ids, val = r[layer]
                rate_b[ids] += val / n_b
        support = (df_a + df_b) >= args.min_support
        lo = np.log((df_a + 0.5) / (n_a + 1)) - np.log((df_b + 0.5) / (n_b + 1))
        cand = np.where(support)[0]
        cand = cand[[word_like(pieces[i]) for i in cand]] if len(cand) else cand
        if not len(cand):
            return []
        # strata (task, or tool for the same-tool turn contrast): spread and within-stratum difference.
        # With rates the difference is of position rates (cancels episode / turn length), else of presence.
        use_rates = units_a[0][2] is not None
        by_task = defaultdict(lambda: ([], []))
        for task, o, r in units_a:
            by_task[task][0].append((o[layer], r[layer] if use_rates else None))
        for task, o, r in units_b:
            by_task[task][1].append((o[layer], r[layer] if use_rates else None))
        mixed = [t for t, (a, b) in by_task.items() if a and b]
        tasks_a = np.zeros(V, np.int32)
        tasks_b = np.zeros(V, np.int32)
        for t, (a, b) in by_task.items():
            if a:
                tasks_a[np.unique(np.concatenate([o for o, _ in a]))] += 1
            if b:
                tasks_b[np.unique(np.concatenate([o for o, _ in b]))] += 1
        wd = np.zeros(V, np.float32)
        wp = np.zeros(V, np.int32)
        wn = np.zeros(V, np.int32)
        for t in mixed:
            a, b = by_task[t]
            pa = np.zeros(V, np.float32)
            pb = np.zeros(V, np.float32)
            for side, acc in ((a, pa), (b, pb)):
                for o, r in side:
                    if use_rates:
                        acc[r[0]] += r[1] / len(side)
                    else:
                        acc[o] += 1 / len(side)
            d = pa - pb
            wd += d / len(mixed)
            wp += d > 0
            wn += d < 0
        rank = wd if mixed else lo
        keep = np.unique(np.concatenate([cand[np.argsort(lo[cand])][:args.keep], cand[np.argsort(lo[cand])][-args.keep:],
                                         cand[np.argsort(rank[cand])][:args.keep], cand[np.argsort(rank[cand])][-args.keep:]]))
        return [(lens, grp, layer, args.k, name, int(i), n_a, n_b, int(df_a[i]), int(df_b[i]), int(tasks_a[i]),
                 int(tasks_b[i]), float(rate_a[i]), float(rate_b[i]), float(lo[i]), float(wd[i]), int(wp[i]),
                 int(wn[i]), len(mixed)) for i in keep]

    groups = [g for g in (*GROUPS, "ctx") if (lenses[0], g) in ep_units[0][1]]
    for lens in lenses:
        for grp in groups:
            key = (lens, grp)
            if key not in ep_units[0][1]:
                continue
            for name, (is_a, is_b) in contrasts.items():
                ua = [(task_of(m), o[key], r[key]) for m, o, r in ep_units if is_a(m)]
                ub = [(task_of(m), o[key], r[key]) for m, o, r in ep_units if is_b(m)]
                for layer in range(L):
                    db.executemany("INSERT INTO stats VALUES (" + ",".join("?" * 19) + ")",
                                   contrast_rows(ua, ub, key, key, lens, grp, layer, name))
        # turn-level
        bad = [u for u in turn_units if u["label"] == "bad_write"]
        good = [u for u in turn_units if u["label"] == "good_write"]
        shared_tools = {u["tool"] for u in bad} & {u["tool"] for u in good}
        turn_contrasts = {
            # strata = task, position rates of the turn
            "badturn_vs_goodturn": ([(u["task"], u["occ"][lens], u["rates"][lens]) for u in bad],
                                    [(u["task"], u["occ"][lens], u["rates"][lens]) for u in good]),
            # same write tool on both sides, strata = tool: wrong vs right call of the same action
            "badturn_vs_goodturn_sametool": (
                [(u["tool"], u["occ"][lens], u["rates"][lens]) for u in bad if u["tool"] in shared_tools],
                [(u["tool"], u["occ"][lens], u["rates"][lens]) for u in good if u["tool"] in shared_tools]),
            "badturn_vs_rest": ([(u["task"], u["occ"][lens], None) for u in bad],
                                [(u["task"], u["occ"][lens], None) for u in turn_units if u["label"] != "bad_write"]),
        }
        for name, (ua, ub) in turn_contrasts.items():
            if not ua or not ub:
                continue
            for layer in range(L):
                db.executemany("INSERT INTO stats VALUES (" + ",".join("?" * 19) + ")",
                               contrast_rows(ua, ub, None, None, lens, "turn", layer, name))
        if lens == lenses[0]:
            print("same-tool strata:", {t: (sum(u["tool"] == t for u in bad), sum(u["tool"] == t for u in good))
                                        for t in sorted(shared_tools)})
    for (lens, grp, layer, bucket), vs in fam_rate.items():
        mean = np.mean(vs, 0)
        for f, name in enumerate(fam_names):
            db.execute("INSERT INTO families VALUES (?,?,?,?,?,?,?)", (lens, grp, layer, name, bucket, float(mean[f]), len(vs)))
    for (lens, layer, off), vs in timeline.items():
        mean = np.mean(vs, 0)
        for f, name in enumerate(fam_names):
            db.execute("INSERT INTO timeline VALUES (?,?,?,?,?,?)", (lens, layer, name, off, float(mean[f]), len(vs)))
    db.execute("CREATE INDEX s1 ON stats(lens, grp, contrast, layer)")
    db.commit()

    # ---- report ---------------------------------------------------------------------
    lines = [f"# Failure vocabulary ({args.root.name}), top-{args.k}", ""]
    n_fail = sum(m["reward"] < 1 for m, _, _ in ep_units)
    n_prov = sum(bool(m.get("provisional_pass")) for m, _, _ in ep_units)
    lines.append(f"episodes {len(ep_units)} (fail {n_fail}, pass {len(ep_units) - n_fail - n_prov}, "
                 f"provisional pass {n_prov} = NL judge deferred, left out of outcome contrasts; "
                 f"NL-deferred episodes {sum(bool(m.get('nl_deferred')) for m, _, _ in ep_units)}); "
                 f"tasks {len({task_of(m) for m, _, _ in ep_units})}; failure types "
                 + ", ".join(f"{ft} {sum(ft in m['failure_types'] for m, _, _ in ep_units)}" for ft in ftypes))
    labels = defaultdict(int)
    for u in turn_units:
        labels[u["label"]] += 1
    lines.append(f"turns {dict(labels)}")
    for lens in lenses:
        for grp, contrast, mint in (("agent", "fail_vs_pass", args.min_tasks),
                                    ("turn", "badturn_vs_goodturn", args.min_tasks),
                                    ("turn", "badturn_vs_goodturn_sametool", 2)):
            lines += ["", f"## {lens} / {grp} / {contrast}  token(strata agreeing/mixed strata, within-stratum rate "
                          f"diff x100); only tokens whose sign agrees in >= 75% of the mixed strata, ranked by the diff", ""]
            for layer in range(L):
                rows = db.execute(
                    "SELECT token_id, within_pos, n_mixed, tasks_a, within_diff FROM stats "
                    "WHERE lens=? AND grp=? AND contrast=? AND layer=? AND tasks_a>=? AND df_a>=3 AND within_diff>0 "
                    "AND within_pos >= 0.75 * n_mixed ORDER BY within_diff DESC LIMIT 40",
                    (lens, grp, contrast, layer, mint)).fetchall()
                safe = db.execute(
                    "SELECT token_id, within_neg, n_mixed, tasks_b, within_diff FROM stats "
                    "WHERE lens=? AND grp=? AND contrast=? AND layer=? AND tasks_b>=? AND df_b>=3 AND within_diff<0 "
                    "AND within_neg >= 0.75 * n_mixed ORDER BY within_diff ASC LIMIT 40",
                    (lens, grp, contrast, layer, mint)).fetchall()
                rows = [r for r in rows if sum(c.isalpha() for c in pieces[r[0]]) >= 3][:8]
                safe = [r for r in safe if sum(c.isalpha() for c in pieces[r[0]]) >= 3][:8]
                fmt = lambda r: f"{pieces[r[0]]!r}({r[1]}/{r[2]},{100 * r[4]:+.2f})"  # noqa: E731
                lines.append(f"L{layer:2d} fail: " + " ".join(map(fmt, rows)))
                lines.append(f"    pass: " + " ".join(map(fmt, safe)))
        lines += ["", f"## {lens} concept families: rate in agent top-{args.k}, fail / pass (peak layer)", ""]
        for name in fam_names:
            fr = [db.execute("SELECT rate FROM families WHERE lens=? AND grp='agent' AND layer=? AND family=? AND bucket=?",
                             (lens, l, name, b)).fetchone() for b in ("fail", "pass") for l in range(L)]
            f_r = np.array([x[0] if x else np.nan for x in fr[:L]])
            p_r = np.array([x[0] if x else np.nan for x in fr[L:]])
            if np.all(np.isnan(f_r)):
                continue
            peak = int(np.nanargmax(np.nan_to_num(f_r + p_r)))
            ratio = f_r / np.maximum(p_r, 1e-6)
            lines.append(f"{name:16s} peak L{peak:2d}  fail {f_r[peak]:.3f} pass {p_r[peak]:.3f}  "
                         f"max fail/pass ratio {np.nanmax(ratio):.2f} at L{int(np.nanargmax(ratio))}  "
                         "by layer fail/pass: " + " ".join(f"{l}:{f_r[l]:.2f}/{p_r[l]:.2f}" for l in range(0, L, 4)))
    (args.root / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:4]))
    print(f"wrote {db_path} and {args.root / 'report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
