"""F-run pool v4.7 on top of v4.6 (anchored; infra only, no decision change; h-04 11-18 07:5x CUDA OOM on GPU 5).
Root cause: every worker process keeps its own model copy resident (~8.7 GiB allocated + context, idle or not) and the caching
allocator never returns a finished unit's blocks (no empty_cache), so a process that ran a full-forward unit keeps ~13 GiB
reserved for good.  4 GPU-5 processes = ~37 GiB resident before any activation; 2 FF + 2 non-FF hit 47.2 of 47.4 GiB.
  - MAX_PROCS: at most 3 live pool processes on GPU 5 (2 on GPU 2), registered in claims/procs_gpu<g>/<worker> under a mutex
    BEFORE torch creates a CUDA context; a worker over the cap waits (no GPU memory) until a slot frees, STOP, or the queue
    finishes.  3 processes leave ~20 GiB for activations: 2 FF + 1 non-FF worst case (cast 12.9 + sadi 12.9 + non-FF 10.1
    GiB peaks) ~= 40 GiB.
  - after every unit: gc.collect() + torch.cuda.empty_cache() BEFORE the FF slot / exclusivity markers are released, and
    reserved_after_gb in the done record (h3_runs).
Usage: python patch_pool_f47.py <pool.py>"""

import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()


def sub(old, new):
    global text
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"anchor matched {n} times: {old[:80]!r}")
    text = text.replace(old, new)


sub('import argparse\nimport json\n', 'import argparse\nimport gc\nimport json\n')

sub('def main() -> int:\n', '''MAX_PROCS = {"5": 3, "2": 2}  # h-04 07:5x OOM: live pool processes per GPU (each keeps a resident model copy)


def proc_slot(claims: Path, gpu: str, worker: str) -> tuple:
    """Register this process on its GPU unless MAX_PROCS[gpu] other live pool processes are registered (dead pids dropped)."""
    root = claims / f"procs_gpu{gpu}"
    root.mkdir(exist_ok=True)
    mutex = _ffx_mutex(claims, f"procs{gpu}")
    try:
        live = []
        for p in root.iterdir():
            try:
                pid = int(p.read_text().split()[0])
            except (FileNotFoundError, ValueError, IndexError):
                continue
            if pid == os.getpid():
                continue
            if not _alive(pid):
                p.unlink(missing_ok=True)
                continue
            live.append(p.name)
        if len(live) >= MAX_PROCS.get(gpu, 1 << 30):
            return False, live
        (root / worker).write_text(f"{os.getpid()}\\n")
        return True, live
    finally:
        shutil.rmtree(mutex, ignore_errors=True)


def main() -> int:
''')

sub('''    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
''', '''    gpu0 = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    waited = False
    while True:
        ok_slot, live = proc_slot(claims, gpu0, args.worker)
        if ok_slot:
            break
        if not waited:
            note(f"GPU {gpu0} already has {len(live)} live pool processes {sorted(live)} (MAX_PROCS {MAX_PROCS.get(gpu0)}); "
                 "waiting without a CUDA context")
            waited = True
        if (PILOT / "STOP").exists() or (PILOT / f"STOP_{args.worker}").exists():
            note("STOP file, exiting")
            return 0
        if all(state(u) in ("done", "skip", "failed") for u in units()):
            note("queue finished")
            return 0
        time.sleep(30)
    if waited:
        note(f"GPU {gpu0} process slot taken")

    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
''')

sub('        ok = finished(d, t, c)\n', '        gc.collect()\n        torch.cuda.empty_cache()\n        ok = finished(d, t, c)\n')

sub('                  peak_gb=round(torch.cuda.max_memory_allocated() / 2**30, 2))\n',
    '                  peak_gb=round(torch.cuda.max_memory_allocated() / 2**30, 2),\n'
    '                  reserved_after_gb=round(torch.cuda.memory_reserved() / 2**30, 2))\n')

path.write_text(text)
print("patched", path)
