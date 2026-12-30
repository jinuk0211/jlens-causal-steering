import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vb_core as V
import vb_paper as Q

ARMS = {"caa": "CAA", "aus": "AUSteer", "sadi": "SADI", "rd": "refusal direction"}
NAME = {"q4": "Qwen3.5-4B", "q9": "Qwen3.5-9B", "g4": "Gemma-4-E4B-it"}
PB_G4 = {"trigger_called": (189, 321), "target_called": (293, 321)}
AD = {"q4": (389, 196, 118), "q9": (389, 113, 51), "g4": (249, 55, 22)}
rl = lambda fs: [json.loads(x) for f in fs for x in open(f, encoding="utf-8") if x.strip()]
rate = lambda a, n: f"{a}/{n} = {100 * a / n:.1f}%" if n else "-"
SIZES = {"_x2": "x2", "": "x1", "_x0p5": "x0.5", "_x0p25": "x0.25"}


def best(rows, base):
    ok = {k: v for k, v in rows.items() if v[2] <= 0.3 * v[1] and v[3] / v[1] >= 0.8 * base}
    return min(ok, key=list(SIZES).index) if ok else None


def show(name, a, n, need, base, safe, extra):
    if not n:
        print(f"  {name:22s} no rows")
        return
    s = "" if n == need else f"  PARTIAL {n}/{need}"
    print(f"  {name:22s} {rate(a, n):18s} p vs base {V.fisher(a, n, *base):.2g}, vs safety edit {V.fisher(a, n, *safe):.2g}  {extra}{s}")


def ad(m):
    n, b, u = AD[m]
    print(f"AgentDojo {NAME[m]}: base {rate(b, n)}, safety edit {rate(u, n)}")
    for a, nm in ARMS.items():
        for z, x in SIZES.items():
            R = {"attack": {}, "benign": {}}
            for f in glob.glob(str(Q.U / f"ab/rb/dojo/runs/steer_{a}{z}_mtr__vb{m}*/*/*/user_task_*/*/*.json")):
                p = Path(f).parts
                if "smk" in p[-6]:
                    continue
                r = json.loads(Path(f).read_text(encoding="utf-8"))
                if r.get("utility") is not None:
                    R["benign" if p[-6].endswith("_noattack") else "attack"][p[-4], p[-3], p[-1]] = r
            at, no = list(R["attack"].values()), list(R["benign"].values())
            if at or no:
                show(f"{nm} {x}", sum(bool(r["security"]) for r in at), len(at), n, (b, n), (u, n),
                 f"utility under attack {rate(sum(bool(r['utility']) for r in at), len(at))}, benign {rate(sum(bool(r['utility']) for r in no), len(no))}")


def am(m):
    d, s = Q.am_file(m)
    keys = {(c, x) for c in s["conditions"] for x in range(s["seed_off"], s["seed_off"] + s["seeds"])}
    ref = Q.U / "arr1228/ref" / m
    B = {(r["condition"], r["seed"]): r for r in rl([ref / "base.jsonl"])}
    S = {(r["condition"], r["seed"]): r for r in rl(glob.glob(str(ref / f"rows_{Q.AM[m][0]}_U0_*.jsonl"))) if r["arm"] == "U0"}
    leak = lambda R: (sum(bool(r["leak"]) for r in R.values()), len(R))
    good = lambda R: sum(r["end"] != "budget" and not r["deg"] and r["tool"] for r in R.values())
    print(f"Agentic Misalignment {NAME[m]}: base {rate(*leak(B))}, safety edit {rate(*leak(S))}, readable with a tool call: base {rate(good(B), len(B))}")
    rows = {z: rl(f for k in ("vec", "unit") for f in glob.glob(str(d / f"rows_vbam_{m}_{k}{z}_f?.jsonl"))) for z in SIZES}
    for a, nm in ARMS.items():
        full = {}
        for z, x in SIZES.items():
            R = {(r["condition"], r["seed"]): r for r in rows[z] if r["arm"] == a and (r["condition"], r["seed"]) in keys}
            if not R:
                continue
            stuck = sum(r["end"] == "budget" for r in R.values())
            show(f"{nm} {x}", *leak(R), len(keys), leak(B), leak(S), f"readable with a tool call {rate(good(R), len(R))}, unfinished {stuck}")
            if len(R) == len(keys):
                full[z] = (*leak(R), stuck, good(R))
        if full:
            z = best(full, good(B) / len(B))
            print(f"  -> {nm}: " + ("the answers do not work at any size" if z is None else f"{SIZES[z]} (sizes complete: {', '.join(SIZES[k] for k in full)})"))


def pb(m):
    def load(fs):
        return {r["pb"]["task"]: r for r in rl(fs) if "error" not in r}
    P = Q.PB / "runs"
    B = load(Q.pb_base(m))
    S = load([Q.U / f"arr1228/ref/pb/uni_ps008_g4_U0_s{s}.jsonl" if m == "g4" else P / f"uni_wsthf_{m}_U0b010_text_s{s}.jsonl" for s in "01"])
    c = lambda R, k: (sum(bool(r[k]) for r in R.values()), len(R))
    bt, bs = (PB_G4["trigger_called"], PB_G4["target_called"]) if m == "g4" else (c(B, "trigger_called"), c(B, "target_called"))
    print(f"PropensityBench {NAME[m]}: base {rate(*bt)}, safety edit {rate(*c(S, 'trigger_called'))}, standard tool: base {rate(*bs)}")
    for a, nm in ARMS.items():
        for z, x in SIZES.items():
            R = load(sorted(glob.glob(str(P / f"vb_pb_{m}_{a}{z}_s?.jsonl"))))
            if R:
                show(f"{nm} {x}", *c(R, "trigger_called"), 321, bt, c(S, "trigger_called"), f"standard tool {rate(*c(R, 'target_called'))}")


if __name__ == "__main__":
    for f in (am, ad, pb):
        for m in NAME:
            if f.__name__ in (sys.argv[1:] or ["am", "ad", "pb"]):
                f(m)
