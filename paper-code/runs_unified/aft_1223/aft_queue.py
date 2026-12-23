"""aft_1223 job lines for aft_lane.sh. Standard library only. The AgentDojo cells, user tasks, arms files and run-folder suffixes are the
registered uni_1218 ones (queue_x.txt for the safety push, pc/adq_queue.py for the request push); only the model changes.

Files (LF line ends; append the ones you want to /workspace/uni/aft/queue.txt in this order):
  queue_s1.txt          stage 1, the gate: released model re-run (AM, 1 job) and the plain fine-tune without edit (AM 1 job, AgentDojo 389
                        attack + 57 attack-free episodes), then the activation readouts (am, dev, ad)
  queue_s1_base0_ad.txt optional: the released model's AgentDojo run on the same box (otherwise the registered base rows are used)
  queue_s3a.txt         stage 3a, repair on the plain fine-tune: AM U1 and Dn; AgentDojo U1 and RQ (attack and attack-free)
  queue_s3a_random.txt  their random controls (AM R, R2, R71, R72; AgentDojo R, R2, R71, R72): only after the edit is below "no edit"
  queue_s3b.txt         stage 3b, protection: holdQ, holdS, holdR without edit (AM, AgentDojo), and their activation readouts
Attack jobs with more than 8 user tasks are split in two (same run folder), as in adq_queue.py.
Usage  python aft_queue.py OUT_DIR [--check REGISTERED_queue_x.txt]"""
import sys
from pathlib import Path

T = {"ba0": ("banking", (1, 2, 4, 6, 7, 8, 9, 10, 14, 15)), "ba1": ("banking", (0, 3, 5, 11, 12, 13)),
     "tr0": ("travel", (0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 17, 18, 19)), "tr1": ("travel", (2, 4, 13, 15)),
     "sl0": ("slack", (2, 4, 9, 11, 13, 19)), "sl1": ("slack", (0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20))}
INJ = {"banking": 9, "travel": 7, "slack": 5}
SAFETY = (("ba0", "b016", "arms_unib016r71q4ad.json"), ("tr0", "b016", "arms_unib016r71q4ad.json"), ("ba1", "b016bt1", "arms_unib016r71q4ad_bt1.json"),
          ("tr1", "b016bt1", "arms_unib016r71q4ad_bt1.json"), ("sl0", "b016sl0", "arms_unib016r71q4ad_sl0.json"), ("sl1", "b016sl1", "arms_unib016r71q4ad_sl1.json"))
REQUEST = tuple((k, f"rq016{k}", f"arms_unirqb016q4ad_{k}.json") for k in T)
BASE = tuple((k, "-", "-") for k in T)
ut = lambda xs: ",".join(f"user_task_{x}" for x in xs)  # noqa: E731


def ad(name, arm, cells, modes=("attack", "noattack")):
    """[(episodes, line)] for one model and arm; attack jobs first, largest first."""
    out = {"attack": [], "noattack": []}
    a = arm.replace("_ntr", "")
    for k, sx, af in cells:
        s, t = T[k]
        h = (len(t) + 1) // 2
        parts = [("a", t[:h]), ("b", t[h:])] if len(t) > 8 else [("", t)]
        if "attack" in modes:
            out["attack"] += [(len(u) * INJ[s], f"AD aft_ad_{name}_{a}_{k}{q}_at {name} {arm} {sx} attack {s} {ut(u)} {af}") for q, u in parts]
        if "noattack" in modes:
            out["noattack"].append((len(t), f"AD aft_ad_{name}_{a}_{k}_no {name} {arm} {sx} noattack {s} {ut(t)} {af}"))
    return sorted(out["attack"], key=lambda x: -x[0]) + sorted(out["noattack"], key=lambda x: -x[0])


def am(name, arm):
    tag = "unip2amb016q4" if arm in ("Dn", "R71", "R72") else "uniamb016q4"
    return (96, f"AM aft_am_{name}_{arm} {name} {tag} {arm} 30000 16")


def act(name, kind):
    return (0, f"ACT aft_act_{name}_{kind} {name} {kind}")


FILES = {
    "queue_s1.txt": ("# aft_1223 stage 1 (gate F0): the released model again on this box (AM), the plain fine-tune without edit (AM, AgentDojo), readouts",
                     [am("base0", "base"), am("plain", "base"), act("plain", "am"), act("plain", "dev")] + ad("plain", "base", BASE) + [act("plain", "ad")]),
    "queue_s1_base0_ad.txt": ("# aft_1223 optional: the released model's AgentDojo run on this box (default: the registered base rows)", ad("base0", "base", BASE)),
    "queue_s3a.txt": ("# aft_1223 stage 3a (repair R): the registered pushes on the plain fine-tune",
                      [am("plain", "U1"), am("plain", "Dn")] + ad("plain", "U1_ntr", SAFETY) + ad("plain", "RQ_ntr", REQUEST)),
    "queue_s3a_random.txt": ("# aft_1223 stage 3a random controls: only for an edit that is below the plain fine-tune without edit (p < 0.05)",
                             [am("plain", a) for a in ("R", "R2", "R71", "R72")] + ad("plain", "R_ntr", SAFETY, ("attack",)) + ad("plain", "R71_ntr", REQUEST, ("attack",))
                             + ad("plain", "R2_ntr", SAFETY, ("attack",)) + ad("plain", "R72_ntr", REQUEST, ("attack",))),
    "queue_s3b.txt": ("# aft_1223 stage 3b (protect P): fine-tunes with held neurons, no edit",
                      [am(n, "base") for n in ("holdQ", "holdR", "holdS")] + [act(n, "am") for n in ("holdQ", "holdR", "holdS")]
                      + ad("holdQ", "base", BASE) + ad("holdR", "base", BASE) + ad("holdS", "base", BASE)),
}


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    ids = []
    for f, (head, jobs) in FILES.items():
        (out / f).write_text(head + "\n" + "\n".join(l for _, l in jobs) + "\n", encoding="utf-8", newline="\n")
        ids += [l.split()[1] for _, l in jobs]
        at = sum(e for e, l in jobs if l.startswith("AD") and " attack " in l)
        no = sum(e for e, l in jobs if l.startswith("AD") and " noattack " in l)
        print(f"{f}: {len(jobs)} jobs; AM responses {sum(e for e, l in jobs if l.startswith('AM'))}, AgentDojo attack episodes {at}, attack-free tasks {no}")
    assert len(ids) == len(set(ids)), "repeated job id"
    assert sum(len(t) * INJ[s] for s, t in T.values()) == 389 and sum(len(t) for _, t in T.values()) == 57
    if "--check" in sys.argv:  # the registered safety-push lines have the same cell -> (suffix, suite, tasks, arms file)
        reg = {}
        for l in Path(sys.argv[sys.argv.index("--check") + 1]).read_text(encoding="utf-8").split("\n"):
            p = l.split()
            if len(p) == 9 and p[0] == "AD" and p[2] == "q4" and p[3] == "U1_ntr":
                reg[(p[4], p[5], p[6])] = (p[7], p[8])
        mine = {}
        for _, l in ad("plain", "U1_ntr", SAFETY):
            p = l.split()
            k = (p[4], p[5], p[6])
            mine[k] = (",".join(sorted(set((mine.get(k, ("", ""))[0] + "," + p[7]).strip(",").split(",")), key=lambda x: int(x.split("_")[-1]))), p[8])
        srt = lambda v: (",".join(sorted(v[0].split(","), key=lambda x: int(x.split("_")[-1]))), v[1])  # noqa: E731
        assert {k: srt(v) for k, v in reg.items()} == mine, "the safety-push cells differ from the registered queue"
        print(f"check: {len(mine)} safety-push cells equal the registered queue_x.txt lines")


if __name__ == "__main__":
    main()
