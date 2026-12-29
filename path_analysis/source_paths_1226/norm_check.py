"""plain length normalisation against the kernel's own: same whole-model odds and same losses? (one text of 896 tokens)"""
import torch, time
import cptn_prune as Q
E, T = Q.begin("am")
import fla.ops.gated_delta_rule.chunk as K
import fla.modules.l2norm as N
new = K.l2norm_fwd, K.l2norm_bwd
x = torch.randn(4, 77, 32, 128, device="cuda", dtype=torch.bfloat16); d = torch.randn_like(x)
for a, b in ((new, (N.l2norm_fwd, N.l2norm_bwd)),):
    (y, r), (z, q) = a[0](x), b[0](x)
    print("forward", float((y - z).float().abs().max()), float((r - q).abs().max()), "backward", float((a[1](y, r, d) - b[1](z, q, d)).float().abs().max()), y.dtype, z.dtype, r.shape, q.shape)
t = next(t for t in T if t["case"] == "P")
v = {}
for name, f in (("plain", new), ("kernel", (N.l2norm_fwd, N.l2norm_bwd))):
    K.l2norm_fwd, K.l2norm_bwd = f
    E.load(t)
    sw = torch.zeros(4, E.Nc, dtype=torch.bool, device="cuda"); g = torch.Generator(device="cuda").manual_seed(0)
    sw[1:] = torch.rand(3, E.Nc, device="cuda", generator=g) < torch.tensor([.1, .5, .9], device="cuda")[:, None]
    t0 = time.time(); v[name] = E.eval(t, sw)[:, :2], t["_kl"]; print(name, v[name], round(time.time() - t0, 1), "s")
print("NORM_CHECK", float((v["plain"][0] - v["kernel"][0]).abs().max()))
from pathlib import Path; Path("prune_try/norm.done").write_text("ok")
