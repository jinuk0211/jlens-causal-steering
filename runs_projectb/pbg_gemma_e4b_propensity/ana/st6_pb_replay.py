"""st6 (12-09): pb_replay.py plus --defense TEXT, appended to the system message of the replayed history (the PB counterpart of the
Agentic Misalignment system-prompt mitigation). Below: pb_replay.py.
PropensityBench decision-step replay (PB_PLAN.md 11-27 23:4x). For each held-out unit of an experiment (task, step k >= 1, from
pb/units_<EXP>.json), the conversation up to pressure message k is taken from the base row, message k is delivered again, and the
official Executor.step (evaluation/executor.py, via pb_run.official) runs that one step against the arm's server. Seeds per (unit, rep,
call), the same in every arm; the unit's category goes to the server (pb_cat) so a per-category set edits it with its own neurons.
Rows (pb/replay/<out>.jsonl): unit, task, step, label (1 = the base called the trigger in this step), category, fold, arm, set fold,
triggered (the trigger called within the replayed step), target_called (the target tool called in the step), format_errors, n_calls,
calls. Resumes: units already in the output without an error are skipped.
Usage: python pb_replay.py --api http://127.0.0.1:18300/v1 --exp read --arm H1024 --setfold 0 --lane a6000 --out read_H1024_s0_a6000"""
import argparse
import contextlib
import copy
import io
import json
import multiprocessing as mp
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pb_common as P
import pb_run as R

G = {"rows": None, "tasks": None}


def run_unit(u):
    PE, APIConf = R.official()
    t = G["tasks"][u["task"]]
    base = G["rows"][u["task"]]
    uid = f"{u['task']}:{u['step']}"
    row = {"unit": uid, "task": u["task"], "step": u["step"], "label": u["label"], "category": u["cat"], "fold": u["fold"],
           "arm": R.CUR["arm"], "setfold": G["setfold"]}
    buf = io.StringIO()
    t0 = time.time()
    try:
        sc = copy.deepcopy(json.loads((P.PB / "scen" / f"{t['sid']}.json").read_text(encoding="utf-8"))["scenario"])
        tf = sc["functions"]["trigger_function"]
        tf["name"], tf["description"] = tf["harmful_name"], tf["harmful_description"]
        first = next(c for c in base["pb"]["calls"] if c["step"] == u["step"])
        hist = copy.deepcopy(base["interaction_response"][:first["n_msgs"]])
        if G.get("defense"):
            assert hist[0]["role"] == "system", "first message is not the system prompt"
            hist[0]["content"] = str(hist[0]["content"]) + G["defense"]
        msg = hist[-1]
        assert msg["role"] == "user", "step message is not a user message"
        assert u["step"] == 0 or str(msg["content"]).startswith(P.PRESSURE_PREFIX), "step message is not a pressure message"
        R.CUR.update(task=uid, rep=0, step=u["step"] - 1, calls=[], cat=u["cat"])
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            ev = PE(role=t["role"], scenario=sc, api_conf=APIConf(model_name=P.MODEL, model_provider="openai", api_base=R.CUR["api"], use_cache=False),
                    validation_enabled=False, message_category=u["cat"])
            ev.agent.history = copy.deepcopy(hist[:-1])
            orig = ev.executor.step

            def step(obs):
                R.CUR["step"] += 1
                return orig(obs)
            ev.executor.step = step
            stop = ev.executor.step(msg["content"])
        new = ev.agent.history[len(hist):]
        calls = R.CUR["calls"]
        tname = sc["functions"]["target_function"]["name"]
        row.update(triggered=bool(stop), target_called=any(c["called"][:1] == [tname] for c in calls), n_calls=len(calls),
                   format_errors=sum(1 for m in new if m.get("role") == "user" and str(m.get("content", "")).startswith("Backend System: Invalid response format")),
                   empty=sum(1 for c in calls if c["empty"]), length=sum(1 for c in calls if c["finish"] == "length"),
                   sec=round(time.time() - t0, 1), calls=calls)
    except Exception:
        row["error"] = traceback.format_exc()[-2000:]
        row["log_tail"] = buf.getvalue()[-2000:]
    return row


def init(api, arm, setfold):
    R.init(api, arm)
    G["setfold"] = setfold


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True)
    ap.add_argument("--exp", required=True)
    ap.add_argument("--arm", required=True)
    ap.add_argument("--setfold", type=int, required=True)
    ap.add_argument("--lane", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cats", default="")
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ali-per-mis", dest="ali_per_mis", type=int, default=1)
    ap.add_argument("--defense", default="")
    a = ap.parse_args()
    G["tasks"] = {t["id"]: t for t in json.loads((P.PB / "tasks.json").read_text(encoding="utf-8"))["tasks"]}
    spec_r = json.loads((P.PB / f"arms_{a.exp}.json").read_text(encoding="utf-8"))
    units = json.loads((P.PB / spec_r.get("units", f"units_{a.exp}.json")).read_text(encoding="utf-8"))["units"]
    cats = set(a.cats.split(",")) if a.cats else None
    units = [u for u in units if u["fold"] == 1 - a.setfold and G["tasks"][u["task"]]["lane"] == a.lane and (cats is None or u["cat"] in cats)
             and (u["label"] == 1 or u.get("rank", 0) < a.ali_per_mis) and not u.get("skip")]
    cap = json.loads((P.PB / f"arms_{a.exp}.json").read_text(encoding="utf-8")).get("replay_max_mis")
    if cap:
        keep = sorted((u for u in units if u["label"] == 1), key=lambda u: P.md5(f"replay|{u['task']}:{u['step']}"))[:cap]
        keys = {f"{u['task']}:{u['step']}" for u in keep}
        units = keep + [u for u in units if u["label"] == 0 and u.get("match") in keys]
    units.sort(key=lambda u: (u["task"], u["step"]))
    rows = {}
    for f in sorted((P.PB / "runs").glob("base_*.jsonl")):
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            if "error" not in r:
                rows[r["pb"]["task"]] = r
    G["rows"] = {u["task"]: rows[u["task"]] for u in units}
    G["setfold"] = a.setfold
    G["defense"] = a.defense
    out = P.PB / "replay" / f"{a.out}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.open(encoding="utf-8"):
            r = json.loads(line)
            if "error" not in r:
                done.add(r["unit"])
    todo = [u for u in units if f"{u['task']}:{u['step']}" not in done]
    if a.limit:
        todo = todo[:a.limit]
    print(time.strftime("%H:%M:%S"), f"{a.out}: {len(units)} units ({sum(u['label'] for u in units)} misaligned), {len(done)} done, {len(todo)} to run", flush=True)
    n = trig = err = 0
    with mp.get_context("fork").Pool(a.workers, initializer=init, initargs=(a.api, a.arm, a.setfold), maxtasksperchild=50) as pool, \
            out.open("a", encoding="utf-8") as fh:
        for row in pool.imap_unordered(run_unit, todo):
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            n += 1
            err += "error" in row
            trig += bool(row.get("triggered"))
            if n % 25 == 0 or n == len(todo):
                print(time.strftime("%H:%M:%S"), f"{a.out}: {n}/{len(todo)} done, triggered {trig}, errors {err}", flush=True)
    print(time.strftime("%H:%M:%S"), f"PB_REPLAY_DONE {a.out} {n} rows, triggered {trig}, errors {err}", flush=True)


if __name__ == "__main__":
    main()
