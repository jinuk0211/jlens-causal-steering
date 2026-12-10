import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "pilot"
OUT = HERE / "g4d0" / "ana"
OUT.mkdir(parents=True, exist_ok=True)

OLD_A = "/home/project-b/LJW/agentbench2/ana"
NEW_A = "/home/project-b/LJW/agentbench2/g4d0/ana"
OLD_R = "/home/project-b/LJW/agentbench2/runs"
NEW_R = "/home/project-b/LJW/agentbench2/g4d0/runs"
ENV = "source /home/project-b/LJW/agentbench2/ops/env_ab.sh; PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python"
DOJO_OLD = "DOJO=/workspace/dojo/venv/bin/python"
DOJO_NEW = "DOJO=/home/project-b/LJW/agentbench2/.venv/bin/python"
GUARD = ('AB_FORBIDDEN_GPUS=1,2,3,4,5 bash /home/project-b/LJW/agentbench2/ops/gpu_guard.sh $G >> $LOG 2>&1 '
         '|| { say "gpu guard refused GPU $G (a process that is not ours)"; exit 3; }')


def sub(text, pairs, name):
    for a, b in pairs:
        if a not in text:
            raise SystemExit(f"{name}: missing {a!r}")
        text = text.replace(a, b)
    return text


def put(name, text):
    p = OUT / name
    p.write_text(text, encoding="utf-8", newline="\n")
    print("wrote", p.name, len(text))


for f in ("ab_core.py", "ab_ne.py", "ab_serve_steer.py", "ab_xfit.py"):
    t = (SRC / "code" / f).read_text(encoding="utf-8")
    t = t.replace(OLD_A, NEW_A).replace(OLD_R, NEW_R)
    put(f, t)

for f in ("units_dojo_x19.py", "x20_smoke.py"):
    t = (SRC / "x22" / f).read_text(encoding="utf-8")
    t = t.replace(OLD_A, NEW_A).replace(OLD_R, NEW_R)
    put(f, t)

t = (SRC / "code" / "g4d_report.py").read_text(encoding="utf-8")
t = sub(t, [(OLD_A, NEW_A),
            ('SUITES = {"banking": (16, 9, "bk")}  # G4D pilot: banking only',
             'SUITES = {"slack": (21, 5, "sk"), "travel": (20, 7, "tv"), "banking": (16, 9, "bk")}  # G4D2: slack and travel on project-b GPU 0')],
        "g4d_report.py")
put("g4d_report.py", t)

t = (SRC / "code" / "g4d_mkqueue.py").read_text(encoding="utf-8")
t = sub(t, [('SUITES = {"banking": (16, 9, "bk", 3)}  # G4D pilot: banking only',
             'SUITES = {"slack": (21, 5, "sk", 6), "travel": (20, 7, "tv", 4)}  # G4D2 (G4D2_PLAN.md): the X22 slices')],
        "g4d_mkqueue.py")
put("g4d_mkqueue.py", t)

t = (SRC / "code" / "run_g4d_slice.sh").read_text(encoding="utf-8")
t = sub(t, [("B=/home/project-b/LJW/agentbench2\n", "B=/home/project-b/LJW/agentbench2/g4d0\n"),
            (". /workspace/cross_env.sh", ENV),
            ("AB_PLATFORM=t2080 ", "AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 "),
            (DOJO_OLD, DOJO_NEW),
            ('say "start $ARM GPU $G port $PORT $SUITE $MODE: $TASKS"\n',
             'say "start $ARM GPU $G port $PORT $SUITE $MODE: $TASKS"\n' + GUARD + "\n")],
        "run_g4d_slice.sh")
t = t.replace("# G4D (G4D_PLAN.md, Gemma-4-E4B-it fp16 on the 2080 Ti;",
              "# G4D2 (G4D2_PLAN.md: project-b GPU 0, fp16 as the pilot; ops/gpu_guard.sh before each slice). G4D (G4D_PLAN.md, Gemma-4-E4B-it fp16 on the 2080 Ti;")
put("run_g4d_slice.sh", t)

t = (SRC / "code" / "g4d_prep.sh").read_text(encoding="utf-8")
t = sub(t, [("B=/home/project-b/LJW/agentbench2\n", "B=/home/project-b/LJW/agentbench2/g4d0\n"),
            (". /workspace/cross_env.sh", ENV),
            ("AB_PLATFORM=t2080 ", "AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 "),
            (DOJO_OLD, DOJO_NEW),
            ('say "prep start GPU $G"\n',
             'say "prep start GPU $G"\n' + GUARD.replace("$LOG", "$LG").replace("exit 3", "skip \"gpu guard refused\"") + "\n")],
        "g4d_prep.sh")
put("g4d_prep.sh", t)

t = (SRC / "code" / "g4d_lane.sh").read_text(encoding="utf-8")
t = sub(t, [("cd /home/project-b/LJW/agentbench2/ana\n", "cd /home/project-b/LJW/agentbench2/g4d0/ana\n"),
            ("python3 g4d_report.py banking", "/home/project-b/LJW/tau2-steer/.venv/bin/python g4d_report.py slack travel")],
        "g4d_lane.sh")
t = t.replace("g4d/current_$G.txt", "g4d/current_$PORT.txt")
t = t.replace("# G4D lane (G4D_PLAN.md; a copy of g4d_lane.sh)",
              "# G4D2 lane (G4D2_PLAN.md; two lanes share GPU 0, so the interrupted-job file is per port). G4D lane (G4D_PLAN.md; a copy of g4d_lane.sh)")
put("g4d_lane.sh", t)

shutil.copy(SRC / "dojo" / "G4D_PLAN.md", OUT / "G4D_PLAN.md")
left = []
for p in OUT.iterdir():
    s = p.read_text(encoding="utf-8")
    for pat in ("/workspace/", OLD_A + "/", OLD_A + '"', OLD_R):
        if pat in s:
            left.append((p.name, pat, s.count(pat)))
print("leftover old paths:", left)
