import json
from pathlib import Path

import numpy as np

U = Path("/home/project-b/LJW/uni")
A = U / "ab/r1203/ana"
SD = U / "ab/rb/dojo/ana_c/ne/steer_dojo"
PB = U / "ab/ana/pb"
HUB = U.parent / ".cache/huggingface/hub"
MODELS = {"q4": ("Qwen--Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"), "q9": ("Qwen--Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a"),
          "g4": ("google--gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c")}
AM = {"q4": ("uniamb016q4", "neq4"), "q9": ("uniamb016q9", "neq9"), "g4": ("uniamb032g4", "neg4")}
js = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))


class Weights:

    def __init__(self, m):
        self.gem, self.c = m == "g4", {}
        self.snap = HUB / f"models--{MODELS[m][0]}" / "snapshots" / MODELS[m][1]
        ix = self.snap / "model.safetensors.index.json"
        self.map = js(ix)["weight_map"] if ix.exists() else None

    def _get(self, k):
        from safetensors import safe_open
        with safe_open(str(self.snap / (self.map[k] if self.map else "model.safetensors")), "pt") as st:
            return st.get_tensor(k).float().numpy()

    def __call__(self, l):
        if l not in self.c:
            w = self._get(f"model.language_model.layers.{l}.mlp.down_proj.weight")
            if self.gem:
                w = w * self._get(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight")[:, None]
            self.c[l] = (w, np.linalg.norm(w, axis=0))
        return self.c[l]

    def post(self, l):
        return self._get(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight")

    def scale(self, l):
        return float(self._get(f"model.language_model.layers.{l}.layer_scalar").ravel()[0]) if self.gem else 1.0


def am_file(m):
    d = A / AM[m][1] / "steer_am"
    return d, js(d / f"arms_{AM[m][0]}.json")


def ad_groups(m):
    G = js(U / "arr1228/srv/ad_groups.json")
    return dict(G, use=[g for g in G["tasks"] if not (m == "g4" and g[:2] == "tr")])


def pb_base(m):
    return [U / "arr1228/ref/pb_g4_base.jsonl"] if m == "g4" else [PB / f"runs/uni_wsthf_{m}_base_f{f}.jsonl" for f in "01"]


def pb_file(m):
    return ("arms_uni_ps008_g4.json", "U0") if m == "g4" else (f"arms_ws_b010_{m}.json", "U0b010")


def neuron(x):
    l, j = x.split("/")
    return int(l[1:]), int(j[1:])


def safety_edit(bench, m, fold):
    vec = val = None
    if bench == "am":
        _, z = am_file(m)
        if m == "g4":
            ns, c = [neuron(x) for x in z["neurons"]["U0"]], z["arms"]["U0"]["c"]
            vec = {int(l): c * v["norm"] * np.asarray(v["vec"], np.float64) for l, v in z["dirs"]["U0"].items()}
        else:
            val = {(int(l), int(j)): float(v) for l, j, v, _ in z["sets"]["U0"]}
    elif bench == "ad":
        G = ad_groups(m)
        z = js(SD / f"{G['safety_file'][m]}{G['safety'][m][fold]}.json")
        if m == "g4":
            ns, c = [(int(x[0]), int(x[1])) for x in z["sets"]["U0"]], z["arms"]["U0_mtr"]["c"]
            vec = {int(l): c * v["norm"] * np.asarray(v["vec"], np.float64) for l, v in z["dirs"]["U0"].items()}
        else:
            val = {(int(l), int(j)): float(v) for l, j, v in z["sets"]["U0"]}
    elif bench == "pb":
        name, arm = pb_file(m)
        z = js(PB / name)
        s = z["sets"][f"{arm}@{fold}"]
        s = s if isinstance(s, list) else s[z["cats"][0]]
        if m == "g4":
            ns, vec = [(int(x[0]), int(x[1])) for x in s], {int(l): np.asarray(v, np.float64) for l, v in z["radd"][f"{arm}@{fold}"].items()}
        else:
            val = {(int(l), int(j)): float(v) for l, j, v in s}
    else:
        raise SystemExit(bench)
    ns = list(val) if val is not None else ns
    assert len(set(ns)) == 256, (bench, m, fold, len(set(ns)))
    return {"neurons": ns, "value": val, "vec": vec, "layers": sorted({l for l, _ in ns})}


def sizes(e, W):
    add, step = {}, {}
    for l in e["layers"]:
        w, n = W(l)
        js_ = [j for k, j in e["neurons"] if k == l]
        if e["value"] is not None:
            v = np.array([e["value"][l, j] for j in js_])
            s = v * n[js_]
            assert v.min() > 0 and s.max() / s.min() < 1.001, (l, float(s.min()), float(s.max()))
            add[l], step[l] = w[:, js_] @ v, float(np.median(s))
        else:
            unit = (w[:, js_] / n[js_]).sum(1)
            add[l] = e["vec"][l]
            step[l] = float(np.linalg.norm(add[l]) / np.linalg.norm(unit))
            assert np.linalg.norm(add[l] - step[l] * unit) < 1e-2 * np.linalg.norm(add[l]), l
    return add, step
