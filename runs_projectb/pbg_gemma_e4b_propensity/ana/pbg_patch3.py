"""E4B PB edit fix (12-04 01:2x). G4AM_PROTOCOL.md step 6 (the one change from the Qwen recipe on Gemma): Gemma RMS-normalizes the MLP
output (post_feedforward_layernorm) before it reaches the residual, so a neuron value shift is squashed and erases the rest of the layer's
MLP output. The same residual change is added directly at the output of block l instead: dose x resnorm[l] x u_j per neuron (u_j = unit
gamma-scaled write), summed per layer. On Qwen the shift x_j += dose x resnorm[l] / ||w_j|| gives exactly that residual change.
pb_serve_v4 (Gemma only): an arms file with "radd" ({"<arm>@<setfold>": {layer: vector}}) gets forward hooks on the language-model decoder
layers that add the layer's vector to the edited rows (the same rows as before: site prename) of the block output; no MLP hooks."""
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
    print(f"{name}: patched {old[:60]!r}")


sub("pb_serve_v4.py", '''    if ARM == "base":
        return None
    spec = json.loads((P.PB / ARMFILE).read_text(encoding="utf-8"))
''', '''    global RADD
    if ARM == "base":
        return None
    spec = json.loads((P.PB / ARMFILE).read_text(encoding="utf-8"))
    if P.GEMMA:
        if "radd" not in spec:
            raise SystemExit("Gemma arms file without radd (G4AM step 6: residual add at the block output)")
        RADD = {int(l): v for l, v in spec["radd"][f"{ARM}@{SETFOLD}"].items()}
        return {}
''')
sub("pb_serve_v4.py", 'EDIT_OP = "cap"\nSITES = [EDITPOS]\n', 'EDIT_OP = "cap"\nSITES = [EDITPOS]\nRADD = None\n')
sub("pb_serve_v4.py", '''    for l, (js, lt) in EDIT.items():
        mods[l].register_forward_pre_hook(mk(l, js, lt))
''', '''    for l, (js, lt) in EDIT.items():
        mods[l].register_forward_pre_hook(mk(l, js, lt))
    if RADD:
        blocks = {}
        for name, mod in model.named_modules():
            if any(x in name for x in ("vision", "audio", "visual")):
                continue
            m = re.search(r"layers\\.(\\d+)$", name)
            if m:
                blocks[int(m.group(1))] = mod

        def mkr(l, vec):
            v = torch.tensor(vec, dtype=dt, device=dev)

            def f(module, args, out):
                r = CUR["rows"]
                if r is None:
                    return None
                h = out[0] if isinstance(out, tuple) else out
                h[r] = h[r] + v
                STATS["radd_rows"] = STATS.get("radd_rows", 0) + len(r)
                return None
            return f
        for l, vec in RADD.items():
            blocks[l].register_forward_hook(mkr(l, vec))
        return {"radd_layers": sorted(RADD), "blocks_found": len(blocks), "radd_norms": {l: round(float(np.linalg.norm(v)), 2) for l, v in RADD.items()}}
''')
