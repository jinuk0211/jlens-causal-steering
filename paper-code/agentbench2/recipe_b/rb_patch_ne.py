"""Plan B mean ablation for ab_ne.py (12-08): (1) WinClamp side 3 = set the neuron to the given value inside the window (AM arms written
by rb_select.py am, sets [[layer, neuron, mean, 3.0]]); (2) class MeanSet, the set-to-value twin of Clamp for AgentDojo prompt
tool-result positions (rows (layer, neuron, mean, "tr"); nothing during generation, as Clamp and Steer). Both act on the input of
down_proj, so they work the same on Qwen and Gemma. Writes a backup <file>.pre_rbmean and refuses if an anchor is missing or the patch is
already in.  python rb_patch_ne.py ab_ne.py"""
import shutil
import sys
from pathlib import Path

f = Path(sys.argv[1])
s = f.read_text(encoding="utf-8")
if "class MeanSet" in s:
    raise SystemExit("already patched")
R = [
    ('    side 2: x <- x + value (a shift)."""',
     '    side 2: x <- x + value (a shift), side 3: x <- value (mean ablation, plan B)."""'),
    ("            new = torch.where(side == 2, v + lim, torch.where(side > 0, torch.minimum(v, lim), torch.where(side < 0, torch.maximum(v, lim), v)))\n",
     "            new = torch.where(side == 3, lim.expand_as(v), torch.where(side == 2, v + lim, torch.where(side > 0, torch.minimum(v, lim), torch.where(side < 0, torch.maximum(v, lim), v))))\n"),
    ("class StGate:\n",
     "class MeanSet(Clamp):\n"
     '    """Per-row set-to-value on MLP neurons (mean ablation, plan B): x <- value. Same spec and masks as Clamp: rows of (layer, neuron,\n'
     '    value, where), where "tr" = only prompt positions inside tool results, "all" = every position."""\n'
     "\n"
     "    def set(self, specs):\n"
     "        self.alive, self.mask, self.off = None, None, 0\n"
     "        by = {}\n"
     "        for r, spec in enumerate(specs):\n"
     "            for l, j, val, wh in spec:\n"
     "                by.setdefault(int(l), {}).setdefault(int(j), {})[r] = (float(val), wh)\n"
     "        self.d = {}\n"
     "        for l, nd in by.items():\n"
     "            js = sorted(nd)\n"
     '            Dt = torch.full((len(specs), 1, len(js)), float("nan"))\n'
     '            Da = torch.full((len(specs), 1, len(js)), float("nan"))\n'
     "            for c, j in enumerate(js):\n"
     "                for r, (v, wh) in nd[j].items():\n"
     "                    Dt[r, 0, c] = v\n"
     '                    if wh == "all":\n'
     "                        Da[r, 0, c] = v\n"
     "            self.d[l] = (torch.tensor(js).cuda(), Dt.cuda(), Da.cuda())\n"
     "\n"
     "    def _hook(self, l):\n"
     "        def f(mod, args):\n"
     "            if l not in self.d:\n"
     "                return None\n"
     "            idx, Dt, Da = self.d[l]\n"
     "            x = args[0]\n"
     "            if self.alive is not None:\n"
     "                Dt, Da = Dt[self.alive], Da[self.alive]\n"
     "            if Da.shape[0] != x.shape[0]:\n"
     '                raise RuntimeError(f"MeanSet rows {Da.shape[0]} vs batch {x.shape[0]}")\n'
     "            T = x.shape[1]\n"
     "            if self.mask is not None and T > 1:\n"
     "                m = self.mask[self.off:self.off + T]\n"
     "                val = torch.where(m[None, :, None], Dt, Da)\n"
     "            else:\n"
     "                val = Da\n"
     "            x = x.clone()\n"
     "            cur = x[..., idx].float()\n"
     "            x[..., idx] = torch.where(torch.isnan(val), cur, val.expand_as(cur)).to(x.dtype)\n"
     "            return (x,)\n"
     "        return f\n"
     "\n"
     "\n"
     "class StGate:\n"),
]
for a, b in R:
    n = s.count(a)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {a[:70]!r}")
    s = s.replace(a, b)
shutil.copy2(f, f.with_name(f.name + ".pre_rbmean"))
f.write_bytes(s.encode("utf-8"))
print("patched", f)
