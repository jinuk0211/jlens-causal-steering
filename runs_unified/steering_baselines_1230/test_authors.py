import ast
import json
import random
import sys
import warnings
from pathlib import Path

import numpy as np
import torch

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H / "srv"))
import vb_core as V

warnings.filterwarnings("ignore")
U = Path(sys.argv[1])


def lift(path, name, ns):
    f = [x for x in ast.parse((U / path).read_text(encoding="utf-8")).body if isinstance(x, ast.FunctionDef) and x.name == name][0]
    for a in ast.walk(f):
        if isinstance(a, ast.arg):
            a.annotation = None
    exec(compile(ast.Module([f], []), path, "exec"), ns)
    return ns[name]


rng, quiet = np.random.default_rng(3), lambda *a: None
L, D, n = 4, 300, 24
pos, neg = np.round(rng.normal(size=(n, L, D)) + rng.normal(size=(L, D)) * .8, 2), np.round(rng.normal(size=(n, L, D)), 2)
X, y, g = np.concatenate([pos, neg]), np.array([False] * n + [True] * n), [f"p{i}" for i in range(n)] * 2


class Tch:
    max, zeros, count_nonzero, save = torch.max, torch.zeros, torch.count_nonzero, staticmethod(quiet)


class Obj:
    def __init__(self, **k):
        self.__dict__.update(k)


layers = [Obj(mlp=Obj(activation_mask=Obj(data=torch.zeros(D)))) for _ in range(L)]
m = Obj(config=Obj(num_hidden_layers=L, num_attention_heads=1, head_dim=D, hidden_size=D), model=Obj(layers=layers), eval=quiet, device="cpu")
acts = iter([torch.tensor(pos), torch.tensor(neg)])
ns = {"torch": Tch, "tqdm": lambda x: x, "print": quiet, "obtain_act": lambda *a: next(acts)}
lift("aus/steer.py", "sliding_window_indices", ns)
sc, la, ix = lift("aus/steer.py", "MFU_screening", ns)([["q", "a", "b"]] * n, m, None, "", 1, "ffn")
beta = np.stack([V.sign_beta(X[:, l], y, g) for l in range(L)])
d1 = np.abs(np.array(sc).reshape(L, D) - beta).max()
lift("aus/steer.py", "set_MFU", ns)(sc, la, ix, V.AUS_K, 10., m, "ffn")
theirs, ours = np.stack([b.mlp.activation_mask.data.numpy() for b in layers]), np.zeros((L, D))
for l, js in V.top_units(abs(beta), list(range(L)), V.AUS_K).items():
    ours[l, js] = 10. * beta[l, js]
d2 = np.abs(theirs - ours).max()
print("AUSteer: score differs by", d1, "| mask differs by", d2, "| units", int((theirs != 0).sum()))
assert d1 < 1e-6 and d2 < 1e-5 and (theirs != 0).sum() == V.AUS_K

P, N = rng.normal(size=(n, L, 1200)) + rng.normal(size=(L, 1200)), rng.normal(size=(n, L, 1200))
seq = iter([z for i in range(n) for z in (P[i], N[i])])


class Ids(list):
    def to(self, dev):
        return self


def get_out(*a):
    h = next(seq)
    return None, h, None, None, None, np.zeros((L, 200, 2)), h, None, None


r = lift("sadi/steering.py", "select_heads_acts_actups", {"np": np, "make_inputs": lambda t, s: {"input_ids": Ids([[1]])}, "get_out": get_out, "print": quiet})(m, None, [["q", "a", "b"]] * n)
d = np.stack([V.diff(np.concatenate([P, N])[:, l], y, g) for l in range(L)])
same = {tuple(map(int, z)) for z in r[4][:V.SADI_K]} == {(l, j) for l, js in V.top_units(d, list(range(L)), V.SADI_K).items() for j in js}
print("SADI hiddens: same units", same)
assert same
d3 = np.abs((P - N).mean(0) - d).max()
print("CAA and refusal direction: mean difference differs by", d3)
assert d3 < 1e-9

random.seed(42)
for split, size, name in (("train", 128, "128"), ("val", 32, "val32")):
    for k in ("harmful", "harmless"):
        a = random.sample([q["instruction"] for q in json.loads((U / f"rd/dataset/splits/{k}_{split}.json").read_text(encoding="utf-8"))], size)
        assert a == json.loads((H / f"data/rd_{k}_{name}.json").read_text(encoding="utf-8")), k
for f in (H / "third_party/refusal_direction").rglob("*.py"):
    assert f.read_bytes() == (U / "rd" / f.relative_to(H / "third_party/refusal_direction")).read_bytes(), f
print("Refusal direction: their files are unchanged")
print("Refusal instructions: the authors' sample\nAUTHORS_OK")
