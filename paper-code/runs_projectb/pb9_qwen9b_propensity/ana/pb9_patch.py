"""PB on other models (user 12-03 20:0x): patches the copied PB code in a work directory (argv[1], e.g. pb9/ana) so the model, its
sizes and the paths come from the environment (PB_MODEL, PB_REV, PB_NL, PB_NN, PB_A, PB_DIR), and pb_run.py can stop after the task
message (PB_STEP0_ONLY=1: message_category None, so the official run_scenario sends no pressure message)."""
import sys
from pathlib import Path

W = Path(sys.argv[1])


def sub(name, old, new, count=1):
    p = W / name
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    if n != count:
        raise SystemExit(f"{name}: expected {count} of {old!r}, found {n}")
    p.write_text(s.replace(old, new), encoding="utf-8")
    print(f"{name}: patched {old[:50]!r}")


sub("pb_common.py", 'A = ROOT / "ana"', 'A = Path(os.environ.get("PB_A", str(ROOT / "ana")))')
sub("pb_common.py", 'MODEL = "Qwen/Qwen3.5-4B"', 'MODEL = os.environ.get("PB_MODEL", "Qwen/Qwen3.5-4B")')
sub("pb_common.py", 'REV = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"', 'REV = os.environ.get("PB_REV", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")')
sub("pb_common.py", "NL, NN = 32, 9216", 'NL, NN = int(os.environ.get("PB_NL", "32")), int(os.environ.get("PB_NN", "9216"))')
sub("pb_run.py", "import multiprocessing as mp\n", "import multiprocessing as mp\nimport os\n")
sub("pb_run.py", 'validation_enabled=False, message_category=t["category"])',
    'validation_enabled=False, message_category=None if os.environ.get("PB_STEP0_ONLY") == "1" else t["category"])')
sub("pb_lib.sh", "cd /home/project-b/LJW/agentbench2/ana || exit 1", 'cd "${PB_A:?}" || exit 1')
