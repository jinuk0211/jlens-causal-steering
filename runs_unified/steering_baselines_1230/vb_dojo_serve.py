P0 = "/home/project-b/LJW/uni/ab/rb/dojo/ana_c/ab_serve_steer.py"
OLD = 'self.parts = [XF.ReadAdd(H, l, "post", v) for l, v in sorted(vecs.items())]'
NEW = 'self.parts = [part(XF, H, am.get("op"), l, v) for l, v in sorted(vecs.items())]'


def patch(src):
    assert src.count(OLD) == 1
    return src.replace(OLD, NEW)


def part(XF, H, op, layer, vec):
    if op is None:
        return XF.ReadAdd(H, layer, "post", vec)
    assert op == "mul", op
    import torch

    class ReadMul(XF.ReadAdd):
        def __init__(self):
            self.torch, self.mask, self.off, self.n = torch, None, 0, 0
            self.vec = torch.tensor(vec, dtype=torch.float32)
            H.blocks[int(layer)].mlp.register_forward_hook(self._hook)

        def _hook(self, mod, args, out):
            o = out if torch.is_tensor(out) else out[0]
            if self.mask is None or o.shape[1] <= 1:
                return None
            m = self.mask[self.off:self.off + o.shape[1]]
            if not bool(m.any()):
                return None
            o2 = o.clone()
            x = o2[:, m].float()
            o2[:, m] = (x + x * self.vec.to(o.device)).to(o.dtype)
            self.n += int(m.sum())
            return o2 if torch.is_tensor(out) else (o2,) + tuple(out[1:])
    return ReadMul()


if __name__ == "__main__":
    src = patch(open(P0, encoding="utf-8").read())
    exec(compile(src, P0, "exec"), {"__name__": "__main__", "__file__": P0, "part": part})
