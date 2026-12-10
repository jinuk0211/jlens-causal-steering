"""H3-C group smoke worker: the patched tmp_h3/pool.py main loop unchanged, with PILOT = probe/smoke_h3_pilot (its own
queue / claims / logs / STOP) and PREFIX = pilot_smoke_h3 (outputs).  Usage (from tau2-bench/): python smoke_h3_worker.py <name>."""

import sys
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "tmp_h3"))
import pool  # noqa: E402

assert Path(pool.__file__).resolve() == (R / "tmp_h3/pool.py").resolve(), pool.__file__
import tau2  # noqa: E402

assert "/tau2-bench/src/tau2/" in tau2.__file__ and "tmp_" not in tau2.__file__, tau2.__file__
pool.PILOT = R / "probe/smoke_h3_pilot"
pool.PREFIX = "pilot_smoke_h3"
name = sys.argv[1]
sys.argv = ["pool.py", "--worker", name]
raise SystemExit(pool.main())
