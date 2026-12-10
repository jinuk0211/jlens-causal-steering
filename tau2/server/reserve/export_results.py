"""Pack the tau2-steer results for GitHub (branch tau2-pilot-results) and report which blocks are complete.

Run from tau2-bench/:  ../.venv/bin/python ../reserve/export_results.py
Writes reserve/export.tgz (everything under results/tau2-pilot-20261116/) and prints one line
"MANIFEST <json>".  Read-only on the pilot: uses pool.finished() and claim markers, never pool.state().
"""
from __future__ import annotations

import io
import re
import json
import subprocess
import sys
import tarfile
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
TB = R / "tau2-bench"
OUT = R / "reserve" / "export.tgz"
TOP = "results/tau2-pilot-u9b-20261116"  # 9B user simulator rerun (the 4B-user snapshot stays in results/tau2-pilot-20261116)
MAX_FILE = 50 * 2**20
sys.path.insert(0, str(R / "pilot"))
sys.path.insert(0, str(R / "failvocab"))

import pool  # noqa: E402


def safe(name: str) -> str:
    return re.sub(r'[<>:"/\|?*]', '_', name)


def pilot_blocks() -> dict:
    claims = pool.PILOT / "claims"
    blocks: dict = {}
    for u in pool.units():
        d, t, c = u
        b = blocks.setdefault(f"{d} {c}", {"total": 0, "done": 0, "skip": 0, "failed": 0})
        b["total"] += 1
        name = pool.unit_name(u)
        if (claims / f"{name}.skip").exists():
            b["skip"] += 1
        elif pool.finished(d, t, c):
            b["done"] += 1
        elif (claims / f"{name}.failed").exists():
            b["failed"] += 1
    for b in blocks.values():
        b["complete"] = b["done"] + b["skip"] + b["failed"] == b["total"]
    return blocks


def nine_b() -> dict | None:
    try:
        import pool9b
    except Exception:  # noqa: BLE001
        return None
    us = pool9b.units()
    claims = pool9b.POOL / "claims"
    done = [u for u in us if pool9b.finished(*u)]
    failed = [u for u in us if u not in done and (claims / f"{u[0]}_{u[1]}.failed").exists()]
    return {"total": len(us), "done": len(done), "failed": len(failed),
            "complete": len(us) > 0 and len(done) + len(failed) == len(us)}


def main() -> int:
    pb = pilot_blocks()
    nb = nine_b()
    fit = (R / "artifacts" / "FIT_DONE").exists()
    reports = {}
    for m in ("qwen35-4b", "qwen35-9b"):
        rp = R / "failvocab" / m / "report.md"
        if rp.is_file():
            reports[m] = time.strftime("%m-%d %H:%M", time.localtime(rp.stat().st_mtime))
    complete = [f"u9b pilot {k} {v['total']}" for k, v in sorted(pb.items()) if v["complete"]]
    if fit:
        complete.append("u9b baseline fit")
    for m, ts in reports.items():
        complete.append(f"u9b failvocab {m} report {ts}")
    nb = None  # the 9B-agent DB run was stopped; not part of this export
    man = {"time": time.strftime("%Y-%m-%d %H:%M KST"), "pilot": pb, "baseline_fit": fit,
           "failvocab_reports": reports, "nine_b": nb, "complete": complete}

    summary = subprocess.run([str(R / ".venv/bin/python"), str(R / "pilot/summary.py")], cwd=TB,
                             capture_output=True, text=True, timeout=600).stdout
    readme = f"""# tau2-bench steering pilot, Qwen3.5-9B user simulator (2026-11-16)

Updated {man['time']} automatically when an experiment block finishes.

- Agent: Qwen3.5-4B, greedy; user simulator: Qwen3.5-9B (greedy; sampled at T=0.7 for fitx) served from one GPU.
  The earlier run with a Qwen3.5-4B user simulator is in results/tau2-pilot-20261116.
- Retail rewards with NL assertions are DB-only for now (NL assertions graded offline later).
- Domains: airline (50 tasks), retail (50 of 114 tasks in the steering runs; all 114 in the unsteered run), telecom (114 base tasks, unsteered run; characters not allowed in Windows file names are replaced by _ in task folder names).
- Conditions: detect (unsteered, trigger only), fitx (extra unsteered train episodes),
  steered conditions (J-lens and the CAA / SADI / ITI / AUSteer baselines) as listed in queue.txt.
- Code: branch agent/official-baselines-tau2 (843b76e).

Files
- summary.txt: pass rates and progress per domain and condition (pilot/summary.py)
- progress.json: block status (done / skipped as identical to detect / failed / total)
- queue.txt: the pilot's unit queue
- simulations/: tau2 results.json per episode
- artifacts/: baseline fits (steering vectors and their metadata)
- failvocab/: failure-vocabulary report (lens readouts of unsteered episodes, fail vs pass)
- simulations-9b/: Qwen3.5-9B unsteered episodes, when present
"""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        def add_bytes(name: str, data: bytes) -> None:
            info = tarfile.TarInfo(f"{TOP}/{name}")
            info.size, info.mtime = len(data), int(time.time())
            tf.addfile(info, io.BytesIO(data))

        def add_tree(src: Path, name: str, pattern: str = "*") -> None:
            if not src.exists():
                return
            for f in sorted(src.rglob(pattern)):
                if f.is_file() and f.stat().st_size <= MAX_FILE:
                    tf.add(f, f"{TOP}/{name}/{f.relative_to(src).as_posix()}")

        add_bytes("README.md", readme.encode())
        add_bytes("summary.txt", summary.encode())
        add_bytes("progress.json", json.dumps(man, indent=1).encode())
        add_bytes("queue.txt", (pool.PILOT / "queue.txt").read_bytes())
        # finished episodes only (a running episode's results.json is partial)
        for d, t, c in pool.units():
            f = TB / pool.SIM / pool.save_to(d, t, c) / "results.json"
            if pool.finished(d, t, c) and f.is_file():
                tf.add(f, f"{TOP}/simulations/{d}/{c}/task_{safe(t)}/results.json")
        if nb is not None:
            import pool9b
            for d, t in pool9b.units():
                f = TB / pool9b.SIM / pool9b.save_to(d, t) / "results.json"
                if pool9b.finished(d, t) and f.is_file():
                    tf.add(f, f"{TOP}/simulations-9b/{d}/task_{t}/results.json")
        add_tree(R / "artifacts", "artifacts")
        for m in reports:
            for fn in ("report.md", "db.sqlite"):
                f = R / "failvocab" / m / fn
                if f.is_file() and f.stat().st_size <= MAX_FILE:
                    tf.add(f, f"{TOP}/failvocab/{m}/{fn}")
    OUT.write_bytes(buf.getvalue())
    man["tgz_bytes"] = OUT.stat().st_size
    print("MANIFEST " + json.dumps(man))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
