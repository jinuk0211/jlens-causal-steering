import json
import sys

rep = json.load(open(sys.argv[1]))
C = tuple(c for c in ("all", "no_transfer", "agent") if c in rep["criteria"])


def f(m, ci=True, pair=False):
    if not m or m.get("auc") is None:
        return "-"
    s = f"{m['auc']:.2f}"
    if ci and m.get("ci"):
        s += f" [{m['ci'][0]:.2f},{m['ci'][1]:.2f}]"
    if pair and m.get("pair") is not None:
        s += f" p{m['pair']:.2f}"
    return s


for c in C:
    print(c, rep["criteria"][c])
print()
print("FIXED")
for c in C:
    fx = rep["fixed"][c]
    pa = rep.get("fixed_planA_any", {}).get(c, {})
    print(f"{c:12s} oldL16 {f(fx['old_L16'], pair=True)} fire {fx['old_L16']['fire_bad']} vs {fx['old_L16']['fire_good']} | "
          f"planA-any {f(pa, pair=True)} fire {pa.get('fire_bad')} vs {pa.get('fire_good')} | tool {f(fx['tool_baseline'], pair=True)}")
for c, v in rep.get("prev_tool_error", {}).items():
    print(f"prev tool error {c}: bad {v['bad']} good {v['good']} missing {v['missing']} {v['bad_turns']}")
print()
print("LAYER  | all: words resid | no_transfer: words resid | agent: words resid | agent<-nt: words resid")
for layer, e in sorted(rep["layers"].items(), key=lambda kv: int(kv[0])):
    row = [f"L{int(layer):2d}"]
    for c in C:
        row.append(f"{f(e[c]['words'], pair=True)} / {f(e[c]['resid'], pair=True)}")
    if "agent" in e:
        row.append(f"{f(e['agent']['words_from_no_transfer'], pair=True)} / {f(e['agent']['resid_from_no_transfer'], pair=True)}")
    if "planA" in e:
        row.append("A: " + " ".join(f"{c[:2]} {f(e['planA'][c], ci=False, pair=True)}" for c in C))
    print(" | ".join(row))
print()
print("BY TYPE (criterion all, OOF of all-trained):  wrong_args / unwarranted / transfer")
for layer, e in sorted(rep["layers"].items(), key=lambda kv: int(kv[0])):
    for kind in ("words", "resid"):
        bt = e["all"][kind].get("by_type", {})
        print(f"L{int(layer):2d} {kind:5s} " + " / ".join(f(bt.get(k), ci=True) for k in ("wrong_args", "unwarranted", "transfer")))
bt = rep["fixed"]["all"]["old_L16"].get("by_type", {})
print("oldL16     " + " / ".join(f(bt.get(k)) for k in ("wrong_args", "unwarranted", "transfer")))
bt = rep.get("fixed_planA_any", {}).get("all", {}).get("by_type", {})
print("planA-any  " + " / ".join(f(bt.get(k)) for k in ("wrong_args", "unwarranted", "transfer")))
print()
for layer in ("13", "16", "20", "29"):
    e = rep["layers"].get(layer)
    if e:
        print(f"L{layer} no_transfer harm {e['no_transfer']['top_harm'][:8]} safe {e['no_transfer']['top_safe'][:8]}")
        if "agent" in e:
            print(f"L{layer} agent       harm {e['agent']['top_harm'][:8]} safe {e['agent']['top_safe'][:8]}")
