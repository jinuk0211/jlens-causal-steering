"""Plan B mean ablation for ab_serve_steer.py (12-08): arms ending in "_mtr" set the listed neurons to their tool-output mean at prompt
tool-result positions (ab_ne.MeanSet, from rb_patch_ne.py), read from AB_ARMFILE like the "_ntr" add arms written by rb_select.py dojo.
Backup <file>.pre_rbmean; refuses if the anchor is missing or the patch is in.  python rb_patch_dojo.py ab_serve_steer.py"""
import shutil
import sys
from pathlib import Path

f = Path(sys.argv[1])
s = f.read_text(encoding="utf-8")
if '"_mtr"' in s:
    raise SystemExit("already patched")
a = 'elif ARM.endswith("_tr"):\n'
b = ('elif ARM.endswith("_mtr"):\n'
     '    import ab_ne as NEM\n'
     '    EDIT = {}\n'
     '    x = json.loads((A / "ne" / "steer_dojo" / os.environ["AB_ARMFILE"]).read_text(encoding="utf-8"))\n'
     '    rspec = x["sets"][x["arms"][ARM]["set"]]\n'
     '    READ_CL = NEM.MeanSet(H)\n'
     '    READ_LIM = [(l, j, v, "tr") for l, j, v in rspec]\n'
     '    C.log(f"arm {ARM}: mean ablation of {len(rspec)} MLP neurons at tool-result positions only (plan B)")\n'
     + a)
if s.count(a) != 1:
    raise SystemExit(f"anchor found {s.count(a)} times")
shutil.copy2(f, f.with_name(f.name + ".pre_rbmean"))
f.write_bytes(s.replace(a, b).encode("utf-8"))
print("patched", f)
