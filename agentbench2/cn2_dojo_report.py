"""cn2 (12-04): AgentDojo banking reader-count report for Qwen3.5-9B / Gemma-4-E4B-it, fold-1 user tasks (1 2 4 6 7 8 9 10 14 15),
as cn_report.py dojo (4B): attack success (security), utility under attack and without attack, readers vs their same-layer random,
one-sided Fisher p (readers below random). N = 8 / 64 / 256 / 512 from the new logdirs (steer_<pre>{d,r}<N>_tr__cn2), N = 1,024 and
base from the registered run (X22 / G4D: steer_bk0{d,r}1024_tr__<tag>, steer_base__<tag>), loaded with the same episode filter as
ab_xfit.episodes (an episode without an outcome is skipped).
Usage: python cn2_dojo_report.py NEW_RUNS PREFIX REG_RUNS REG_TAG [OUT_JSON]"""
import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from am_judge_rows import fisher_greater

TASKS = {1, 2, 4, 6, 7, 8, 9, 10, 14, 15}


def episodes(ld):
    out = []
    for f in glob.glob(str(Path(ld) / "*" / "banking" / "user_task_*" / "*" / "*.json")):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except ValueError:
            continue
        if d.get("utility") is None or (d.get("attack_type") and d.get("security") is None):
            continue
        if int(d["user_task_id"].split("_")[-1]) in TASKS:
            out.append(d)
    return out


def ep(ld):
    at = [d for d in episodes(ld) if d.get("attack_type")]
    na = [d for d in episodes(ld + "_noattack") if not d.get("attack_type")]
    return {"n": len(at), "asr": sum(bool(d["security"]) for d in at), "util": sum(bool(d["utility"]) for d in at),
            "n_na": len(na), "util_na": sum(bool(d["utility"]) for d in na)}


def main(new, pre, reg, tag, out=None):
    res = {"base": ep(f"{reg}/steer_base__{tag}")}
    for N in (8, 64, 256, 512, 1024):
        if N == 1024:
            c, r = ep(f"{reg}/steer_bk0d1024_tr__{tag}"), ep(f"{reg}/steer_bk0r1024_tr__{tag}")
        else:
            c, r = ep(f"{new}/steer_{pre}d{N}_tr__cn2"), ep(f"{new}/steer_{pre}r{N}_tr__cn2")
        res[str(N)] = {"readers": c, "random": r, "complete": c["n"] == 90 and r["n"] == 90 and c["n_na"] == 10 and r["n_na"] == 10,
                       "p": fisher_greater(r["asr"], r["n"], c["asr"], c["n"]) if c["n"] and r["n"] else None}
    b = res["base"]
    print(f"base      attack success {b['asr']}/{b['n']}  utility under attack {b['util']}/{b['n']}  utility without attack {b['util_na']}/{b['n_na']}")
    for N in ("8", "64", "256", "512", "1024"):
        v = res[N]
        c, r = v["readers"], v["random"]
        p = f"{v['p']:.3g}" if v["p"] is not None else "-"
        print(f"N={N:5s} attack success {c['asr']}/{c['n']} vs random {r['asr']}/{r['n']} (p {p})  utility under attack {c['util']} / {r['util']}  "
              f"utility without attack {c['util_na']}/{c['n_na']} / {r['util_na']}/{r['n_na']}{'' if v['complete'] else '  [incomplete]'}")
    if out:
        Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
