"""F-run pool.py patch v4 on top of v3 (anchored; every anchor must match exactly once).
Usage: python patch_pool_f.py <pool.py> [full-forward methods, default "sadi"].

F-run (h-04; user decision 11-17 19:35; PLAN.md F-run): the six official baselines as published - always on (no J-lens trigger,
no boundary gate), each method's own generation scope (CAST its own condition gate, MERA its own abstention); layer,
official_options and the strength grid come from the official manifest; artifacts from artifacts/.  f_detect = detect.
Haiku user, no agent max_time, seed 300.  Per-task GPU affinity and per-unit run metadata extend to every f_* condition.
The SADI slot becomes a full-forward slot: units of a method in F_FULL_FORWARD (backend option F: one full-prompt forward on
active turns) hold one of FF_SLOTS[gpu] slots.  Existing conditions are unchanged."""

import sys
from pathlib import Path

path = Path(sys.argv[1])
ff = tuple(x for x in (sys.argv[2] if len(sys.argv) > 2 else "sadi").split(",") if x)
text = path.read_text()


def sub(old, new):
    global text
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"anchor matched {n} times: {old[:80]!r}")
    text = text.replace(old, new)


sub('USER_LLM.update({c: HAIKU_USER for c in H3})\n',
    'USER_LLM.update({c: HAIKU_USER for c in H3})\n'
    '# F-run (h-04; user decision 11-17 19:35; PLAN.md F-run): the six official baselines as published - always on (no J-lens\n'
    '# trigger, no boundary gate), each method\'s own generation scope, CAST with its own condition gate, MERA with its own\n'
    '# abstention; layer / official_options / strength grid from the official manifest; f_detect = detect.  Strength is\n'
    '# selected on airline TRAIN (phase S) and evaluated later (phase E).  Haiku user, no agent max_time.\n'
    'F_MANIFEST = R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json"\n'
    'F_SPEC = json.loads(F_MANIFEST.read_text())["failure_modes"]["tool_call_error"]["methods"]\n'
    'F_ART = {"caa": "caa-vocab.pt", "cast": "cast-official.pt", "mera": "mera-official.pt", "sadi": "sadi-official.pt",\n'
    '         "iti": "iti-official.pt", "austeer": "austeer-official.pt"}\n'
    f'F_FULL_FORWARD = {ff!r}  # backend option F methods: one full-prompt forward on active turns\n'
    'FF_SLOTS = {"5": 2, "2": 1}  # concurrent full-forward units per GPU (option F peaks at ~13 GB on long prompts)\n'
    '\n'
    '\n'
    'def f_name(method: str, strength: float) -> str:\n'
    '    return f"f_{method}_s{float(strength):g}"\n'
    '\n'
    '\n'
    'def f_split(cond: str) -> tuple:\n'
    '    if cond.startswith("f_"):\n'
    '        method, _, strength = cond[2:].rpartition("_s")\n'
    '        if method in F_ART:\n'
    '            return method, float(strength)\n'
    '    return None, None\n'
    '\n'
    '\n'
    'def affine(cond: str) -> bool:\n'
    '    return cond in H3 or cond.startswith("f_")\n'
    '\n'
    '\n'
    'F_CONDS = ("f_detect",) + tuple(f_name(m, s) for m in F_ART for s in F_SPEC[m]["strengths"])\n'
    'USER_LLM.update({c: HAIKU_USER for c in F_CONDS})\n'
    '# phase-S dose ordering (h-04 amendment R1-R4, pre-registered before phase S): a higher rung of a method runs only\n'
    '# once probe/f_dose.py opened it (F_DOSE/<method>_s<x>.open) and is skipped when .skip exists (degenerate at a lower\n'
    '# dose); F_DOSE/HOLD_<method> holds every unit of a method (root-cause check pending)\n'
    'F_DOSE = ART / "f_dose"\n'
    '\n'
    '\n'
    'def f_ladder(method: str) -> list:\n'
    '    """Grid strengths in ascending intervention dose; MERA\'s strength is its abstention threshold alpha, so its\n'
    '    dose falls as alpha rises."""\n'
    '    grid = sorted(float(s) for s in F_SPEC[method]["strengths"])\n'
    '    return grid[::-1] if method == "mera" else grid\n'
    '\n'
    '\n'
    'F_EXT = {m: (0.5 * min(F_SPEC[m]["strengths"]), 0.25 * min(F_SPEC[m]["strengths"])) for m in F_ART if m != "mera"}\n'
    'USER_LLM.update({f_name(m, s): HAIKU_USER for m, v in F_EXT.items() for s in v})  # R3 low-edge extensions\n')

sub('        if u[2] in H3 and (claims / f"gpu_{u[0]}_{u[1]}.json").exists():\n',
    '        if affine(u[2]) and (claims / f"gpu_{u[0]}_{u[1]}.json").exists():\n')
sub('    if u[2] not in H3:\n        return True\n    path = claims / f"gpu_{u[0]}_{u[1]}.json"\n',
    '    if not affine(u[2]):\n        return True\n    path = claims / f"gpu_{u[0]}_{u[1]}.json"\n')
sub('    if u[2] not in H3:\n        return\n    runs = PILOT / "h3_runs"\n',
    '    if not affine(u[2]):\n        return\n    runs = PILOT / "h3_runs"\n')

sub('''    """One h3_sadi unit per GPU at a time (option F peaks at ~13 GB on long prompts).  take=True: acquire, False if
    another SADI unit holds this GPU's slot; take=False: release if this unit holds it."""
    if u[2] != "h3_sadi":
        return True
    slot = claims / f"sadi_slot_gpu{gpu}"
    if take:
        try:
            os.mkdir(slot)
        except FileExistsError:
            return False
        (slot / "unit").write_text(unit_name(u))
        return True
    try:
        holder = (slot / "unit").read_text()
    except FileNotFoundError:
        return True
    if holder == unit_name(u):
        shutil.rmtree(slot, ignore_errors=True)
    return True
''', '''    """Full-forward units (h3_sadi; F-run units of a method in F_FULL_FORWARD) hold one of this GPU's FF_SLOTS slots
    (claims/ff_slot_gpu<g>_<k>/).  take=True: acquire one, False if all are held; take=False: release the slot this
    unit holds."""
    if u[2] != "h3_sadi" and f_split(u[2])[0] not in F_FULL_FORWARD:
        return True
    slots = [claims / f"ff_slot_gpu{gpu}_{k}" for k in range(FF_SLOTS.get(gpu, 1))]
    if take:
        for slot in slots:
            try:
                os.mkdir(slot)
            except FileExistsError:
                continue
            (slot / "unit").write_text(unit_name(u))
            return True
        return False
    for slot in slots:
        try:
            holder = (slot / "unit").read_text()
        except FileNotFoundError:
            continue
        if holder == unit_name(u):
            shutil.rmtree(slot, ignore_errors=True)
    return True
''')

sub('def intervention(cond: str) -> dict:\n    if cond in H3:\n        return intervention(cond[len("h3_"):])\n',
    'def intervention(cond: str) -> dict:\n'
    '    if cond in H3:\n        return intervention(cond[len("h3_"):])\n'
    '    if cond == "f_detect":\n        return intervention("detect")\n'
    '    f_method, f_strength = f_split(cond)\n'
    '    if f_method is not None:\n'
    '        out = {k: v for k, v in F_SPEC[f_method]["intervention"].items() if k != "vector_path"}\n'
    '        out.update(strength=f_strength, vector_path=str(ART / F_ART[f_method]))\n'
    '        return out\n')

sub('    if c in H3:\n        return "ready" if (ART / "FIT_DONE").exists() else "blocked"\n',
    '    if c in H3:\n        return "ready" if (ART / "FIT_DONE").exists() else "blocked"\n'
    '    if c == "f_detect":\n        return "ready"\n'
    '    if f_split(c)[0] is not None:\n'
    '        f_method, f_strength = f_split(c)\n'
    '        if not (ART / F_ART[f_method]).exists() or (F_DOSE / f"HOLD_{f_method}").exists():\n'
    '            return "blocked"\n'
    '        ladder = f_ladder(f_method)\n'
    '        if f_strength in ladder and ladder.index(f_strength) > 0:\n'
    '            gate = F_DOSE / f"{f_method}_s{f_strength:g}"\n'
    '            if Path(f"{gate}.skip").exists():\n'
    '                (claims / f"{name}.skip").write_text(Path(f"{gate}.skip").read_text())\n'
    '                return "skip"\n'
    '            if not Path(f"{gate}.open").exists():\n'
    '                return "blocked"\n'
    '        return "ready"\n')

sub('        h3_record(unit, gpu, uuid, args.worker, event="start")\n',
    '        h3_record(unit, gpu, uuid, args.worker, event="start")\n'
    '        torch.cuda.reset_peak_memory_stats()\n')
sub('        h3_record(unit, gpu, uuid, args.worker, event="done" if ok else "failed",\n'
    '                  minutes=round((time.time() - started) / 60, 2))\n',
    '        h3_record(unit, gpu, uuid, args.worker, event="done" if ok else "failed",\n'
    '                  minutes=round((time.time() - started) / 60, 2),\n'
    '                  peak_gb=round(torch.cuda.max_memory_allocated() / 2**30, 2))\n')

path.write_text(text)
print("patched", path, "full-forward", ff)
