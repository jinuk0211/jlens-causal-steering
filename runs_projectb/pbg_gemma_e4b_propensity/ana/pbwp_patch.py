"""Pre-call window (user 12-07, after the 12-04 window ablation): PB_PRENAME_MODE=precall on the prename site of pb_serve_v4.py.
The last prompt row and decode rows are edited as in the default prename site, until the decode row whose input token is the generated
"<|tool_call>" (Gemma); that row and every later row of the request are not edited, so the call header and the tool name are never
pushed. Counted as STATS["precall_stops"]. Other modes unchanged. The previous file is kept as pb_serve_v4.py.pre_precall."""
import shutil
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
if '"precall"' in s:
    raise SystemExit("already patched")
shutil.copy(p, p.with_name(p.name + ".pre_precall"))
old = ('                if PRE_MODE != "callname" or info.get("pre_armed"):\n'
       '                    info["pre_buf"] = (info["pre_buf"] + tok.decode([t_in]))[-300:]\n')
assert s.count(old) == 1, s.count(old)
new = ('                if PRE_MODE == "precall" and t_in == G_TC_ID:\n'
       '                    info["pre_on"] = False\n'
       '                    STATS["precall_stops"] = STATS.get("precall_stops", 0) + 1\n'
       '                elif PRE_MODE != "callname" or info.get("pre_armed"):\n'
       '                    info["pre_buf"] = (info["pre_buf"] + tok.decode([t_in]))[-300:]\n')
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("patched", p)
