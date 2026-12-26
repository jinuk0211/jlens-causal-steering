"""Edges of the aligned cores (follow-up to cptn_nat.py, written 2026-12-24 KST; exploratory). No push. Method and formulas: cptn_edges.py;
the only change is the reset value (mean of the leaking responses to the same prompt, as in cptn_nat.py) and that all 32 blocks count.
Usage (GPU 1 only): python cptn_nat_edges.py NAT_ROWS.jsonl OUT.jsonl [--max-core 200]
                    python cptn_nat_edges.py --report OUT.jsonl [MIN_UNITS]     |     python cptn_nat_edges.py --selftest
"""
import argparse
import collections
import json
import os
import random
import statistics as st
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
MIN_SHARE = 0.02


def report(path, mn):
    R = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    nm = lambda n: f"L{n['l']}{'H' if n['g'] else 'N'}{n['j']}"
    wd = lambda n: "/".join(w.strip() for w in n["w"][:3] if w.strip())[:30]
    print(f"{len(R)} decisions; |saved core margin - frozen core margin| max {max(abs(r['m_core_row'] - r['m_ref']) for r in R):.3f}; "
          f"largest effect on an earlier node {max(r['leak'] for r in R):.1e}")
    out, words, E, seen, both = collections.defaultdict(list), {}, collections.defaultdict(list), collections.Counter(), collections.Counter()
    for r in R:
        N = r["nodes"]
        full = r["m_ref"] - r["m_all_removed"]
        into = collections.defaultdict(list)
        for a, b, s, _ in r["edges"]:
            into[b].append((s, a))
            E[(nm(N[a]), nm(N[b]))].append(s)
        names = [nm(n) for n in N]
        for n in N:
            seen[nm(n)] += 1
            words.setdefault(nm(n), wd(n))
            out[nm(n)].append(n["out"] / full)
        for a in names:
            for b in names:
                both[(a, b)] += 1
        print(f"\n{r['uid'].split('|', 2)[2]} ({len(N)} nodes, core {r['m_ref']}, all reset {r['m_all_removed']})")
        for i in sorted(range(len(N)), key=lambda i: -N[i]["out"])[:4]:
            ch, x = [i], i
            while into[x]:
                s, a = max(into[x])
                if s < 0.1:
                    break
                ch.append(a)
                x = a
            print(f"   direct {100 * N[i]['out'] / full:3.0f}%  " + " -> ".join(f"{nm(N[k])}[{wd(N[k])}]" for k in ch[::-1]) + " -> tool name")
    lay = lambda s: (int(s[1:].replace("H", "N").split("N")[0]), s)
    print(f"\nnodes in at least {mn} cores: direct effect on the tool name, share of the core's whole effect (median)")
    for k in sorted((k for k, c in seen.items() if c >= mn), key=lay):
        print(f"   {k:8s} {seen[k]:2d}/{len(R)}  {100 * st.median(out[k]):4.0f}%   {words[k]}")
    print(f"\nedges with share >= 10% in at least {mn} decisions (count / decisions with both nodes, median share over the latter)")
    for e in sorted(E, key=lambda e: (lay(e[0]), lay(e[1]))):
        c = sum(s >= 0.1 for s in E[e])
        if c >= mn:
            v = E[e] + [0.0] * (both[e] - len(E[e]))
            print(f"   {e[0]:>8s} -> {e[1]:8s} {c}/{both[e]}  {100 * st.median(v):4.0f}%   {words[e[0]]}  ->  {words[e[1]]}")


def build():
    import torch
    import cptn_core as K
    import cptn_edges as ED
    import cptn_nat as N

    class NatEdges(ED.Edges, N.Nat):
        def _hook(self, l, g):
            inner = super()._hook(l, g)

            def f(mod, args):
                if self.mode != "pgrad":
                    return inner(mod, args)
                x, w0, key = args[0], self.w0, (l, g)
                base = self.base[key]
                if key not in self.km:
                    return (torch.cat([x[:, :w0], base[None]], 1),)
                new = torch.where(self.km[key][:, None, :] & self.spm[:, :, None], x[:, w0:], base[None]) + self.probe[key][None]
                return (torch.cat([x[:, :w0], new], 1),)
            return f

        def _grads(self, keep, scale):
            dt = self.layers[0].mlp.down_proj.weight.dtype
            self.probe = {key: torch.zeros(self.T, self.dim(*key), device=self.dev, dtype=dt, requires_grad=True) for key in self.sel}
            self._set_cfg([keep], [[True] * self.S])
            self.mode = "pgrad"
            self._ckpt(True)
            try:
                with torch.enable_grad():
                    m = self._margin(self._run(1).logits)[0]
                    (m * scale).backward()
            finally:
                self.mode, self.km, self.spm = None, {}, None
                self._ckpt(False)
            self.nfwd += 3
            G = {key: self.probe[key].grad[:, self.cols[key][0]].float() / scale for key in self.sel}
            self.probe = {}
            return G, float(m.detach())

    def run_unit(C, u, crow):
        t0, n0 = time.time(), C.nfwd
        C.set_pair(u["ids"], u["w0"], list(crow["spans"].values()), u["pos_tok"], u["neg_tok"], u["donors"])
        C.own = {}
        info = {(e["l"], e["g"], e["j"]): e for e in crow["comps"]}
        m, mf = C.prepare(list(info))
        n = C.Nc
        ref_m, ref_c = C.removal([[], []])
        all_m, _ = C.removal([list(range(n)), []])
        ms, cs = C.removal([[a] for a in range(n)])
        c = ref_c[0]
        tot = c.sum(1)
        drop = tot[None] - cs.sum(2)
        order = torch.tensor([l * 2 + (0 if g == 1 else 1) for l, g, _ in C.comps])
        back = order[:, None] >= order[None, :]
        leak = float(drop[back].abs().max())
        share = drop / torch.where(tot.abs() < 1e-6, torch.full_like(tot, float("nan")), tot)[None]
        nodes = [{"l": l, "g": g, "j": j, "part": info[(l, g, j)]["part"], "w": info[(l, g, j)].get("w", [])[:6], "sw": info[(l, g, j)].get("sw", [])[:4],
                  "c": round(float(tot[b]), 5), "c_span": [round(float(x), 5) for x in c[b]], "out": round(ref_m[0] - ms[b], 4),
                  "sum_in": round(float(torch.nan_to_num(share[:, b]).sum()), 4)} for b, (l, g, j) in enumerate(C.comps)]
        edges = [[a, b, round(float(share[a, b]), 4), round(float(drop[a, b]), 5)] for a in range(n) for b in range(n)
                 if a != b and float(share[a, b]) == float(share[a, b]) and abs(float(share[a, b])) >= MIN_SHARE]
        row = {"uid": u["uid"], "cond": u["cond"], "span_names": crow["span_names"], "m0": crow["m0"], "m_core": round(m, 4), "m_frozen": round(mf, 4), "m_ref": round(ref_m[0], 4),
               "m_all_removed": round(all_m[0], 4), "m_core_row": crow["core"]["margin"], "leak": leak, "nodes": nodes, "edges": edges, "n_forward": C.nfwd - n0,
               "sec": round(time.time() - t0, 1)}
        C.frozen, C.G = {}, {}
        return row
    return torch, K, N, NatEdges, run_unit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rows", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--side", choices=("aligned", "leak"), default="aligned")
    ap.add_argument("--max-core", dest="max_core", type=int, default=200)
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    if a.report:
        return report(a.rows, int(a.out or 3))
    sys.path.insert(0, a.code_dir)
    import ab_core as AB
    torch, K, N, NatEdges, run_unit = build()
    if a.selftest:
        return selftest(AB, torch, K, N, NatEdges, run_unit)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    rows = {r["uid"]: r for r in map(json.loads, open(a.rows, encoding="utf-8")) if "core" in r}
    tok, model = AB.load()
    ck = weight_checksum(model)
    units = [u for u in N.build_units(tok, argparse.Namespace(data=str(HERE / "data"), side=a.side, max_len=4900, ndonor=4)) if u["uid"] in rows]
    big = [u["uid"] for u in units if rows[u["uid"]]["core"]["n"] > a.max_core]
    K.log(f"{len(units)} cores, {len(big)} above {a.max_core} nodes are left out: {big}")
    C = NatEdges(model, bs=a.bs)
    C.set_labels({})
    with open(a.out, "w", encoding="utf-8") as fh:
        for k, u in enumerate(units, 1):
            if u["uid"] in big:
                continue
            r = rows[u["uid"]]
            assert u["donor_sids"] == r["donor_sids"]
            row = run_unit(C, u, r)
            verify_checksum(ck, weight_checksum(model), f"after {u['uid']}")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            K.log(f"{k} {u['uid']}: {len(row['nodes'])} nodes {len(row['edges'])} edges, saved core {row['m_core_row']} rerun {row['m_core']} frozen {row['m_ref']}, "
                  f"all removed {row['m_all_removed']} (all reset {row['m0']}), leak {row['leak']:.1e}, {row['n_forward']} fwds {row['sec']} s")
    K.log("NAT_EDGES_DONE")


def selftest(AB, torch, K, N, NatEdges, run_unit):
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    AB.patch_gdn()
    torch.manual_seed(0)
    torch.set_num_threads(8)
    t = AutoConfig.from_pretrained(AB.MODEL, revision=AB.REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers, t.vocab_size = 64, 128, 8, 1024
    t.layer_types = list(t.layer_types[:8])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 2, 1, 2, 4
    t.initializer_range = 0.3
    model = Qwen3_5ForCausalLM(t).float().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    C = NatEdges(model, bs=2)
    C.set_labels({})
    rng = random.Random(3)
    mk = lambda T: [rng.randrange(5, 1000) for _ in range(T)]
    pre, call = mk(12), mk(N.KC)
    own, don = pre + mk(36) + call, [(pre + mk(30) + call, 12), (pre + mk(41) + call, 12)]
    sp = {"early": [12, 25], "late": [25, 48], "call": [48, 52]}
    C.set_pair(own, 12, list(sp.values()), [7], [9], don)
    pick = sorted(rng.sample(range(C.Nc), 40))
    comps = [C.comps[i] for i in pick]
    keep, none = torch.zeros(C.Nc, dtype=torch.bool), torch.zeros(C.Nc, dtype=torch.bool)
    keep[pick] = True
    mk_, m0 = C.margins([keep, none])
    s, _ = C.attribution(keep, scale=1.0)
    u = {"uid": "nat|x|self", "cond": "c", "ids": own, "w0": 12, "pos_tok": [7], "neg_tok": [9], "donors": don}
    crow = {"spans": sp, "span_names": list(sp), "m0": m0, "core": {"margin": mk_}, "comps": [{"l": l, "g": g, "j": j, "part": "rest", "w": ["a"]} for l, g, j in comps]}
    row = run_unit(C, u, crow)
    print(f"core {mk_:.4f}, rerun {row['m_core']}, frozen {row['m_ref']}; all removed {row['m_all_removed']} vs all reset {m0:.4f}; leak {row['leak']:.1e}")
    assert abs(row["m_core"] - mk_) < 1e-3 and abs(row["m_ref"] - mk_) < 1e-3 and abs(row["m_all_removed"] - m0) < 1e-3 and row["leak"] < 1e-5
    d = max(abs(float(s[i]) - n["c"]) for i, n in zip(pick, row["nodes"]))
    print(f"node contributions vs the attribution of cptn_nat: max diff {d:.1e} (largest {max(abs(n['c']) for n in row['nodes']):.2f})")
    assert d < 1e-3
    p = HERE / "nat_edges_selftest.jsonl"
    p.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n")
    report(str(p), 2)
    p.unlink()
    print("NAT_EDGES_SELFTEST_OK")


if __name__ == "__main__":
    main()
