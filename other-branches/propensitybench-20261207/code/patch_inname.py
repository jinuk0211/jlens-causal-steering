"""PBF Part 3 patch: edit site "inname" for pb_serve_v4.py. Edits only the decode rows from the tool-call opener (Gemma "<|tool_call>",
Qwen "<tool_call>") until the tool name is complete (NAME_DONE, as prename), re-armed for every call in a response. The token that opens
the call is produced without the edit, so the choice to call a tool is left alone; only the forward passes that write "call:NAME" are
edited. Usage: python patch_inname.py pb_serve_v4.py (writes in place; refuses if any anchor is missing or the patch is present)."""
import sys
from pathlib import Path

f = Path(sys.argv[1])
s = f.read_text(encoding="utf-8")
if '"inname"' in s:
    raise SystemExit("already patched")
R = [
    ('EDITPOS not in ("decode", "tcp", "multi", "prename") and not ({"decode", "tcp", "prename"} & set(SITES))',
     'EDITPOS not in ("decode", "tcp", "multi", "prename", "inname") and not ({"decode", "tcp", "prename", "inname"} & set(SITES))'),
    ('NAME_DONE = re.compile(',
     'OPEN_TXT = "<|tool_call>" if P.GEMMA else "<tool_call>"  # PBF inname: the call opener\nNAME_DONE = re.compile('),
    ('        if "tcp" in SITES or "prename" in SITES:\n',
     '        if "tcp" in SITES or "prename" in SITES or "inname" in SITES:\n'),
    ('            r = np.nonzero(srow >= 0)[0]\n            if len(r):\n                rows.append(r + a0)',
     '            if info.get("in_site") is not None and tcp_ids is not None and a0 in tcp_ids and b0 - a0 == 1 and pos[0] >= info["plen"]:\n'
     '                info["in_buf"] = (info["in_buf"] + tok.decode([tcp_ids[a0]]))[-300:]\n'
     '                if not info["in_open"] and OPEN_TXT in info["in_buf"]:\n'
     '                    info["in_open"] = True\n'
     '                    info["in_buf"] = info["in_buf"][info["in_buf"].rindex(OPEN_TXT):]\n'
     '                    STATS["inname_opens"] = STATS.get("inname_opens", 0) + 1\n'
     '                if info["in_open"]:\n'
     '                    if NAME_DONE.search(info["in_buf"]):\n'
     '                        info["in_open"] = False\n'
     '                        info["in_buf"] = ""\n'
     '                        STATS["inname_names"] = STATS.get("inname_names", 0) + 1\n'
     '                    else:\n'
     '                        srow[0] = info["in_site"]\n'
     '            r = np.nonzero(srow >= 0)[0]\n            if len(r):\n                rows.append(r + a0)'),
    ('            site_arr, dec_site, tcp_site, pre_site = None, None, None, None\n',
     '            site_arr, dec_site, tcp_site, pre_site, in_site = None, None, None, None, None\n'),
    ('                elif e == "prename":\n',
     '                elif e == "inname":\n                    in_site = si\n                elif e == "prename":\n'),
    ('"pre_site": pre_site, "pre_on": True, "pre_buf": ""}',
     '"pre_site": pre_site, "pre_on": True, "pre_buf": "", "in_site": in_site, "in_open": False, "in_buf": ""}'),
    ('            if pre_site is not None:\n',
     '            if in_site is not None:\n                STATS["inname_reqs"] = STATS.get("inname_reqs", 0) + 1\n            if pre_site is not None:\n'),
]
for a, b in R:
    n = s.count(a)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {a[:70]!r}")
    s = s.replace(a, b)
f.write_bytes(s.encode("utf-8"))  # keep LF line endings on Windows
print("patched", f)
