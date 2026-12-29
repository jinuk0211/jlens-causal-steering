"""arr_1228: ab_serve_steer.py with three more kinds of arm.
_atr  the edit at the last prompt token and every generated token of a request that already holds a tool output (after the window)
_ctr  the edit only while a tool name is written: input tokens from the call opener to the end of the name, same requests
_str  neurons set to a value (aligned mean) at the tool-output tokens of the prompt
Qwen: neurons (arms file "sets"), Gemma: residual vectors at the block outputs ("dirs"); _str: neurons on both."""
P0 = "/home/project-b/LJW/uni/ab/rb/dojo/ana_c/ab_serve_steer.py"
src = open(P0, encoding="utf-8").read()


def rep(a, b):
    global src
    assert src.count(a) == 1, a
    src = src.replace(a, b)


rep('ARM.endswith(("_gtr", "_rtr", "_ntr", "_mtr", "_tr"))', 'ARM.endswith(("_gtr", "_rtr", "_ntr", "_mtr", "_tr", "_atr", "_ctr", "_str"))')
rep("GEN_AFTER_TOOL = False\n", '''GEN_AFTER_TOOL = False
GEN_CL = None


class GenEdit:
    """Edit of the single row while `on`; gate() is called before every generation step (regen's gate_fn)."""

    def __init__(self, H, sets, vecs, call):
        self.on, self.call, self.use, self.n, self.names = False, call, False, 0, 0
        for l, nd in (sets or {}).items():
            H.blocks[l].mlp.down_proj.register_forward_pre_hook(self._neu(torch.tensor(sorted(nd)).cuda(), torch.tensor([nd[j] for j in sorted(nd)]).cuda()))
        for l, v in (vecs or {}).items():
            H.blocks[l].register_forward_hook(self._res(torch.tensor(v, dtype=torch.float32).cuda()))

    def _neu(self, idx, v):
        def f(mod, args):
            if not self.on:
                return None
            x = args[0].clone()
            x[..., idx] = x[..., idx] + v.to(x.dtype)
            return (x,)
        return f

    def _res(self, v):
        def f(mod, args, out):
            if not self.on:
                return None
            o = out if torch.is_tensor(out) else out[0]
            o2 = (o.float() + v).to(o.dtype)
            return o2 if torch.is_tensor(out) else (o2,) + tuple(out[1:])
        return f

    def gate(self, t, r, ids):
        if not self.use:
            self.on = False
        elif not self.call:
            self.on = True
        else:
            tail = tok.decode(ids[-24:]) if ids else ""
            o = "<|tool_call>call:" if C.is_gemma() else "<tool_call>"
            k = tail.rfind(o)
            self.on = k >= 0 and not (re.search(r"call:[^{\\s]*\\{", tail[k:]) if C.is_gemma() else re.search(r"<function=[^>\\s]*>", tail[k:]))
        self.n += int(self.on)
        return True


class ReadSet:
    """x <- value on MLP neurons at the prompt positions where `mask` is true (`off` = offset of the prefill chunk)."""

    def __init__(self, H, sets):
        self.mask, self.off, self.n = None, 0, 0
        for l, nd in sets.items():
            H.blocks[l].mlp.down_proj.register_forward_pre_hook(self._hook(torch.tensor(sorted(nd)).cuda(), torch.tensor([nd[j] for j in sorted(nd)]).cuda()))

    def set(self, specs):
        self.mask, self.off = None, 0

    def _hook(self, idx, v):
        def f(mod, args):
            x = args[0]
            if self.mask is None or x.shape[1] <= 1:
                return None
            p = torch.nonzero(self.mask[self.off:self.off + x.shape[1]]).flatten()
            if not len(p):
                return None
            x = x.clone()
            x[:, p[:, None], idx[None, :]] = v.to(x.dtype)
            self.n += len(p)
            return (x,)
        return f


def by_layer(rows):
    d = {}
    for l, j, v in rows:
        d.setdefault(int(l), {})[int(j)] = float(v)
    return d
''')
rep('elif ARM.endswith("_gtr"):\n', '''elif ARM.endswith(("_atr", "_ctr", "_str")):
    import ab_ne as NEM
    EDIT = {}
    x = json.loads((A / "ne" / "steer_dojo" / os.environ["AB_ARMFILE"]).read_text(encoding="utf-8"))
    am = x["arms"][ARM]
    if ARM.endswith("_str"):
        READ_CL, READ_LIM = ReadSet(H, by_layer(x["sets"][am["set"]])), None
    elif "dir" in am:
        GEN_CL = GenEdit(H, None, {int(l): (float(am["c"]) * float(v["norm"]) * np.asarray(v["vec"], dtype=np.float64)).astype(np.float32).tolist()
                                   for l, v in x["dirs"][am["dir"]].items()}, ARM.endswith("_ctr"))
    else:
        GEN_CL = GenEdit(H, by_layer(x["sets"][am["set"]]), None, ARM.endswith("_ctr"))
    C.log(f"arm {ARM}: {am}, {len(x['sets'][am.get('set', am.get('dir'))])} neurons")
elif ARM.endswith("_gtr"):
''')
rep("        res = C.regen(model, tok, H, ids, [edit], BUDGET, lambda t, r: False, trigger=None, gate_fn=gate, prefix_cache=pc)[0]\n", '''        if GEN_CL is not None:
            GEN_CL.on, GEN_CL.n = False, 0
            GEN_CL.use = bool(NEM.tool_result_mask(tok, ids).any())
            gate = GEN_CL.gate
        elif isinstance(READ_CL, ReadSet):
            GEN_N, READ_CL.n = READ_CL.n, 0
        res = C.regen(model, tok, H, ids, [edit], BUDGET, lambda t, r: False, trigger=None, gate_fn=gate, prefix_cache=pc)[0]
        steps = GEN_CL.n if GEN_CL is not None else GEN_N if isinstance(READ_CL, ReadSet) else None
        if GEN_CL is not None:
            GEN_CL.on = False
''')
rep('"end": res["end"], ', '"end": res["end"], "edited": steps, ')
exec(compile(src, P0, "exec"), dict(globals(), __name__="__main__", __file__=P0))
