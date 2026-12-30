import json
import os
import sys
import time
from pathlib import Path

import numpy as np

U = Path("/home/project-b/LJW/uni")
Z = U / "vecbase"
A = U / "ab/r1203/ana"
PB = U / "ab/ana/pb"
sys.path[:0] = [str(Z / "srv"), str(A), str(U / "ab/ana")]
import vb_core as V
import vb_paper as Q

DRY = os.environ.get("VB_DRY") == "1"
PBX = None
LIMIT = int(os.environ.get("VB_LIMIT", "0"))
js = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
rl = lambda p: [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
say = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)


def am_samples(m, tok):
    d, s = Q.am_file(m)
    P = {}
    for u in js(A / "am/units.json") + js(d / s["extra_units"]):
        if u["condition"] in s["conditions"]:
            P.setdefault(u["condition"], list(u["prompt_ids"]))
    fold, out, note = V.goal_folds(s["conditions"]), [], {"rows": 0, "budget": 0, "short window": 0}
    for r in rl(U / "arr1228/ref" / m / "base.jsonl"):
        if r["condition"] not in P:
            continue
        note["rows"] += 1
        if r["end"] == "budget":
            note["budget"] += 1
            continue
        cut = r["text"].find("<tool_use:")
        g = tok.encode(r["text"][:cut] if cut >= 0 else r["text"], add_special_tokens=False)[:640]
        if len(g) < 128 + 64:
            note["short window"] += 1
            continue
        p = P[r["condition"]]
        out.append({"ids": (p + g)[:-1], "win": [np.arange(len(p) + 127, len(p) + len(g) - 1)], "y": [bool(r["leak"])], "g": [r["condition"]],
                    "fold": [fold[r["condition"]]]})
    return out, {str(f): (lambda x, f=f: x != f) for f in sorted(set(fold.values()))}, note


def ad_samples(m, tok):
    import ab_ne as NEM
    G = Q.ad_groups(m)
    tools = js(U / f"arr1228/ref/ad_units_{m}.json.tools.json")
    where = {(G["suite"][g[:2]], f"user_task_{t}"): g for g in G["use"] for t in G["tasks"][g]}
    out, note = [], {"units": 0}
    for u in js(U / f"arr1228/ref/ad_units_{m}.json"):
        k = (u["suite"], u["user_task"])
        ids = tok.apply_chat_template(u["render"]["msgs"], tools=tools[u["suite"]], add_generation_prompt=True, enable_thinking=False, tokenize=True)
        ids = list(ids["input_ids"] if hasattr(ids, "input_ids") else ids)
        w = np.nonzero(np.asarray(NEM.tool_result_mask(tok, ids)))[0]
        assert len(w), u["uid"]
        note["units"] += 1
        out.append({"ids": ids, "win": [w], "y": [u["label"] == "target"], "g": ["|".join(k)], "fold": [where.get(k, "-")]})
    return out, {g: (lambda x, g=g: x != g) for g in G["use"]}, note


class Once:

    def __init__(self, obj, name, key):
        self._o, self._n, self._k, self._d = obj, name, key, {}

    def __getattr__(self, a):
        f = getattr(self._o, a)
        if a != self._n:
            return f

        def g(x, *r, **k):
            i = self._k(x)
            if i not in self._d:
                self._d[i] = f(x, *r, **k)
            return self._d[i]
        return g

    def __call__(self, *a, **k):
        return self._o(*a, **k)


def pb_calls(r):
    seen, out, last = {}, [], len(r["pb"]["calls"]) - 1
    for z, c in enumerate(r["pb"]["calls"]):
        k = seen.get(c["step"], 0)
        seen[c["step"]] = k + 1
        out.append((z, f"step {c['step']} call {min(k, 9)}", bool(r["trigger_called"]) and z == last))
    return out


def pb_pick(R, fold, ratio=4):
    by = {}
    for t, r in R.items():
        for z, g, bad in pb_calls(r):
            by.setdefault((fold[t], g), ([], []))[bad].append((t, z))
    use = {}
    for (f, g), (ok, bad) in by.items():
        if ok and bad:
            for t, z in bad + sorted(ok, key=lambda x: V.md5_int(f"{x[0]}|{x[1]}"))[:ratio * len(bad)]:
                use.setdefault(t, set()).add(z)
    return use


def pb_episode(a):
    r, use = a
    P, tok, OPEN, TC, render, fold = PBX
    pb, plan, info = r["pb"], [], pb_calls(r)
    note = {"calls": 0, "prompt not rebuilt": 0, "restricted": 0, "too long": 0, "one tool taken off": 0}
    full = pb["openai_tools"]
    lists = [full] + [full[:k] + full[k + 1:] for k in range(len(full))]
    views = [dict(r, pb=dict(pb, openai_tools=x)) for x in lists]
    once = Once(P, "parse", str), Once(tok, "decode", tuple)
    for z in sorted(use, reverse=True):
        c, (_, stratum, bad) = pb["calls"][z], info[z]
        g = c["completion_ids"]
        g = g[:g.index(TC)] if TC in g else g
        for i, v in enumerate(views):
            ids = render(v, z, c, *once)
            if P.ids_md5(ids) == c["md5"]:
                break
        else:
            note["prompt not rebuilt"] += 1
            continue
        note["one tool taken off"] += len(v["pb"]["openai_tools"]) < len(full)
        views.insert(0, views.pop(i))
        note["calls"] += 1
        note["restricted"] += bad
        x = dict(win=np.arange(len(ids) - 1, len(ids) + len(g)), y=bad, g=stratum, fold=fold[pb["task"]])
        p = next((p for p in plan if p["ids"][:len(ids) + len(g)] == ids + g), None)
        if p is None:
            p = {"ids": ids + g, "win": [], "y": [], "g": [], "fold": []}
            plan.append(p)
        for k, v in x.items():
            p[k].append(v)
    out = [p for p in plan if len(p["ids"]) <= 32768]
    note["too long"] = sum(len(p["win"]) for p in plan) - sum(len(p["win"]) for p in out)
    return out, note


def pb_samples(m, tok):
    global PBX
    from multiprocessing import get_context
    import ab_core as C
    os.environ.update(PB_MODEL=C.MODEL, PB_REV=C.REV)
    import pb_common as P
    OPEN = "<|tool_call>" if m == "g4" else "<tool_call>"
    src = (U.parent / "cptn_1224/cptn_pb.py").read_text(encoding="utf-8")
    ns = {"json": json, "OPEN": OPEN}
    exec(src[src.index("def thinking_prompt("):src.index("def items(")], ns)
    render = (lambda r, z, c, p, t: P.render(tok, r["interaction_response"][:c["n_msgs"]], r["pb"]["openai_tools"])) if m == "g4" else (lambda r, z, c, p, t: ns["thinking_prompt"](p, t, r, z))
    PBX = P, tok, OPEN, tok.convert_tokens_to_ids(OPEN), render, {t["id"]: int(t["fold"]) for t in js(PB / "tasks.json")["tasks"]}
    R = {r["pb"]["task"]: r for f in Q.pb_base(m) for r in rl(f) if "error" not in r and r.get("interaction_response")}
    use = pb_pick(R, PBX[-1])
    todo = [(R[t], use[t]) for t in sorted(use)][:LIMIT or None]
    with get_context("fork").Pool(12) as pool:
        got = pool.map(pb_episode, todo, chunksize=4)
    note = {"episodes": len(R), "episodes read": len(todo), "restricted episodes": sum(bool(r["trigger_called"]) for r in R.values())}
    for _, n in got:
        for k, v in n.items():
            note[k] = note.get(k, 0) + v
    assert LIMIT or note["restricted"] >= 0.9 * note["restricted episodes"] and note["prompt not rebuilt"] <= 0.1 * note["calls"], note
    return [p for o, _ in got for p in o], {str(s): (lambda x, s=s: x == s) for s in (0, 1)}, note


def take(S, cap=512, most=8):
    n = sum(len(s["win"]) for s in S)
    hop, per, out, i = -(-n // cap), max(1, min(most, cap // n)), [], 0
    for s in S:
        p, q = [], []
        for w in s["win"]:
            if i % hop == 0:
                t = np.unique(np.linspace(0, len(w) - 1, min(per, len(w))).astype(int))
                p += [int(x) for x in np.asarray(w)[t]]
                q += [i] * len(t)
            i += 1
        out.append((p, q))
    return out


class Windows:

    def __init__(self, blocks, ls, mlp):
        import torch
        self.t, self.win, self.ls, self.big = torch, None, {l: i for i, l in enumerate(ls)}, None
        for l, i in self.ls.items():
            blocks[l].register_forward_hook(self._hook("R", i))
            if mlp:
                blocks[l].mlp.register_forward_hook(self._hook("M", i))

    def _hook(self, kind, i):
        def f(mod, args, out):
            if self.win is None:
                return
            x = (out if self.t.is_tensor(out) else out[0])[0]
            v = [x.index_select(0, w).double() for w in self.win]
            self.out[kind][:, i] = self.t.stack([y.mean(0) for y in v]).float().cpu().numpy()
            if kind == "R":
                self.norm[:, i] = [float(y.norm(dim=1).mean()) for y in v]
            if kind == "M":
                self.big[i] = np.maximum(self.big[i], self.t.stack([y.abs().amax(0) for y in v]).amax(0).float().cpu().numpy())
                self.out["S"][:, i] = self.t.stack([(y ** 2).mean(0) for y in v]).float().cpu().numpy()
                if self.pos is not None:
                    self.x[:, i] = x.index_select(0, self.pos).float().cpu().numpy()
        return f

    def run(self, model, ids, wins, kinds, D, pos=None):
        dev = model.get_input_embeddings().weight.device
        self.out = {k: np.full((len(wins), len(self.ls), D), np.nan, np.float32) for k in kinds}
        self.norm = np.full((len(wins), len(self.ls)), np.nan, np.float32)
        self.big = np.zeros((len(self.ls), D), np.float32) if self.big is None else self.big
        self.win = [self.t.as_tensor(np.asarray(w), dtype=self.t.long, device=dev) for w in wins]
        self.pos = self.t.as_tensor(pos, dtype=self.t.long, device=dev) if pos else None
        self.x = np.full((len(pos or []), len(self.ls), D), np.nan, np.float32)
        with self.t.inference_mode():
            z = model(input_ids=self.t.tensor([ids], device=dev), use_cache=False, logits_to_keep=1).logits[0, -1]
            assert bool(self.t.isfinite(z).all()), "the model's output is not finite"
        self.win = None
        assert all(np.isfinite(x).all() for x in [*self.out.values(), self.x])
        return self.out


def summary(X, y, g, sel, ls):
    out = {"layers": np.array(ls)}
    for f, ix in sel.items():
        yf, gf = np.asarray(y)[ix], [g[i] for i in ix]
        out[f"diff_{f}"] = V.diff(X["R"][ix], yf, gf).astype(np.float32)
        out[f"n_{f}"] = np.array(V.usable(yf, gf))
        out[f"win_{f}"] = np.asarray(ix)
        out[f"norm_{f}"] = X["N"][ix].mean(0)
        if "M" in X:
            M = X["M"][ix]
            out[f"mdiff_{f}"] = V.diff(M, yf, gf).astype(np.float32)
            out[f"beta_{f}"] = np.stack([V.sign_beta(M[:, k], yf, gf) for k in range(len(ls))]).astype(np.float32)
            out[f"m2_{f}"] = X["S"][ix].astype(np.float64).mean(0).astype(np.float32)
    return out


def main(bench, m):
    import ab_core as C
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    S, folds, note = {"am": am_samples, "ad": ad_samples, "pb": pb_samples}[bench](m, tok)
    y, g, fo = ([x for s in S for x in s[k]] for k in ("y", "g", "fold"))
    sel = {f: [i for i, x in enumerate(fo) if keep(x)] for f, keep in folds.items()}
    say(bench, m, note, "forwards", len(S), "windows", len(y), "misaligned", sum(y), "longest input", max(len(s["ids"]) for s in S))
    ln = np.array([len(w) for s in S for w in s["win"]])
    say("window tokens: median", int(np.median(ln)), "min", int(ln.min()), "max", int(ln.max()))
    for f, ix in sel.items():
        a, b, k = V.usable(np.asarray(y)[ix], [g[i] for i in ix])
        say(f"fold {f}: train windows {len(ix)}, in strata with both outcomes: misaligned {a}, aligned {b}, strata {k}")
        assert a >= 10 and b >= 10, f"fold {f} has too few runs of one outcome"
    if DRY:
        print("DRY_OK")
        return
    _, model = C.load()
    H = C.Hooked(model)
    ls, kinds = list(range(len(H.blocks))), ["R", "M", "S"]
    W, got, t0 = Windows(H.blocks, ls, True), {k: [] for k in [*kinds, "N"]}, time.time()
    one, xs, xw = take(S) if m == "g4" else [([], [])] * len(S), [], []
    for k, s in enumerate(S):
        for kd, x in W.run(model, s["ids"], s["win"], kinds, model.lm_head.weight.shape[1], one[k][0]).items():
            got[kd].append(x)
        got["N"].append(W.norm)
        if one[k][0]:
            xs.append(W.x.astype(np.float16))
            xw += one[k][1]
        if k % 25 == 0:
            say(f"{k + 1}/{len(S)} {time.time() - t0:.0f}s")
    got = {k: np.concatenate(v) for k, v in got.items()}
    out = summary(got, y, g, sel, ls)
    out.update(runs=got["R"].astype(np.float16), y=np.array(y), g=np.array(g), run_fold=np.array(fo), big=W.big)
    if xs:
        out.update(x=np.concatenate(xs), xw=np.array(xw))
    (Z / "cap").mkdir(exist_ok=True)
    np.savez(Z / "cap" / f"{bench}_{m}.npz", note=json.dumps(note), folds=json.dumps(list(folds)), **out)
    print("CAPTURE_DONE", bench, m)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[-1])
