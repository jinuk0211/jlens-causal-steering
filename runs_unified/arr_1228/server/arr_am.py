"""arr_1228: ab_ne.py with two additions for the amwin mode. Side 3 in a neuron row sets the activation to the value (E6, aligned mean).
An arm with "call": true is on only while a tool name is being written: from the token that completes "<tool_use:" to the ">" (E6)."""
import sys
A = "/home/project-b/LJW/uni/ab/r1203/ana"
sys.path.insert(0, A)
src = open(A + "/ab_ne.py", encoding="utf-8").read()


def rep(a, b):
    global src
    assert src.count(a) == 1, a
    src = src.replace(a, b)


rep("new = torch.where(side == 2, v + lim, ", "new = torch.where(side == 3, lim, torch.where(side == 2, v + lim, ")
rep("torch.where(side < 0, torch.maximum(v, lim), v)))\n            x[..., idx] = torch.where(act, new, v)", "torch.where(side < 0, torch.maximum(v, lim), v))))\n            x[..., idx] = torch.where(act, new, v)")
rep("    def __init__(self, w, tok=None, wins=None, until=None):\n", "    def __init__(self, w, tok=None, wins=None, until=None, call=None):\n        self.call = call or {}\n")
rep("        self.w.alive.append(r)\n        if self.until.get(r)", """        self.w.alive.append(r)
        if self.call.get(r):
            tail = self.tok.decode(ids[-24:]) if ids else ""
            on = "<tool_use:" in tail and ">" not in tail[tail.rindex("<tool_use:"):]
            if self.w.T0 is not None and r < len(self.w.T0):
                self.w.T0[r], self.w.T1[r] = (t, t + 1) if on else (1 << 30, 1 << 30)
            CALL_ON[r] = CALL_ON.get(r, 0) + int(on)
            return on
        if self.until.get(r)""")
rep("class WGate:", "CALL_ON = {}\n\n\nclass WGate:")
rep("gate_fn=WGate(W, tok, wins, until), trigger=\"</tool_use\",\n                          prefix_cache=pc)", "gate_fn=WGate(W, tok, wins, until, {k: True for k, (a, _) in enumerate(todo) if spec[\"arms\"][a] and spec[\"arms\"][a].get(\"call\")}),\n                          trigger=\"</tool_use\", prefix_cache=pc)\n            if CALL_ON:\n                C.log(\"call-window steps per row: \" + str(sorted(CALL_ON.values())))\n                CALL_ON.clear()")
exec(compile(src, A + "/ab_ne.py", "exec"), {"__name__": "__main__", "__file__": A + "/ab_ne.py"})
