"""Chunk-aware SADI edit (official/sadi.py, anchored).  Usage: python patch_sadi_chunk.py <sadi.py>.
Upstream (trace_neuron_patch.patch_rep) replaces the hidden output at the last prompt position t = ntoks - 1 of every layer
during one full-prompt forward.  The agent prefills prompt[:-1] in 4096-token chunks and feeds the last prompt token on its
own, so `h.shape[1] != ntoks` held on every call and nothing was edited.  The patched hook counts absolute positions per
layer and edits whichever forward call contains position ntoks - 1 (once per layer); decode steps stay unedited.  With a
single full-prompt forward it is the upstream edit exactly.  The trace also lists the edited (layer, position) pairs."""

import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()
old = '''    def patch_rep(output: Any, layer: str) -> Any:
        # trace_neuron_patch.patch_rep: h[:, t, :] = torch.tensor(new_mlp_up[ly])
        h = first_tensor(output)
        if h.shape[1] != ntoks:  # decode step: the upstream never edits these
            return output
        ly = names[layer]
        h[:, ntoks - 1, :] = torch.tensor(edit[ly]).to(device=h.device, dtype=h.dtype)
        trace["applied_edits"] += 1  # last prompt position of one layer
        return output
'''
new = '''    seen = {name: 0 for name in names}
    trace["edited_positions"] = []

    def patch_rep(output: Any, layer: str) -> Any:
        # trace_neuron_patch.patch_rep: h[:, t, :] = torch.tensor(new_mlp_up[ly]) at the last prompt position.
        # Chunk-aware: absolute positions are counted per layer, so the edit lands on the forward call that holds
        # position ntoks - 1 (chunked prefill of prompt[:-1], then the last prompt token alone); decode steps are
        # never edited.  With one full-prompt forward this is the upstream edit.
        h = first_tensor(output)
        start = seen[layer]
        seen[layer] = start + h.shape[1]
        t = ntoks - 1 - start
        if not 0 <= t < h.shape[1]:
            return output
        ly = names[layer]
        h[:, t, :] = torch.tensor(edit[ly]).to(device=h.device, dtype=h.dtype)
        trace["applied_edits"] += 1  # last prompt position of one layer
        trace["edited_positions"].append([ly, start + t])
        return output
'''
if text.count(old) != 1:
    raise SystemExit(f"anchor matched {text.count(old)} times")
path.write_text(text.replace(old, new))
print("patched", path)
