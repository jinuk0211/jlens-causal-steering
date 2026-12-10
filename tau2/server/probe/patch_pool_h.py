"""Add the Haiku-user phase (H0/H1, h-04 11-17) to the cf-patched pool.py.

hdetect: detect (jlens_vocab strength 0, no dependency) with the Claude Haiku user simulator (PC proxy reached through
the SSH reverse tunnel, 127.0.0.1:18091) and no agent max_time.  The user LLM is now chosen per condition (USER_LLM);
every existing condition keeps PILOT_USER_LLM / the 9B default.  Worker GPU: CUDA_VISIBLE_DEVICES must be 5 (A6000,
e6c6cfdf) or 2 (A5000, 4c593ff4) and match the device UUID.
Usage: patch_pool_h.py <pool.py> [<out.py>]
"""

import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src
s = src.read_text(encoding="utf-8").replace("\r\n", "\n")
if '"hdetect"' in s:
    raise SystemExit(f"{src} already has hdetect")


def sub(old: str, new: str) -> None:
    global s
    if s.count(old) != 1:
        raise SystemExit(f"anchor not found exactly once: {old!r}")
    s = s.replace(old, new)


sub('CF_MATE = {"cf_obs": "cf_eg", "cf_eg": "cf_obs"}\n',
    'CF_MATE = {"cf_obs": "cf_eg", "cf_eg": "cf_obs"}\n'
    '# Haiku-user phase (h-04 H1): hdetect = detect with the Claude Haiku user (PC proxy via SSH reverse tunnel),\n'
    '# no agent max_time; the user LLM is per condition, every other condition keeps PILOT_USER_LLM / the 9B default\n'
    'HAIKU_USER = "localhf/server:http://127.0.0.1:18091/claude-haiku"\n'
    'USER_LLM = {"hdetect": HAIKU_USER}\n'
    'DETECT_LIKE = ("detect", "fitx", "hdetect")\n'
    '# worker GPUs: CUDA_VISIBLE_DEVICES (PCI_BUS_ID order) -> device UUID prefix\n'
    'GPUS = {"5": "e6c6cfdf", "2": "4c593ff4"}\n')
sub('    if cond in ("detect", "fitx"):\n'
    '        return {"kind": "steer", "method": "jlens_vocab", "layer": 20, "strength": 0.0, **gate}\n',
    '    if cond in DETECT_LIKE:\n'
    '        return {"kind": "steer", "method": "jlens_vocab", "layer": 20, "strength": 0.0, **gate}\n')
sub('    if d7s_split(cond)[0] in CF_MATE:\n'
    '        del agent_args["max_time"]\n',
    '    if d7s_split(cond)[0] in CF_MATE or cond in USER_LLM:\n'
    '        del agent_args["max_time"]\n')
sub('        "--user-llm", os.environ.get("PILOT_USER_LLM", "localhf/server:http://127.0.0.1:18090/qwen3.5-9b"),\n',
    '        "--user-llm", USER_LLM.get(cond) or os.environ.get("PILOT_USER_LLM", "localhf/server:http://127.0.0.1:18090/qwen3.5-9b"),\n')
sub('    if c not in ("detect", "fitx"):\n'
    '        if not finished(d, t, "detect"):\n',
    '    if c not in DETECT_LIKE:\n'
    '        if not finished(d, t, "detect"):\n')
sub('import traceback\n',
    'import traceback\n'
    'import urllib.request\n')
sub('def _defer_nl_assertions() -> None:\n',
    'def gpu_ok(uuid: str) -> bool:\n'
    '    want = GPUS.get(os.environ.get("CUDA_VISIBLE_DEVICES", ""))\n'
    '    return os.environ.get("CUDA_DEVICE_ORDER") == "PCI_BUS_ID" and want is not None and want in uuid\n'
    '\n\n'
    'def user_ready(u: tuple, note) -> bool:\n'
    '    """A unit with a remote user LLM (USER_LLM) starts only while that server answers /health with ok, so a dropped\n'
    '    tunnel or a sleeping PC releases the claim instead of failing the rest of the queue."""\n'
    '    url = USER_LLM.get(u[2])\n'
    '    if url is None:\n'
    '        return True\n'
    '    base = url.split(":", 1)[1].rsplit("/", 1)[0]\n'
    '    try:\n'
    '        with urllib.request.urlopen(base + "/health", timeout=10) as response:\n'
    '            if json.loads(response.read()).get("ok"):\n'
    '                return True\n'
    '    except Exception as error:  # noqa: BLE001\n'
    '        note(f"user LLM {base} not reachable for {unit_name(u)}: {error!r}")\n'
    '        return False\n'
    '    note(f"user LLM {base} health not ok for {unit_name(u)}")\n'
    '    return False\n'
    '\n\n'
    'def _defer_nl_assertions() -> None:\n')
sub('        if not wait_for_partner(unit, claims, note):\n'
    '            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n'
    '            continue\n',
    '        if not wait_for_partner(unit, claims, note):\n'
    '            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n'
    '            continue\n'
    '        if not user_ready(unit, note):\n'
    '            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n'
    '            time.sleep(60)\n'
    '            continue\n')
sub('    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or "e6c6cfdf" not in uuid:\n'
    '        note(f"wrong GPU {uuid} (expected nvidia-smi GPU 5 e6c6cfdf), exiting")\n',
    '    if not gpu_ok(uuid):\n'
    '        note(f"wrong GPU {uuid} (CUDA_VISIBLE_DEVICES {os.environ.get(\'CUDA_VISIBLE_DEVICES\')}; allowed {GPUS}), exiting")\n')
dst.write_text(s, encoding="utf-8")
print(f"patched {src} -> {dst}")
