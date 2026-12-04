"""H3-C pool.py patch v2 (anchored; every anchor must match exactly once).  Usage: python patch_pool_h3.py <pool.py>.

h3_<base> for base in detect/jlens/caa/sadi/iti/austeer = intervention(<base>) unchanged (same artifacts, trigger, strengths),
Claude Haiku user (USER_LLM), no agent max_time, seed 300, never skipped on "detect never fired", needs FIT_DONE.
Per-task GPU affinity (h-04, 11-17 18:1x): greedy decoding is deterministic per GPU but not across GPU 5 / GPU 2, so all
h3 units of a task run on the GPU that took the task first (claims/gpu_<domain>_<task>.json, created atomically with the
GPU index + UUID); workers take their own GPU's tasks first, then unowned ones, never another GPU's.  Per-unit run
metadata (GPU index + UUID, worker, start / end) goes to pilot/h3_runs/<unit>.jsonl.  Existing conditions are unchanged."""

import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()


def sub(old, new):
    global text
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"anchor matched {n} times: {old[:80]!r}")
    text = text.replace(old, new)


sub('DETECT_LIKE = ("detect", "fitx", "hdetect")\n',
    'DETECT_LIKE = ("detect", "fitx", "hdetect")\n'
    '# H3-C (h-04, user-approved 11-17 17:42, PLAN.md H3-C): h3_<base> = the <base> intervention unchanged (same artifacts,\n'
    '# trigger, strengths) with the Claude Haiku user and no agent max_time; never skipped on "detect never fired".\n'
    '# Greedy decoding is deterministic per GPU but differs between GPU 5 and GPU 2, so every h3 unit of a task runs on the\n'
    '# GPU that owns the task (claims/gpu_<domain>_<task>.json); pairs then match up to the first steered turn via\n'
    '# same-GPU determinism + the Haiku proxy reply cache\n'
    'H3 = ("h3_detect", "h3_jlens", "h3_caa", "h3_sadi", "h3_iti", "h3_austeer")\n'
    'USER_LLM.update({c: HAIKU_USER for c in H3})\n')

sub('STRENGTH = {"sadi": 10.0, "iti": 10.0, "austeer": 20.0}  # middle of each validation grid\n',
    'def h3_owner(d: str, t: str, claims: Path) -> dict | None:\n'
    '    try:\n'
    '        return json.loads((claims / f"gpu_{d}_{t}.json").read_text())\n'
    '    except (FileNotFoundError, json.JSONDecodeError):\n'
    '        return None\n'
    '\n'
    '\n'
    'def h3_order(ready: list, claims: Path, gpu: str) -> list:\n'
    '    """h3 units of tasks this GPU owns first (queue order), then everything else; another GPU\'s tasks are dropped."""\n'
    '    keyed = []\n'
    '    for u in ready:\n'
    '        if u[2] in H3 and (claims / f"gpu_{u[0]}_{u[1]}.json").exists():\n'
    '            owner = h3_owner(u[0], u[1], claims)\n'
    '            if owner is None or owner.get("gpu") != gpu:\n'
    '                continue\n'
    '            keyed.append((0, u))\n'
    '        else:\n'
    '            keyed.append((1, u))\n'
    '    return [u for _, u in sorted(keyed, key=lambda x: x[0])]\n'
    '\n'
    '\n'
    'def h3_take(u: tuple, claims: Path, gpu: str, uuid: str, worker: str) -> bool:\n'
    '    """True when this GPU owns the unit\'s task, taking it if nobody has (the owner file is hard-linked into place\n'
    '    complete, so the first GPU wins atomically)."""\n'
    '    if u[2] not in H3:\n'
    '        return True\n'
    '    path = claims / f"gpu_{u[0]}_{u[1]}.json"\n'
    '    if not path.exists():\n'
    '        tmp = claims / f".gpu_{u[0]}_{u[1]}.{worker}.{os.getpid()}"\n'
    '        tmp.write_text(json.dumps({"gpu": gpu, "uuid": uuid, "worker": worker, "time": time.strftime("%m-%d %H:%M:%S")}))\n'
    '        try:\n'
    '            os.link(tmp, path)\n'
    '        except FileExistsError:\n'
    '            pass\n'
    '        finally:\n'
    '            tmp.unlink()\n'
    '    owner = h3_owner(u[0], u[1], claims)\n'
    '    return owner is not None and owner.get("gpu") == gpu and owner.get("uuid") == uuid\n'
    '\n'
    '\n'
    'def h3_record(u: tuple, gpu: str, uuid: str, worker: str, **extra) -> None:\n'
    '    if u[2] not in H3:\n'
    '        return\n'
    '    runs = PILOT / "h3_runs"\n'
    '    runs.mkdir(exist_ok=True)\n'
    '    with (runs / f"{unit_name(u)}.jsonl").open("a") as fh:\n'
    '        fh.write(json.dumps({"unit": unit_name(u), "gpu": gpu, "uuid": uuid, "worker": worker, "host": socket.gethostname(),\n'
    '                             "pid": os.getpid(), "time": time.strftime("%m-%d %H:%M:%S"), **extra}) + "\\n")\n'
    '\n'
    '\n'
    'STRENGTH = {"sadi": 10.0, "iti": 10.0, "austeer": 20.0}  # middle of each validation grid\n')

sub('def intervention(cond: str) -> dict:\n    base, _seed = d7s_split(cond)\n',
    'def intervention(cond: str) -> dict:\n'
    '    if cond in H3:\n'
    '        return intervention(cond[len("h3_"):])\n'
    '    base, _seed = d7s_split(cond)\n')

sub('    if d7s_split(c)[0] is not None:\n        return "ready" if D7S_SPEC.exists() else "blocked"\n',
    '    if d7s_split(c)[0] is not None:\n        return "ready" if D7S_SPEC.exists() else "blocked"\n'
    '    if c in H3:\n'
    '        return "ready" if (ART / "FIT_DONE").exists() else "blocked"\n')

sub('        ready = [u for u in todo if states[u] == "ready"]\n',
    '        gpu = os.environ.get("CUDA_VISIBLE_DEVICES", "")\n'
    '        ready = h3_order([u for u in todo if states[u] == "ready"], claims, gpu)\n')

sub('            except FileExistsError:\n                continue\n            (claims / unit_name(u) / "owner")',
    '            except FileExistsError:\n                continue\n'
    '            if not h3_take(u, claims, gpu, uuid, args.worker):\n'
    '                shutil.rmtree(claims / unit_name(u), ignore_errors=True)\n'
    '                continue\n'
    '            (claims / unit_name(u) / "owner")')

sub('        note(f"start {unit_name(unit)}")\n',
    '        note(f"start {unit_name(unit)}")\n'
    '        h3_record(unit, gpu, uuid, args.worker, event="start")\n')

sub('        note(f"{\'done\' if ok else \'FAILED\'} {unit_name(unit)} {(time.time() - started) / 60:.1f} min")\n',
    '        note(f"{\'done\' if ok else \'FAILED\'} {unit_name(unit)} {(time.time() - started) / 60:.1f} min")\n'
    '        h3_record(unit, gpu, uuid, args.worker, event="done" if ok else "failed",\n'
    '                  minutes=round((time.time() - started) / 60, 2))\n')

path.write_text(text)
print("patched", path)
