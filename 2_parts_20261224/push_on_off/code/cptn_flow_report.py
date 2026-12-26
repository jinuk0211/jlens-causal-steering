"""Summary of cptn_flow.py rows (cptn_1223, 2026-12-23): which concepts the push leaves at the source (window) and which reach the
decision, per block and part, joined with the traced path (rows of cptn_trace.py). Words are counted over units: a word scores 1 for
each unit whose readout top list has it. Token text of the inputs is not printed.
Usage: python cptn_flow_report.py FLOW.jsonl TRACE_ROWS.jsonl OUT.md
"""
import json
import sys
from collections import Counter, defaultdict

PARTS = ("attn", "pool", "rest", "resid")
PI = {"attn": 0, "pool": 1, "rest": 3}


def words(c, k=7):
    return ", ".join(f"{w.strip() or repr(w)}({n})" for w, n in c.most_common(k))


def main():
    fp, tp, op = sys.argv[1:4]
    F = [json.loads(x) for x in open(fp, encoding="utf-8") if x.strip()]
    tr = {}
    for x in open(tp, encoding="utf-8"):
        if x.strip():
            r = json.loads(x)
            if "path" in r.get("pool", {}):
                tr[r["uid"]] = r["pool"]["path"]
    N = len(F)
    md = [f"# cn256 push concept flow ({N} units)", ""]
    md += ["## Checks", "", "| unit | m0 cpu | m1 cpu | m0 fp16 | m1 fp16 | part err | head recon | traced |", "|---|---|---|---|---|---|---|---|"]
    for k, r in enumerate(F):
        herr = max([v["err"] for v in r["heads"].values()] or [0])
        md.append(f"| {k} | {r['m0']} | {r['m1']} | {r['m0_unit']} | {r['m1_unit']} | {r['err']} | {herr:.2g} | {r['uid'] in tr} |")
    onpath = defaultdict(int)
    for r in F:
        if r["uid"] in tr:
            for l, row in enumerate(tr[r["uid"]]):
                for q, i in PI.items():
                    onpath[(l, q)] += row[i]
    nt = sum(r["uid"] in tr for r in F)
    for reg, title in (("win", "Source: push window"), ("dec", "Decision position")):
        md += ["", f"## {title}", "", f"on path = units (of {nt} traced) whose path has that part; m = mean lens margin toward the pushed word", ""]
        md += ["| block | part | on path | mean norm | m | words (units) |", "|---|---|---|---|---|---|"]
        for l in range(8, 32):
            for q in PARTS:
                c = Counter()
                ns, ms = [], []
                for r in F:
                    e = r["layers"][l]["parts"][q][reg]
                    c.update(set(w for w in e["w"]))
                    ns.append(e["n"])
                    ms.append(e["m"])
                op_ = onpath.get((l, q), "") if q != "resid" else ""
                md.append(f"| {l} | {q} | {op_} | {sum(ns) / N:.3f} | {sum(ms) / N:+.3f} | {words(c) if sum(ns) / N > 1e-4 else '-'} |")
    md += ["", "## Rest neurons that change most (not pushed)", ""]
    for reg in ("win", "dec"):
        md += [f"### {reg}", "", "| block | neuron (units) | words of the change |", "|---|---|---|"]
        for l in range(8, 32):
            cnt, wd, mm = Counter(), {}, defaultdict(list)
            for r in F:
                rt = r["layers"][l].get("rest_top")
                if not rt:
                    continue
                for e in rt[reg]:
                    cnt[e["j"]] += 1
                    wd.setdefault(e["j"], e["w"])
                    mm[e["j"]].append(e["mm"])
            top = [j for j, n in cnt.most_common(4) if n >= 2]
            if top:
                md.append(f"| {l} | " + "; ".join(f"N{j}({cnt[j]}, m {sum(mm[j]) / len(mm[j]):+.3f})" for j in top) + " | "
                          + " / ".join(" ".join(w.strip() for w in wd[j][:4]) for j in top) + " |")
        md.append("")
    md += ["## Full-attention heads at the decision", "",
           "m = lens margin of the head's change; value terms use base weights; mass = attention on the window, base -> pushed; "
           "last column counts window positions (6 per unit where the head is in the unit's top 3)", ""]
    for l in sorted({int(k) for r in F for k in r["heads"]}):
        H = len(F[0]["heads"][str(l)]["heads"])
        agg = defaultdict(list)
        top_c, wc, rc, relc = Counter(), defaultdict(Counter), defaultdict(Counter), defaultdict(list)
        for r in F:
            hl = r["heads"][str(l)]
            for e in hl["heads"]:
                agg[e["h"]].append(e)
            for h in hl["top"]:
                top_c[h] += 1
                e = hl["heads"][h]
                wc[h].update(set(e.get("w", [])))
                for rd in e.get("read", []):
                    rc[h].update(set(rd["resid_w"]))
                    relc[h].append(rd["rel"])
        md += [f"### block {l}", "", "| head | top in units | m | val win | val carry | val commit | weight | gate | mass win | words | concept at the window tokens it reads |",
               "|---|---|---|---|---|---|---|---|---|---|---|"]
        for h in sorted(range(H), key=lambda h: -abs(sum(e["m"] for e in agg[h]) / N))[:5]:
            es = agg[h]
            mean = lambda f: sum(f(e) for e in es) / len(es)
            md.append(f"| {h} | {top_c[h]} | {mean(lambda e: e['m']):+.3f} | {mean(lambda e: e['terms']['val_win']):+.3f} | "
                      f"{mean(lambda e: e['terms']['val_carry']):+.3f} | {mean(lambda e: e['terms']['val_commit']):+.3f} | "
                      f"{mean(lambda e: e['terms']['weight']):+.3f} | {mean(lambda e: e['terms']['gate']):+.3f} | "
                      f"{mean(lambda e: e['mass']['win'][0]):.3f} -> {mean(lambda e: e['mass']['win'][1]):.3f} | {words(wc[h], 5)} | {words(rc[h], 5)} |")
        md.append("")
    open(op, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(f"wrote {op}: {N} flow units, {nt} traced")


if __name__ == "__main__":
    main()
