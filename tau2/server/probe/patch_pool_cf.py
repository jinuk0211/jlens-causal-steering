"""Add the cf_errguard conditions (CONFIRMATORY, artifacts/cf_errguard_prereg.json) to the errguard-patched pool.py.

cf_obs_s<k>: jlens_rewrite observe + rewrite_gate after_error (gate logged only); cf_eg_s<k>: identical to errguard.
Both: agent max_time removed (max_new_tokens only), user T = 0.7, tau2 --seed <k>.  A worker that claims a cf unit
waits until its partner (same task and seed, other cf condition) is claimed or finished, so each pair starts together.
Usage: patch_pool_cf.py <pool.py> [<out.py>]
"""

import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src
s = src.read_text(encoding="utf-8").replace("\r\n", "\n")
if '"cf_obs"' in s:
    raise SystemExit(f"{src} already has cf")


def sub(old: str, new: str) -> None:
    global s
    if s.count(old) != 1:
        raise SystemExit(f"anchor not found exactly once: {old!r}")
    s = s.replace(old, new)


sub('D7S = {"d7obs": "observe", "d7c10": "gate", "errguard": "gate"}\n',
    '# cf_errguard (CONFIRMATORY, held-out): cf_obs = observe with the after_error gate logged, cf_eg = errguard;\n'
    '# both without agent max_time, partners start together (wait_for_partner)\n'
    'D7S = {"d7obs": "observe", "d7c10": "gate", "errguard": "gate", "cf_obs": "observe", "cf_eg": "gate"}\n'
    'CF_MATE = {"cf_obs": "cf_eg", "cf_eg": "cf_obs"}\n')
sub('def d7s_note() -> str:\n'
    '    return "[system note] " + json.loads((ART / "d7c_prereg.json").read_text())["note_text"]\n',
    'def d7s_note() -> str:\n'
    '    return "[system note] " + json.loads((ART / "d7c_prereg.json").read_text())["note_text"]\n'
    '\n\n'
    'def cf_partner(u: tuple) -> tuple | None:\n'
    '    d, t, c = u\n'
    '    base, seed = d7s_split(c)\n'
    '    return (d, t, f"{CF_MATE[base]}_s{seed}") if base in CF_MATE else None\n'
    '\n\n'
    'def wait_for_partner(u: tuple, claims: Path, note, poll: float = 5.0, limit: float = 7200.0) -> bool:\n'
    '    mate = cf_partner(u)\n'
    '    if mate is None:\n'
    '        return True\n'
    '    started = time.time()\n'
    '    while not ((claims / unit_name(mate)).exists() or finished(*mate)\n'
    '               or (claims / f"{unit_name(mate)}.failed").exists() or (claims / f"{unit_name(mate)}.skip").exists()):\n'
    '        if (PILOT / "STOP").exists() or time.time() - started > limit:\n'
    '            note(f"partner wait aborted for {unit_name(u)} after {time.time() - started:.0f}s")\n'
    '            return False\n'
    '        time.sleep(poll)\n'
    '    note(f"partner {unit_name(mate)} ready after {time.time() - started:.0f}s")\n'
    '    return True\n')
sub('        if base in ("d7c10", "errguard"):\n'
    '            out.update(rewrite_style="note", rewrite_note=d7s_note())\n'
    '        if base == "errguard":\n'
    '            out["rewrite_gate"] = "after_error"\n',
    '        if base in ("d7c10", "errguard", "cf_eg"):\n'
    '            out.update(rewrite_style="note", rewrite_note=d7s_note())\n'
    '        if base in ("errguard", "cf_eg", "cf_obs"):\n'
    '            out["rewrite_gate"] = "after_error"\n')
sub('        "jlens_intervention": intervention(cond),\n'
    '    }\n',
    '        "jlens_intervention": intervention(cond),\n'
    '    }\n'
    '    if d7s_split(cond)[0] in CF_MATE:\n'
    '        del agent_args["max_time"]\n')
sub('        if unit is None:\n'
    '            continue\n'
    '        d, t, c = unit\n',
    '        if unit is None:\n'
    '            continue\n'
    '        if not wait_for_partner(unit, claims, note):\n'
    '            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n'
    '            continue\n'
    '        d, t, c = unit\n')
dst.write_text(s, encoding="utf-8")
print(f"patched {src} -> {dst}")
