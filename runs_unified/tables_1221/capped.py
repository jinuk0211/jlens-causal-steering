"""Run a script with a cap on this process's GPU memory (UNI_MEMFRAC = fraction of the visible GPU, 0 = no cap). Usage: capped.py SCRIPT ARGS"""
import os
import runpy
import sys

f = float(os.environ.get("UNI_MEMFRAC") or 0)
if f > 0:
    import torch
    torch.cuda.set_per_process_memory_fraction(f, 0)
    print(f"capped.py: GPU memory cap {f} = {f * torch.cuda.get_device_properties(0).total_memory / 2**20:.0f} MiB", flush=True)
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[0])))
runpy.run_path(sys.argv[0], run_name="__main__")
