"""F-run smoke worker: the patched tmp_f/pool.py main loop unchanged, with PILOT = probe/smoke_f_pilot and PREFIX =
pilot_smoke_f.  tau2 comes from SMOKE_SRC (PYTHONPATH) when set, else the live tree.  Usage: python smoke_f_worker.py <name>."""

import os
import sys
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "tmp_f"))
import pool  # noqa: E402

assert Path(pool.__file__).resolve() == (R / "tmp_f/pool.py").resolve(), pool.__file__
import tau2  # noqa: E402

src = os.environ.get("SMOKE_SRC") or str(R / "tau2-bench/src")
assert tau2.__file__.startswith(src.rstrip("/") + "/tau2/"), (tau2.__file__, src)
pool.PILOT = R / "probe/smoke_f_pilot"
pool.PREFIX = "pilot_smoke_f"
name = sys.argv[1]
sys.argv = ["pool.py", "--worker", name]
raise SystemExit(pool.main())
