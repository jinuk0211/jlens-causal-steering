"""Runs the jobs of queue.json one after another on cards 0-5 until all are done; needs nobody. Standard library only. (cptn_1224, 2026-12-24 KST)

A job    {"name", "cmd", "env": "Q" | "P", "cards": "big" (0, 3, 4, 5) | "any" (0-5) | "cpu", "marker": file that must exist afterwards, "after": [jobs that must have
         worked], "ended": [jobs that must have ended, worked or not], "files": [files that must exist], "wait_h": hours after which the files are
         no longer waited for, "idle": text that must not be in the command of any running process, "hours": limit}
         A job whose marker already exists before its first try counts as done.
Card     used only when no process at all is on it (nvidia-smi), so runs of others and of other sessions are never disturbed. Every program checks this again.
Tries    3 per job; a start that only found the card taken does not count. A job that runs over its limit is stopped (its own process group only).
Files    queue_state.json (what is done), QUEUE_STATUS.txt (to read), qlog/<job>.log. queue.json is read again all the time, so jobs can be added.
Stop     touch STOP_QUEUE: nothing new is started; what runs goes on.
Usage: python3 runq.py [queue.json]"""
import json, os, signal, subprocess, sys, time
from pathlib import Path

D = Path(__file__).resolve().parent
UUID = {0: "c27bc2d7", 1: "bf42d0ab", 2: "4c593ff4", 3: "d42304a4", 4: "09bbc4d6", 5: "e6c6cfdf"}
BIG = (0, 3, 4, 5)
ONLY = {int(c) for c in os.environ.get("RUNQ_CARDS", "0,1,2,3,4,5").split(",")}  # the cards this runner may use (12-28: 4,5)
BEHIND = os.environ.get("RUNQ_BEHIND")  # e.g. "srv/bc_lane.sh %d": a card is taken only when no such process runs for it any more (another queue of the user, which leaves the card empty for a moment between its jobs)
EMPTY = os.environ.get("RUNQ_EMPTY")  # e.g. "../uni/arr1228/state/empty_g%d": that queue writes 1 here when nothing is left for the card; its lane itself never ends
PY = {"Q": "/home/project-b/LJW/tau2-steer/.venv/bin/python", "P": "/home/project-b/LJW/ontoloop/.venv/bin/python"}
QF = Path(sys.argv[1]) if len(sys.argv) > 1 else D / "queue.json"
SF, ST, LOG = QF.with_name(QF.stem + "_state.json"), QF.with_name(QF.stem.upper() + "_STATUS.txt"), D / "qlog"
FAKE = os.environ.get("RUNQ_FAKE")  # for the self-test: no cards are asked


def busy():
    """cards with any process on them; None if nvidia-smi does not answer"""
    if FAKE:
        return set()
    try:
        q = subprocess.run(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid", "--format=csv,noheader"], capture_output=True, text=True, timeout=60)
        m = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=60)
        if q.returncode or m.returncode:
            return None
        b = {c for c, u in UUID.items() if u in q.stdout}
        return b | {int(l.split(",")[0]) for l in m.stdout.splitlines() if int(l.split(",")[0]) in UUID and int(l.split(",")[1]) > 600}
    except Exception:
        return None


def empty(c):
    try:
        return bool(EMPTY) and open(EMPTY % c).read().strip() == "1"
    except OSError:
        return False


def running(text):
    return subprocess.run(["pgrep", "-f", "--", text], capture_output=True).returncode == 0


def main():
    LOG.mkdir(exist_ok=True)
    state = json.load(open(SF)) if SF.exists() else {}
    for s in state.values():
        if s.get("now") == "running":  # the runner was started again
            s["now"] = "waiting"
    run, hold, t0 = {}, {}, time.time()
    free_since = {}
    say = lambda m: open(D / "lane.log", "a").write(f"{time.strftime('%F %T')} queue: {m}\n")
    say(f"runner started, pid {os.getpid()}")
    while True:
        try:
            J = json.load(open(QF))
        except Exception:
            time.sleep(5)
            continue
        for j in J:
            s = state.setdefault(j["name"], {"now": "waiting", "tries": 0})
            if s["now"] == "waiting" and not s["tries"] and "start" not in s and (D / j["marker"]).exists():
                s["now"], s["end"] = "done", "before"
        # ended runs
        for n, r in list(run.items()):
            code, j = r["p"].poll(), r["job"]
            if code is None and time.time() - r["t"] > j.get("hours", 3) * 3600:
                say(f"{n} over {j.get('hours', 3)} h, stopped")
                os.killpg(r["p"].pid, signal.SIGTERM)
                time.sleep(15)
                if r["p"].poll() is None:
                    os.killpg(r["p"].pid, signal.SIGKILL)
                code = r["p"].wait()
            if code is None:
                continue
            s, tail = state[n], open(LOG / f"{n}.log", errors="replace").read()[-3000:]
            s["min"] = round(s.get("min", 0) + (time.time() - r["t"]) / 60, 1)
            if code == 0 and (D / j["marker"]).exists():
                s["now"], s["end"] = "done", time.strftime("%H:%M")
            elif "GPU guard" in tail and time.time() - r["t"] < 600:
                s["now"], hold[n] = "waiting", time.time() + 120
            else:
                s["tries"] += 1
                s["now"], hold[n] = ("failed" if s["tries"] >= 3 else "waiting"), time.time() + 60
                s["end"] = time.strftime("%H:%M")
                s["error"] = next((l for l in reversed(tail.splitlines()) if l.strip() and "Error" in l), tail.splitlines()[-1] if tail.strip() else "")[:200]
            say(f"{n} ended with {code}: {s['now']}" + (f", tries {s['tries']}, {s['error']}" if s["now"] != "done" else f", {s['min']} min"))
            del run[n]
        # new runs, in the order of the file
        b, used = busy(), {r["card"] for r in run.values()}
        now = time.time()
        for c in UUID:  # a card counts as free only after it was empty for half a minute (another run may only be changing over)
            free_since[c] = (free_since.get(c) or now) if b is not None and c not in b and c not in used else None
        cards = [] if b is None else [c for c in (0, 3, 4, 5, 1, 2) if c in ONLY and not (BEHIND and running(BEHIND % c) and not empty(c)) and free_since[c] and (now - free_since[c] >= 30 or FAKE)]
        for j in J if not (D / "STOP_QUEUE").exists() else []:
            s = state[j["name"]]
            if s["now"] != "waiting" or hold.get(j["name"], 0) > now or not all(state.get(k, {}).get("now") == "done" for k in j.get("after", [])) or not all(state.get(k, {}).get("now") in ("done", "failed") for k in j.get("ended", [])):
                continue
            if any(not (D / x).exists() for x in j.get("files", [])) and time.time() < t0 + 3600 * j.get("wait_h", 1e6) or "idle" in j and running(j["idle"]):
                continue
            if j["cards"] == "cpu":
                if sum(r["card"] == "cpu" for r in run.values()) >= 3:
                    continue
                c = "cpu"
            else:
                ok = [c for c in cards if j["cards"] == "any" or c in BIG]
                if not ok:
                    continue
                c = ok[0]
                cards.remove(c)
            env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES="" if c == "cpu" else str(c), PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1", PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True" if j.get("env", "Q") == "Q" else "", FORK_SEQS="224" if c in BIG else "96")
            with open(LOG / f"{j['name']}.log", "a") as fh:
                fh.write(f"\n==== {time.strftime('%F %T')} card {c}\n")
                fh.flush()
                p = subprocess.Popen(f"{PY[j.get('env', 'Q')]} -u {j['cmd']}", shell=True, cwd=D, env=env, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
            run[j["name"]] = {"p": p, "job": j, "card": c, "t": time.time()}
            s["now"], s["start"], s["card"] = "running", time.strftime("%H:%M"), c
            say(f"{j['name']} started on {'cpu' if c == 'cpu' else 'GPU ' + str(c)}")
        json.dump(state, open(str(SF) + ".tmp", "w"), indent=1)
        os.replace(str(SF) + ".tmp", SF)
        left = [j["name"] for j in J if state[j["name"]]["now"] in ("waiting", "running")]
        dead = {j["name"] for j in J if state[j["name"]]["now"] == "failed"}
        while True:  # jobs that can never start, because something they need has failed
            more = {j["name"] for j in J if j["name"] not in dead and state[j["name"]]["now"] == "waiting" and dead & set(j.get("after", []))}
            if not more:
                break
            for n in more:
                state[n]["now"], state[n]["error"] = "failed", "needs a failed job"
            dead |= more
        with open(str(ST) + ".tmp", "w") as fh:
            fh.write(f"{time.strftime('%F %T')}  done {sum(state[j['name']]['now'] == 'done' for j in J)} of {len(J)}, running {len(run)}, failed {len(dead)}\n")
            for j in J:
                s = state[j["name"]]
                fh.write(f"{s['now']:8s} {j['name']:16s} {s.get('start', ''):6s}{s.get('end', '') if s['now'] in ('done', 'failed') else '':6s}{'GPU ' + str(s['card']) if s.get('card') not in (None, 'cpu') else s.get('card', '') or '':6s} {str(s.get('min', '')) + ' min' if 'min' in s else '':10s}{s.get('error', '') if s['now'] != 'done' else ''}\n")
        os.replace(str(ST) + ".tmp", ST)
        if not left and not run:
            say(f"all jobs ended: {sum(state[j['name']]['now'] == 'done' for j in J)} done, {len(dead)} failed, {(time.time() - t0) / 3600:.1f} h")
            break
        time.sleep(1 if FAKE else 10)


if __name__ == "__main__":
    main()
