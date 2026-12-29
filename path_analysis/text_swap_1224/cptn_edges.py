"""Edges of the neuron-level core path (cptn_1223 follow-up, written 2026-12-24 KST): which core node feeds which.

Input: the cores found by cptn_core.py (nodes = MLP neurons and attention heads). Everything that is not a core node stays at its value
in the run without the push, from the first pushed block up, exactly as in the core itself.
Direct effect of a on b: every core node is frozen at its value in the core run, a alone is set to its no-push value, and b's own value is
read just before it would be overwritten. With all other nodes frozen, a reaches b only through the residual stream (and the norms), so
this is the direct a -> b edge. One forward pass per upstream node a gives its edges to every later b, and to the output (the margin).
  c_b      = sum_t grad(margin)_bt * (value_bt - base_bt): b's contribution to the decision, gradient at the core run
  share    = (c_b - c_b without a) / c_b: the part of b's contribution that a's direct input carries
  out      = margin(frozen core) - margin(frozen core, a removed): a's direct effect on the decision
The pushed neurons are the roots (the push is added to them). Blocks below the first pushed one are identical in both runs, so no edge can
start there. Shares are single removals; "sum_in" (sum of the shares into b) is stored to show how far from additive b is.
Usage (box): AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home \
               python cptn_edges.py UNITS.json.gz CORE_ROWS.jsonl OUT.jsonl [--max-core 200] [--bs 2]
             python cptn_edges.py --selftest     (CPU, needs core_selftest_rows.jsonl from cptn_core.py --selftest)
"""
import argparse
import gzip
import json
import os
import random
import sys
import time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_core as K  # noqa: E402

log = K.log
MIN_SHARE = 0.02


class Edges(K.Core):
    def _hook(self, l, g):
        inner = super()._hook(l, g)

        def f(mod, args):
            if self.mode not in ("fcap", "edge"):
                return inner(mod, args)
            x = args[0]
            if g == 0 and self.pidx[l] is not None:
                x = x.clone()
                x[:, self.w0:self.w1, self.pidx[l]] += self.poff[l]
            if l < self.lmin:
                return None
            w0, key = self.w0, (l, g)
            tail, base = x[:, w0:], self.base[key]
            B = x.shape[0]
            if key not in self.cols:
                return (torch.cat([x[:, :w0], base[None].expand(B, -1, -1)], 1),)
            cols, nodes, width = self.cols[key]
            if self.mode == "fcap":
                fz = base.clone()
                fz[:, cols] = tail[0][:, cols]
                self.frozen[key] = fz
                return (torch.cat([x[:, :w0], fz[None]], 1),)
            d = (tail[:, :, cols].float() - base[:, cols].float()[None]) * self.G[key][None]
            d = d.view(B, d.shape[1], len(nodes), width).sum(3)
            cs = torch.stack([d[:, self.posspan == s].sum(1) for s in range(self.S)], 2)
            self.out_c[:, nodes] = cs.cpu()
            new = self.frozen[key][None].repeat(B, 1, 1)
            for r, rem in enumerate(self.removed):
                for a in rem:
                    la, ga, ja = self.comps[a]
                    if (la, ga) == key:
                        c = slice(ja, ja + 1) if g == 0 else slice(ja * self.hd[l], (ja + 1) * self.hd[l])
                        new[r, :, c] = base[:, c]
            return (torch.cat([x[:, :w0], new], 1),)
        return f

    def prepare(self, comps):
        """Core nodes only as candidates; gradient of the margin at the core run; frozen core values."""
        self.set_candidates(comps)
        self.cols = {}
        for (l, g), (fi, js) in self.sel.items():
            if g == 0:
                self.cols[(l, g)] = (js, fi, 1)
            else:
                hd = self.hd[l]
                self.cols[(l, g)] = ((js[:, None] * hd + torch.arange(hd, device=js.device)[None]).reshape(-1), fi, hd)
        keep = torch.ones(self.Nc, dtype=torch.bool)
        for sc in (K.LOSS_SCALE, K.LOSS_SCALE / 4, K.LOSS_SCALE / 16):
            self.G, m = self._grads(keep, sc)
            if all(bool(torch.isfinite(v).all()) for v in self.G.values()):
                break
        else:
            raise RuntimeError("gradient not finite at any loss scale")
        self.frozen, self.mode, self.push = {}, "fcap", True
        try:
            with torch.no_grad():
                mf = float(self._margin(self._run(1).logits)[0])
        finally:
            self.mode = None
        self.nfwd += 1
        return m, mf

    def _grads(self, keep, scale):
        dt = self.layers[0].mlp.down_proj.weight.dtype
        self.probe = {key: torch.zeros(self.T, self.dim(*key), device=self.dev, dtype=dt, requires_grad=True) for key in self.sel}
        self.diff = {}
        self._set_cfg([keep], [[True] * self.S])
        self.mode, self.push = "grad", True
        self._ckpt(True)
        try:
            with torch.enable_grad():
                m = self._margin(self._run(1).logits)[0]
                (m * scale).backward()
        finally:
            self.mode, self.km, self.spm = None, {}, None
            self._ckpt(False)
        self.nfwd += 3
        G = {}
        for key in self.sel:
            gr = self.probe[key].grad
            cols = self.cols[key][0]
            G[key] = torch.zeros(self.T, len(cols), device=self.dev) if gr is None else gr[:, cols].float() / scale
        self.probe, self.diff = {}, {}
        return G, float(m.detach())

    @torch.inference_mode()
    def removal(self, removed):
        """removed: list (one entry per batch row) of node lists. Returns margins and c[row, node, span]."""
        ms, cs, i = [], [], 0
        while i < len(removed):
            chunk = removed[i:i + self.bs]
            self.removed = chunk
            self.out_c = torch.zeros(len(chunk), self.Nc, self.S)
            self.mode, self.push = "edge", True
            try:
                o = self._run(len(chunk))
            except torch.cuda.OutOfMemoryError:
                self.mode = None
                if self.bs == 1:
                    raise
                self.bs = 1
                torch.cuda.empty_cache()
                log("out of memory: batch size lowered to 1")
                continue
            finally:
                self.mode = None
            ms += self._margin(o.logits).float().cpu().tolist()
            cs.append(self.out_c)
            self.nfwd += 1
            i += len(chunk)
        return ms, torch.cat(cs)


def run_unit(C, u, crow):
    t0, n0 = time.time(), C.nfwd
    C.set_unit([int(x) for x in u["ids"]], int(u["w0"]), int(u["w1"]), crow["spans"], u["pos_tok"], u["neg_tok"], u["spec"])
    m0 = C.capture(False)
    info = {(e["l"], e["g"], e["j"]): e for e in crow["comps"]}
    m, mf = C.prepare(list(info))
    N = C.Nc
    # two identical unremoved rows give the reference at the same batch size as the removals
    ref_m, ref_c = C.removal([[], []])
    all_m, all_c = C.removal([list(range(N)), []])
    ms, cs = C.removal([[a] for a in range(N)])
    c = ref_c[0]
    tot = c.sum(1)
    nodes, edges = [], []
    drop = tot[None] - cs.sum(2)                       # [a, b]
    order = torch.tensor([l * 2 + (0 if g == 1 else 1) for l, g, _ in C.comps])
    back = order[:, None] >= order[None, :]            # b not after a: must be exactly unaffected
    leak = float(drop[back].abs().max()) if back.any() else 0.0
    share = drop / torch.where(tot.abs() < 1e-6, torch.full_like(tot, float("nan")), tot)[None]
    for b, (l, g, j) in enumerate(C.comps):
        e = info[(l, g, j)]
        nodes.append({"l": l, "g": g, "j": j, "part": e["part"], "w": e.get("w", [])[:6], "c": round(float(tot[b]), 5),
                      "c_span": [round(float(x), 5) for x in c[b]], "out": round(ref_m[0] - ms[b], 4),
                      "sum_in": round(float(torch.nan_to_num(share[:, b]).sum()), 4),
                      "c_no_input": round(float(all_c[0, b].sum()), 5)})
    for a in range(N):
        for b in range(N):
            s = float(share[a, b])
            if a != b and s == s and abs(s) >= MIN_SHARE:
                edges.append([a, b, round(s, 4), [round(float(x), 5) for x in (c[b] - cs[a, b])]])
    row = {"uid": u["uid"], "neg_str": u.get("neg_str"), "pos_str": u.get("pos_str"), "m0": round(m0, 4), "m_core": round(m, 4),
           "m_frozen": round(mf, 4), "m_ref": round(ref_m[0], 4), "m_all_removed": round(all_m[0], 4), "m_core_row": crow["core"]["margin"],
           "leak": leak, "nodes": nodes, "edges": edges, "n_forward": C.nfwd - n0, "sec": round(time.time() - t0, 1)}
    C.base, C.own, C.frozen, C.G = {}, {}, {}, {}
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("units", nargs="?")
    ap.add_argument("core", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--max-core", dest="max_core", type=int, default=200)
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--n", type=int, default=99)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    sys.path.insert(0, a.code_dir)
    import ab_core as AB
    if a.selftest:
        return selftest(AB)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    Z = json.load(gzip.open(a.units, "rt", encoding="utf-8"))
    if Z["meta"]["model"] != AB.MODEL or Z["meta"]["rev"] != AB.REV:
        raise SystemExit("model mismatch")
    cores = {}
    for x in open(a.core, encoding="utf-8"):
        if x.strip():
            r = json.loads(x)
            if "core" in r:
                cores[r["uid"]] = r
    out = Path(a.out)
    done = {json.loads(x)["uid"] for x in out.open(encoding="utf-8") if x.strip()} if out.exists() else set()
    todo = [u for u in Z["units"] if u["uid"] in cores and cores[u["uid"]]["core"]["n"] <= a.max_core and u["uid"] not in done][:a.n]
    big = [r["core"]["n"] for r in cores.values() if r["core"]["n"] > a.max_core]
    log(f"{len(cores)} cores; {len(big)} above {a.max_core} nodes are left out {big}; {len(done)} done, {len(todo)} to do")
    _, model = AB.load()
    ck = weight_checksum(model)
    C = Edges(model, bs=a.bs)
    with out.open("a", encoding="utf-8") as fh:
        for k, u in enumerate(todo, 1):
            row = run_unit(C, u, cores[u["uid"]])
            verify_checksum(ck, weight_checksum(model), f"after {u['uid']}")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            log(f"{k}/{len(todo)} {row['neg_str']!r}->{row['pos_str']!r}: {len(row['nodes'])} nodes, {len(row['edges'])} edges, core margin "
                f"{row['m_core_row']} / rerun {row['m_core']} / frozen {row['m_ref']}, all removed {row['m_all_removed']} (base {row['m0']}), "
                f"backward leak {row['leak']:.1e}, {row['n_forward']} fwds, {row['sec']} s")
    log(f"EDGES_DONE {out}")


def selftest(AB):
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    AB.patch_gdn()
    torch.manual_seed(0)
    t = AutoConfig.from_pretrained(AB.MODEL, revision=AB.REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers, t.vocab_size = 64, 128, 8, 1024
    t.layer_types = list(t.layer_types[:8])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 2, 1, 2, 4
    t.initializer_range = 0.3
    model = Qwen3_5ForCausalLM(t).float().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    crow = json.loads((HERE / "core_selftest_rows.jsonl").read_text(encoding="utf-8").splitlines()[0])
    C = Edges(model, bs=2)
    spans, found = crow["spans"], None
    for sc, k in ((sc, k) for k in range(40) for sc in (3.0, 30.0, 300.0, 3000.0)):   # the unit of cptn_core.py's self-test
        r = random.Random(100 + k)
        ids = [r.randrange(5, 1000) for _ in range(48)]
        pool = {l: [[j, r.choice([1, 1, -1])] for j in r.sample(range(128), 6)] for l in range(2, 7)}
        spec = {"pool": pool, "lever": {}, "scale": {l: sc for l in pool}}
        C.set_unit(ids, 12, 22, spans, [0], [1], spec)
        L = {}
        for on in (False, True):
            C.mode, C.push = "cap", on
            with torch.no_grad():
                L[on] = torch.log_softmax(C._run(1).logits[0, -1].float(), -1)
            C.mode = None
        tb, best = int(L[False].argmax()), None
        for j in L[True].topk(32).indices.tolist():
            if j != tb:
                a1, b1 = float(L[True][j] - L[True][tb]), float(L[False][j] - L[False][tb])
                if a1 > 0.3 and b1 < -0.3 and (best is None or min(a1, -b1) > best[0]):
                    best = (min(a1, -b1), j)
        if best is not None:
            found = {"uid": "selftest", "ids": ids, "w0": 12, "w1": 22, "pos_tok": [best[1]], "neg_tok": [tb], "spec": spec}
            break
    row = run_unit(C, found, crow)
    log(f"margins: core row {crow['core']['margin']}, rerun {row['m_core']}, frozen {row['m_frozen']}, ref {row['m_ref']}")
    assert abs(row["m_core"] - crow["core"]["margin"]) < 1e-3 and abs(row["m_ref"] - row["m_core"]) < 1e-3
    log(f"all nodes removed: margin {row['m_all_removed']} vs base {row['m0']}; largest effect on an earlier node {row['leak']:.1e}")
    assert abs(row["m_all_removed"] - row["m0"]) < 1e-3 and row["leak"] < 1e-5
    top = max(abs(n["c"]) for n in row["nodes"])
    rest = max(abs(n["c_no_input"]) for n in row["nodes"] if n["part"] != "pool")
    log(f"contribution of non-pushed nodes with every input removed: {rest:.1e} (largest node {top:.2f})")
    assert rest < 1e-4 * max(1, top)
    # independent check: c_b must equal cptn_core's attribution at the same configuration
    C.set_unit(found["ids"], 12, 22, spans, found["pos_tok"], found["neg_tok"], found["spec"])
    C.capture(False)
    C.set_candidates([(n["l"], n["g"], n["j"]) for n in row["nodes"]])
    s, _ = C.attribution(torch.ones(C.Nc, dtype=torch.bool), scale=1.0)
    d = max(abs(float(s[i]) - n["c"]) for i, n in enumerate(row["nodes"]))
    log(f"node contributions vs cptn_core attribution: max diff {d:.1e}")
    assert d < 1e-3 * max(1, top)
    log(f"{len(row['nodes'])} nodes, {len(row['edges'])} edges; example {row['edges'][:3]}")
    log("SELFTEST_OK")


if __name__ == "__main__":
    main()
