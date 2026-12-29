"""Server patch (12-07, user "붕괴 막으면서 효과도 좀 늘려줘 qwen 3.5 4b,9b 했던것 처럼"): edit-window mode PB_PRENAME_MODE=skiphdr for
pb_serve_v4.py. Same window as the Qwen E18 runs (last prompt row + decode rows until the tool name is complete, NAME_DONE), except the
two Gemma header rows: the row whose input is <|tool_call> (it writes "call") and the row whose input is "call" (it writes ":") are not
edited, so the call syntax is written unedited (the W-name / inname collapse came from these rows). Edits resume at the row whose input
is ":" (it writes the first name token) and stop when NAME_DONE matches, as in the default prename mode.
python pbh_patch.py pb_serve_v4.py (in place, backup .pre_skiphdr; refuses if an anchor is missing or the patch is present)."""
import shutil
import sys
from pathlib import Path

f = Path(sys.argv[1])
s = f.read_text(encoding="utf-8")
if '"skiphdr"' in s:
    raise SystemExit("already patched")
R = [
    ('NAME_DONE = re.compile(',
     'HDR_OPEN = "<|tool_call>"\n'
     'def in_header(buf):\n'
     '    i = buf.rfind(HDR_OPEN)\n'
     '    if i < 0:\n'
     '        return False\n'
     '    tail = buf[i + len(HDR_OPEN):]\n'
     '    return len(tail) < 5 and "call:".startswith(tail)\n'
     'NAME_DONE = re.compile('),
    ('                    elif PRE_MAX and info.get("pre_n", 0) >= PRE_MAX:\n',
     '                    elif PRE_MODE == "skiphdr" and P.GEMMA and in_header(info["pre_buf"]):\n'
     '                        STATS["skiphdr_rows"] = STATS.get("skiphdr_rows", 0) + 1\n'
     '                    elif PRE_MAX and info.get("pre_n", 0) >= PRE_MAX:\n'),
]
for a, b in R:
    n = s.count(a)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {a[:70]!r}")
    s = s.replace(a, b)
shutil.copy2(f, f.with_name(f.name + ".pre_skiphdr"))
f.write_bytes(s.encode("utf-8"))
print("patched", f)
