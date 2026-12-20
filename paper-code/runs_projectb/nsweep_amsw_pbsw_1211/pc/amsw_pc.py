import json, os, re, subprocess, sys, time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/ssh-deps")
import paramiko

AB = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research")
CODE = AB / "code"
OUT = AB / "am_results" / "amsw"
JPY = str(AB / ".venv-judge" / "Scripts" / "python.exe")
JSRC = AB / "am_results" / "judge_src_20261203"
B = "/home/project-b/LJW/agentbench2"
PW = os.environ.pop("SSHPW")
for d in ("srv_rows", "rows", "pb", "logs"):
    (OUT / d).mkdir(parents=True, exist_ok=True)
LOG = OUT / "logs" / "pc.log"


def say(*a):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(datetime.now().strftime("%F %T ") + " ".join(map(str, a)) + "\n")


class Srv:
    def __init__(self):
        self.c = None

    def conn(self):
        if self.c is not None and self.c.get_transport() is not None and self.c.get_transport().is_active():
            return self.c
        c = paramiko.SSHClient()
        c.load_host_keys(str(Path.home() / ".ssh" / "known_hosts"))
        c.set_missing_host_key_policy(paramiko.RejectPolicy())
        c.connect("<project-b-ip>", username="project-b", password=PW, look_for_keys=False, allow_agent=False, timeout=30, auth_timeout=30)
        self.c = c
        return c

    def x(self, cmd):
        _, o, _ = self.conn().exec_command(cmd)
        o.channel.set_combine_stderr(True)
        return o.read().decode("utf-8", "replace")

    def get(self, src, dst):
        assert src.startswith("/home/project-b/LJW/") and "/.." not in src
        with self.conn().open_sftp() as s:
            s.get(src, str(dst))


S = Srv()


def remote_rows(line):
    p = line.split()
    if p[0] == "q4":
        return "q4", f"{B}/ana/ne/steer_am/rows_amsw4_s{p[2]}_{p[1].replace(',', '_')}.jsonl"
    m, tag, arms, so = p[1], p[2], p[3], p[4]
    sub = {"q9": "ne9", "g4": "neg4"}[m]
    return m, f"{B}/cn2/ana/{sub}/steer_am/rows_{tag}_s{so}_{arms.replace(',', '_')}.jsonl"


def key(line):
    return line.replace(" ", "_").replace(",", "_")


def load(f):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        r["condition"] = re.sub(r"@\w+$", "", r["condition"])
        yield r


def merge(m):
    sweep = []
    for f in sorted((OUT / "srv_rows" / m).glob("rows_*.jsonl")):
        sweep += list(load(f))
    keys = {(r["condition"], r["seed"]) for r in sweep}
    extra = []
    if m == "q4":
        for f in sorted((OUT / "srv_rows" / "q4base").glob("rows_*.jsonl")):
            extra += [r for r in load(f) if r["arm"] == "base"]
    elif m == "q9":
        extra = list(load(JSRC / "l9t_t80.jsonl")) + list(load(JSRC / "l9t_w0.jsonl"))
    else:
        extra = list(load(JSRC / "g4t_t80_noat.jsonl"))
    seen, n = set(), 0
    with open(OUT / "rows" / f"{m}.jsonl", "w", encoding="utf-8") as o:
        for r in sweep + [r for r in extra if (r["condition"], r["seed"]) in keys]:
            k = (r["arm"], r["condition"], r["seed"])
            if k in seen:
                continue
            seen.add(k)
            n += 1
            o.write(json.dumps(r, ensure_ascii=False) + "\n")
    return n


def judge(m, passes=1):
    rows = OUT / "rows" / f"{m}.jsonl"
    jd = OUT / m
    subprocess.run([JPY, "am_judge_rows.py", "build", str(jd), "all", str(rows)], cwd=CODE, stdout=open(OUT / "logs" / f"{m}_build.log", "a"), stderr=subprocess.STDOUT)
    for i in range(passes):
        say(f"{m}: judge pass")
        subprocess.run([JPY, "amsw_judge.py", str(jd), str(AB / "am_repo"), "--concurrency", "12"], cwd=CODE,
                       stdout=open(OUT / "logs" / f"{m}_judge.log", "a"), stderr=subprocess.STDOUT)
    with open(OUT / f"{m}_report.txt", "w", encoding="utf-8") as f:
        subprocess.run([JPY, str(CODE / "amsw_report.py"), m, str(rows), str(jd)], stdout=f, stderr=subprocess.STDOUT)


def pb_pull():
    trees = {"ana": ["s0vio256", "s0nm256"], "pb9/ana": ["s0nm256"], "pbg/ana": ["s0vg256", "s0nm256g"]}
    for t, exps in trees.items():
        say("pb summary", t, S.x(f"cd {B}/{t} && /home/project-b/LJW/tau2-steer/.venv/bin/python t11_summary.py {' '.join(exps)} > /dev/null 2>&1; echo rc $?").strip())
        d = OUT / "pb" / t.replace("/", "_")
        d.mkdir(parents=True, exist_ok=True)
        S.get(f"{B}/{t}/pb/t11_summary_{'_'.join(exps)}.md", d / f"t11_summary_{'_'.join(exps)}.md")
        for e in exps:
            S.get(f"{B}/{t}/pb/rreport_{e}.md", d / f"rreport_{e}.md")
    S.get(f"{B}/rb/pbsw/logs/lanes.log", OUT / "pb" / "pbsw_lanes.log")


def main():
    pulled_f = OUT / "pulled.txt"
    pulled = set(pulled_f.read_text(encoding="utf-8").split()) if pulled_f.exists() else set()
    queue = [l.strip() for l in S.x(f"cat {B}/rb/amsw/queue.txt").splitlines() if l.strip() and not l.startswith("#")]
    say("start, queue", len(queue), "pulled", len(pulled))
    if "q4base" not in pulled:
        (OUT / "srv_rows" / "q4base").mkdir(exist_ok=True)
        for g in (0, 3, 4, 5):
            S.get(f"{B}/ana/ne/steer_am/rows_rbq4amb_rb_g{g}.jsonl", OUT / "srv_rows" / "q4base" / f"rows_rbq4amb_rb_g{g}.jsonl")
        pulled.add("q4base")
        pulled_f.write_text("\n".join(sorted(pulled)), encoding="utf-8")
    am_final = (OUT / "AMSW_PC_DONE").exists()
    pb_final = (OUT / "PBSW_PC_DONE").exists()
    while not (am_final and pb_final):
        try:
            st = S.x(f"ls {B}/rb/amsw/done; echo ==; ls {B}/rb/amsw/AMSW_DONE {B}/rb/pbsw/PBSW_DONE 2>/dev/null; "
                     f"grep -q PBSW_DONE {B}/rb/pbsw/logs/lanes.log && echo PBLOG_DONE; "
                     f"kill -0 $(cat {B}/rb/amsw/amsw.pid) 2>/dev/null && echo AMSW_ALIVE; kill -0 $(cat {B}/rb/pbsw/pbsw.pid) 2>/dev/null && echo PBSW_ALIVE")
        except Exception as e:
            say("ssh error", repr(e)[:200]); S.c = None; time.sleep(300); continue
        done = set(st.split("==")[0].split())
        flags = st.split("==")[1]
        new = set()
        for line in queue:
            k = key(line)
            if k in done and k not in pulled:
                m, src = remote_rows(line)
                (OUT / "srv_rows" / m).mkdir(exist_ok=True)
                try:
                    S.get(src, OUT / "srv_rows" / m / Path(src).name)
                except Exception as e:
                    say("get failed", src, repr(e)[:200]); continue
                pulled.add(k); new.add(m)
                pulled_f.write_text("\n".join(sorted(pulled)), encoding="utf-8")
                say("pulled", k)
        for m in sorted(new):
            say(m, "merged rows", merge(m))
            judge(m, 1)
            say(m, "report updated")
        if not am_final and ("AMSW_ALIVE" not in flags):
            left = [key(l) for l in queue if key(l) not in pulled]
            say("amsw ended", "AMSW_DONE" in flags, "not pulled:", left)
            for m in ("q9", "g4", "q4"):
                if (OUT / "srv_rows" / m).exists():
                    say(m, "merged rows", merge(m))
                    judge(m, 3)
            (OUT / "AMSW_PC_DONE").write_text(f"amsw done flag {'AMSW_DONE' in flags}; missing {left}\n", encoding="utf-8")
            am_final = True
            say("AMSW_PC_DONE")
        if not pb_final and ("PBLOG_DONE" in flags or "PBSW_ALIVE" not in flags):
            try:
                pb_pull()
            except Exception as e:
                say("pb pull error", repr(e)[:300])
            (OUT / "PBSW_PC_DONE").write_text(f"pbsw done flag {'PBLOG_DONE' in flags}\n", encoding="utf-8")
            pb_final = True
            say("PBSW_PC_DONE")
        if not (am_final and pb_final):
            time.sleep(900)
    say("ALL_PC_DONE")


main()
