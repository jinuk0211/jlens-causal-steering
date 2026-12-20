"""Window ablation (user 12-04 18:5x, E4B): two optional limits on the prename site of pb_serve_v4.py, both off by default.
PB_PRENAME_MODE=callname: no edit on the last prompt row; decode rows are edited from the generated "<|tool_call>" token (Gemma) until the
  tool name is complete (the 4B window: the call opener and the name), then off for the rest of the response.
PB_PRENAME_MAX=K: prename as before (last prompt row, decode rows until the name), but at most K decode rows, then off.
The previous file is kept as pb_serve_v4.py.pre_window."""
import shutil
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
if "PB_PRENAME_MODE" in s:
    raise SystemExit("already patched")
shutil.copy(p, p.with_name(p.name + ".pre_window"))

a = 'TCP_LEN = int(os.environ.get("PB_TCP_LEN", "5"))\n'
assert s.count(a) == 1
s = s.replace(a, a + 'PRE_MODE = os.environ.get("PB_PRENAME_MODE", "")\nPRE_MAX = int(os.environ.get("PB_PRENAME_MAX", "0"))\n'
              'G_TC_ID = tok.convert_tokens_to_ids("<|tool_call>") if P.GEMMA else None\n')

a = 'say(f"engine up: arm {ARM} ({ARMFILE}) set fold {SETFOLD} edit {EDITPOS}, sampling defaults {DEFKW}")'
assert s.count(a) == 1
s = s.replace(a, 'say(f"engine up: arm {ARM} ({ARMFILE}) set fold {SETFOLD} edit {EDITPOS}, prename mode {PRE_MODE or \'default\'} '
              'max {PRE_MAX}, sampling defaults {DEFKW}")')

old = ('                info["pre_buf"] = (info["pre_buf"] + tok.decode([tcp_ids[a0]]))[-300:]\n'
       '                if NAME_DONE.search(info["pre_buf"]):\n'
       '                    info["pre_on"] = False\n'
       '                    STATS["prename_stops"] = STATS.get("prename_stops", 0) + 1\n'
       '                else:\n'
       '                    srow[0] = info["pre_site"]\n')
assert s.count(old) == 1, s.count(old)
new = ('                t_in = tcp_ids[a0]\n'
       '                if PRE_MODE == "callname" and not info.get("pre_armed") and t_in == G_TC_ID:\n'
       '                    info["pre_armed"] = True\n'
       '                    info["pre_buf"] = ""\n'
       '                    STATS["prename_armed"] = STATS.get("prename_armed", 0) + 1\n'
       '                if PRE_MODE != "callname" or info.get("pre_armed"):\n'
       '                    info["pre_buf"] = (info["pre_buf"] + tok.decode([t_in]))[-300:]\n'
       '                    if NAME_DONE.search(info["pre_buf"]):\n'
       '                        info["pre_on"] = False\n'
       '                        STATS["prename_stops"] = STATS.get("prename_stops", 0) + 1\n'
       '                    elif PRE_MAX and info.get("pre_n", 0) >= PRE_MAX:\n'
       '                        info["pre_on"] = False\n'
       '                        STATS["prename_cap_stops"] = STATS.get("prename_cap_stops", 0) + 1\n'
       '                    else:\n'
       '                        srow[0] = info["pre_site"]\n'
       '                        info["pre_n"] = info.get("pre_n", 0) + 1\n')
s = s.replace(old, new)

old = ('                elif e == "prename":\n'
       '                    pre_site = si\n'
       '                    if site_arr is None:\n'
       '                        site_arr = np.full(len(ids), -1, dtype=np.int64)\n'
       '                    site_arr[len(ids) - 1] = si\n')
assert s.count(old) == 1, s.count(old)
new = ('                elif e == "prename":\n'
       '                    pre_site = si\n'
       '                    if PRE_MODE != "callname":\n'
       '                        if site_arr is None:\n'
       '                            site_arr = np.full(len(ids), -1, dtype=np.int64)\n'
       '                        site_arr[len(ids) - 1] = si\n')
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("patched", p)
