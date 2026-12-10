"""F-run pool v4.11 on top of v4.10 (anchored; scheduling only, no decision change, h-04 11-18 10:3x): GPU 2's phase-E order is
chosen at every claim to lower the projected makespan instead of staying non-FF-first.
  remaining_hours(): FF / non-FF worker-hours of the ready + claimed F units (per-condition mean minutes from pilot/h3_runs,
    per-method then global mean as fallback; cached 5 min).
  gpu2_ff_now(): compares the two static allocations of the remaining work -
    keep   = max(FF h / GPU-5 FF slots, non-FF h / (GPU-5 spare processes + GPU-2 processes)),
    switch = max(FF h / (GPU-5 FF slots + 1), non-FF h / GPU-5 spare processes)
    and prefers FF on GPU 2 only when switch < keep.  (A plain "FF finishes later -> take FF" test would flip GPU 2 to FF while
    the non-FF backlog is still larger than one spare GPU-5 process can clear, which lengthens the makespan.)
  In FF mode the GPU-2 ready list is: phase-S units (priority kept), then the phase-E FF units (CAST first); phase-E non-FF units
  are left out, so a worker refused by the exclusive-FF rule waits for the other GPU-2 process instead of starting another
  non-FF unit (otherwise the two processes alternate non-FF units and FF never starts).  The mode change is logged per worker.
Usage: python patch_pool_f411.py <pool.py>"""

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


sub('def main() -> int:\n', '''_MEAN = {"t": 0.0, "m": {}}


def cond_minutes() -> dict:
    """Per-condition mean unit minutes from pilot/h3_runs done records (cached 5 min)."""
    if time.time() - _MEAN["t"] < 300:
        return _MEAN["m"]
    acc = {}
    for f in (PILOT / "h3_runs").glob("*.jsonl"):
        try:
            for line in f.open():
                e = json.loads(line)
                if e.get("event") == "done" and e.get("minutes") is not None:
                    acc.setdefault(e["unit"].split("_", 2)[2], []).append(float(e["minutes"]))
        except (OSError, ValueError):
            continue
    _MEAN.update(t=time.time(), m={c: sum(v) / len(v) for c, v in acc.items()})
    return _MEAN["m"]


def remaining_hours(todo, states) -> tuple:
    """(FF, non-FF) worker-hours of the ready + claimed F-run units."""
    m = cond_minutes()
    glob = sum(m.values()) / len(m) if m else 10.0
    by_method = {}
    for c, v in m.items():
        by_method.setdefault(f_split(c)[0], []).append(v)
    ff = non = 0.0
    for u in todo:
        if states.get(u) not in ("ready", "claimed") or not u[2].startswith("f_"):
            continue
        meth = f_split(u[2])[0]
        w = m.get(u[2]) or (sum(by_method[meth]) / len(by_method[meth]) if meth in by_method else glob)
        if is_ff(u):
            ff += w
        else:
            non += w
    return ff / 60, non / 60


def gpu2_ff_now(ff_h: float, non_h: float) -> bool:
    """h-04 10:3x: GPU 2 prefers phase-E FF (exclusive, 1 slot) when that lowers the projected makespan."""
    ff_other = FF_SLOTS.get("5", 2)
    spare = max(MAX_PROCS.get("5", 3) - ff_other, 0)
    keep = max(ff_h / ff_other, non_h / max(spare + MAX_PROCS.get("2", 2), 1))
    switch = max(ff_h / (ff_other + 1), non_h / spare if spare else float("inf"))
    return switch < keep


ARM_ORDER = ("detect", "caa", "austeer", "mera", "sadi", "iti", "cast")  # h-04 10:4x: complete whole phase-E arms early


def arm_rank(u: tuple) -> int:
    m = "detect" if u[2] == "f_detect" else f_split(u[2])[0]
    return ARM_ORDER.index(m) if m in ARM_ORDER else len(ARM_ORDER)


def order_phase_e(ready: list, gpu: str) -> list:
    """Phase-S units keep their order and come first; phase-E units are ordered by arm (ARM_ORDER, stable, so retail / airline
    stay interleaved inside an arm) within the GPU's FF / non-FF grouping (GPU 5: FF arms first; GPU 2: non-FF arms first)."""
    s = [u for u in ready if not phase_rank(u)]
    e = [u for u in ready if phase_rank(u)]
    ff = sorted([u for u in e if is_ff(u)], key=arm_rank)
    non = sorted([u for u in e if not is_ff(u)], key=arm_rank)
    if gpu in FF_EXCLUSIVE:
        return s + non + ff
    if gpu in FF_FIRST:
        return s + ff + non
    return s + sorted(e, key=arm_rank)


def gpu2_phase_e(ready: list, todo, states) -> tuple:
    """(ready list, FF mode, FF h, non-FF h) for an FF_EXCLUSIVE GPU (see the module notes)."""
    e_ff = [u for u in ready if phase_rank(u) and is_ff(u)]
    if not e_ff:
        return ready, False, None, None
    ffh, nonh = remaining_hours(todo, states)
    if not gpu2_ff_now(ffh, nonh):
        return ready, False, ffh, nonh
    return [u for u in ready if not phase_rank(u)] + e_ff, True, ffh, nonh


def main() -> int:
''')

sub('''        ready = sorted(gpu_order(h3_order([u for u in todo if states[u] == "ready"], claims, gpu), gpu), key=phase_rank)
''', '''        ready = sorted(gpu_order(h3_order([u for u in todo if states[u] == "ready"], claims, gpu), gpu), key=phase_rank)
        ready = order_phase_e(ready, gpu)
        if gpu in FF_EXCLUSIVE:
            ready, ff_mode, ffh, nonh = gpu2_phase_e(ready, todo, states)
            if ffh is not None and ff_mode != last_ff_mode:
                note(f"GPU {gpu} phase-E order: {'FF first (non-FF phase-E left out)' if ff_mode else 'non-FF first'} "
                     f"(remaining FF {ffh:.1f} h, non-FF {nonh:.1f} h)")
                last_ff_mode = ff_mode
''')

sub('''    while True:
        if (PILOT / "STOP").exists() or (PILOT / f"STOP_{args.worker}").exists():
            note("STOP file, exiting")
            return 0
        todo = units()''', '''    last_ff_mode = None
    while True:
        if (PILOT / "STOP").exists() or (PILOT / f"STOP_{args.worker}").exists():
            note("STOP file, exiting")
            return 0
        todo = units()''')

path.write_text(text)
print("patched", path)
