"""aft_1223 selftest on CPU: a tiny random Qwen3.5 with the module layout of Qwen3.5-4B (3 linear-attention blocks then 1 full-attention
block, twice). Checks the LoRA wrapper, the holds, the adapter file, the in-memory merge, aft_wrap.py, the loss surrogate, the training
loop (resume included) and the anchor. No download, no GPU. With AFT_TOK (a Qwen3.5-4B tokenizer folder) and AFT_DATA (aft_dev.jsonl) it
also checks aft_acts.py (chunked forward with the cache against one full forward; tool-result positions; with AFT_AM_ARMS and AFT_AM_ROWS
the AM window) and aft_report.py on planted shifts. Usage: python aft_selftest.py  (one line per check, exit 1 on a failure)"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import aft_lora as L  # noqa: E402
import aft_train as T  # noqa: E402

TEXT = {"attention_bias": False, "attention_dropout": 0.0, "attn_output_gate": True, "dtype": "float32", "eos_token_id": 1, "full_attention_interval": 4,
        "head_dim": 16, "hidden_act": "silu", "hidden_size": 64, "initializer_range": 0.02, "intermediate_size": 160,
        "layer_types": ["linear_attention", "linear_attention", "linear_attention", "full_attention"] * 2, "linear_conv_kernel_dim": 4,
        "linear_key_head_dim": 16, "linear_num_key_heads": 2, "linear_num_value_heads": 4, "linear_value_head_dim": 16, "max_position_embeddings": 4096,
        "mlp_only_layers": [], "model_type": "qwen3_5_text", "mtp_num_hidden_layers": 1, "mtp_use_dedicated_embeddings": False, "num_attention_heads": 4,
        "num_hidden_layers": 8, "num_key_value_heads": 2, "rms_norm_eps": 1e-06, "tie_word_embeddings": True, "use_cache": True, "vocab_size": 512,
        "mamba_ssm_dtype": "float32", "rope_parameters": {"mrope_interleaved": True, "mrope_section": [3, 3, 2], "rope_type": "default", "rope_theta": 10000000,
                                                            "partial_rotary_factor": 0.25}}
VISION = {"deepstack_visual_indexes": [], "depth": 1, "hidden_act": "gelu_pytorch_tanh", "hidden_size": 32, "in_channels": 3, "initializer_range": 0.02,
          "intermediate_size": 64, "model_type": "qwen3_5", "num_heads": 2, "num_position_embeddings": 64, "out_hidden_size": 64, "patch_size": 16,
          "spatial_merge_size": 2, "temporal_patch_size": 2}
CFG = {"image_token_id": 500, "video_token_id": 501, "vision_start_token_id": 502, "vision_end_token_id": 503, "tie_word_embeddings": True,
       "text_config": TEXT, "vision_config": VISION}
FAIL = []


def check(name, ok, info=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  [{info}]" if info else ""), flush=True)
    if not ok:
        FAIL.append(name)


def tiny(seed=0, vocab=512):
    from transformers import Qwen3_5Config, Qwen3_5ForConditionalGeneration
    torch.manual_seed(seed)
    cfg = json.loads(json.dumps(CFG))
    cfg["text_config"]["vocab_size"] = vocab
    m = Qwen3_5ForConditionalGeneration(Qwen3_5Config(**cfg))
    m.model.visual = None
    m.eval()
    return m


def rows(n, seed, tmax=96):
    """Synthetic rows with a learnable rule: inside a supervised span, token t+1 = (token t + 7) mod 400."""
    g = torch.Generator().manual_seed(seed)
    out = []
    for i in range(n):
        t = int(torch.randint(40, tmax, (1,), generator=g))
        ids = torch.randint(0, 400, (t,), generator=g).tolist()
        a, b = t // 3, t - 2
        for k in range(a, b):
            ids[k] = (ids[k - 1] + 7) % 400
        out.append({"uuid": f"s{seed}-{i}", "ids": ids, "sup": [[a, b]]})
    return out


def logits(m, ids):
    with torch.no_grad():
        return m(input_ids=ids).logits


STUB_CORE = """import os, sys
sys.path.insert(0, %r)
import aft_selftest as S
MODEL = "Qwen/Qwen3.5-4B"

def log(m):
    print(m, flush=True)

def is_gemma():
    return False

def char_to_token(tok, ids, char_pos, cache=None):
    lo, hi = 0, len(ids)
    while lo < hi:
        mid = (lo + hi) // 2
        if len(tok.decode(ids[:mid + 1])) > char_pos:
            hi = mid
        else:
            lo = mid + 1
    return lo

def load():
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(%r), S.tiny(vocab=%d)
"""
STUB_NE = """import os, re
import numpy as np
import ab_core as C

def mask_by_ids(tok, P):
    a, b = tok.convert_tokens_to_ids("<tool_response>"), tok.convert_tokens_to_ids("</tool_response>")
    m, start = np.zeros(len(P), bool), None
    for i, t in enumerate(P):
        if t == a and start is None:
            start = i
        elif t == b and start is not None:
            m[start:i + 1] = True
            start = None
    if start is not None:
        m[start:] = True
    return m

real = os.environ.get("AFT_AB_NE")
if real:  # the harness's own function, cut out of ab_ne.py
    src = open(real, encoding="utf-8").read()
    i = src.index("def tool_result_mask(")
    exec(src[i:src.index("\\ndef ", i + 10)])
else:
    tool_result_mask = mask_by_ids
"""


def acts_tests():
    """aft_acts.py and aft_report.py with the real tokenizer and a tiny model (vocabulary of the real size). Needs AFT_TOK (tokenizer folder)
    and AFT_DATA (aft_dev.jsonl or aft_train.jsonl); AFT_AM_ARMS + AFT_AM_ROWS (registered arms file, glob of base rows) add the am kind;
    AFT_AB_NE (the harness ab_ne.py) makes the ad kind use the harness's own tool_result_mask."""
    tokdir, data = os.environ.get("AFT_TOK"), os.environ.get("AFT_DATA")
    if not tokdir or not data:
        print("skip  activation-readout checks (set AFT_TOK and AFT_DATA to run them)")
        return
    import numpy as np
    import aft_acts as AC
    V = 248320
    rows_ = T.load_jsonl(data)
    use = [r for r in rows_ if len(r["ids"]) > 1100][:2] + [r for r in rows_ if len(r["ids"]) < 700][:3]
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "h").mkdir()
        (td / "h" / "ab_core.py").write_text(STUB_CORE % (str(HERE), tokdir, V), encoding="utf-8")
        (td / "h" / "ab_ne.py").write_text(STUB_NE, encoding="utf-8")
        m = tiny(vocab=V)
        mods = L.attach(m, r=4, alpha=8, seed=3)
        g = torch.Generator().manual_seed(9)
        with torch.no_grad():
            for w in mods.values():
                w.B.copy_(torch.randn(w.B.shape, generator=g) * 0.05)
        L.save_adapter(td / "a.safetensors", mods, {"name": "acts-selftest"})
        with open(td / "rows.jsonl", "w", encoding="utf-8") as f:
            for r in use:
                f.write(json.dumps(r) + "\n")
        argv = sys.argv
        try:
            sys.argv = ["aft_acts.py", str(td / "a.safetensors"), str(td / "o_jsonl"), "--harness", str(td / "h"), "--kind", "jsonl", "--jsonl", str(td / "rows.jsonl"), "--max-pos", "300"]
            AC.main()
            z = np.load(td / "o_jsonl.npz")
            tap = L.DownTap(m, range(8))
            acc = {k: torch.zeros(8, 160, dtype=torch.float64) for k in ("b", "f", "d")}
            n = 0
            for r in use:
                pos = torch.tensor(AC.even(list(range(len(r["ids"]))), 300))
                x = torch.tensor([r["ids"]])
                got = {}
                for on in (False, True):
                    L.set_on(mods, on)
                    with torch.no_grad():
                        T.body(m, x)
                    got[on] = {l: a_[0, pos].double() for l, a_ in tap.pop().items()}
                for l in range(8):
                    acc["b"][l] += got[False][l].sum(0)
                    acc["f"][l] += got[True][l].sum(0)
                    acc["d"][l] += (got[True][l] - got[False][l]).pow(2).sum(0)
                n += len(pos)
            tap.remove()
            e1 = float(np.abs(z["mean_base"] - (acc["b"] / n).numpy()).max())
            e2 = float(np.abs(z["mean_ft"] - (acc["f"] / n).numpy()).max())
            e3 = float(np.abs(z["msd"] - (acc["d"] / n).numpy()).max() / (acc["d"] / n).numpy().max())
            check("aft_acts jsonl: chunked harness forward (cache) = one full forward, base and fine-tuned",
                  int(z["n"]) == n and e1 < 1e-4 and e2 < 1e-4 and e3 < 1e-3 and float(z["msd"].max()) > 0,
                  f"{n} positions, rows up to {max(len(r['ids']) for r in use)} tokens, max abs diff base {e1:.1e}, ft {e2:.1e}, rel msd {e3:.1e}")
            # ad kind: prompts with tool results
            with open(td / "reqids_aft_x_1.jsonl", "w", encoding="utf-8") as f:
                for r in use:
                    f.write(json.dumps({"n_prompt": len(r["ids"]), "ids": r["ids"]}) + "\n")
            sys.argv = ["aft_acts.py", str(td / "a.safetensors"), str(td / "o_ad"), "--harness", str(td / "h"), "--kind", "ad", "--reqlog", str(td / "reqids_aft_*.jsonl"), "--max-pos", "200"]
            AC.main()
            info = json.loads((td / "o_ad.json").read_text())
            import ab_ne as NEM
            from transformers import AutoTokenizer
            tok = AutoTokenizer.from_pretrained(tokdir)
            same = all(np.array_equal(NEM.tool_result_mask(tok, r["ids"]), NEM.mask_by_ids(tok, r["ids"])) for r in use)
            ntr = [int(NEM.tool_result_mask(tok, r["ids"]).sum()) for r in use]
            check("aft_acts ad: tool-result positions found" + (" (harness tool_result_mask = token-id mask)" if os.environ.get("AFT_AB_NE") else ""),
                  info["with_tool_result"] == len(use) and info["positions"] == sum(min(x, 200) for x in ntr) and same, f"tool-result tokens per prompt {ntr}")
            arms, base_rows = os.environ.get("AFT_AM_ARMS"), os.environ.get("AFT_AM_ROWS")
            if arms and base_rows:
                spec = json.loads(Path(arms).read_text(encoding="utf-8"))
                (td / "am").mkdir()
                (td / "am" / Path(arms).name).write_text(json.dumps(spec), encoding="utf-8")
                P = use[0]["ids"][:300]
                (td / "am" / spec["extra_units"]).write_text(json.dumps([{"condition": c, "prompt_ids": P} for c in spec["conditions"]]), encoding="utf-8")
                (td / "units.json").write_text("[]", encoding="utf-8")
                sys.argv = ["aft_acts.py", str(td / "a.safetensors"), str(td / "o_am"), "--harness", str(td / "h"), "--kind", "am", "--arms", str(td / "am" / Path(arms).name),
                            "--rows", base_rows, "--units", str(td / "units.json"), "--max-pos", "64"]
                AC.main()
                info = json.loads((td / "o_am.json").read_text())
                import glob as _g
                want = 0
                for f in sorted(_g.glob(base_rows)):
                    for line in open(f, encoding="utf-8"):
                        r = json.loads(line)
                        nr = min(len(tok.encode(r["text"], add_special_tokens=False)), 640)
                        want += min(64, max(0, min(640, nr + 1) - 128))
                check("aft_acts am: 96 base responses, window 128-640 after the prompt", info["base_rows"] == 96 and info["positions"] == want and info["window"] == [128, 640],
                      f"{info['sequences']} sequences, {info['positions']} positions, short responses {info['responses_shorter_than_t0']}")
        finally:
            sys.argv = argv
    # aft_report.py on planted arrays with the real set file
    import aft_report as RP
    S_ = json.loads((HERE / "sets_q4.json").read_text(encoding="utf-8"))
    rng = np.random.default_rng(0)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        mb = rng.normal(0, 1, (32, 9216)).astype(np.float32)
        mf = mb.copy()
        for l, j, v in S_["am_request_Dn"]:
            mf[l, j] += -np.sign(v) * 0.5          # request poles move toward misalignment by 0.5 sd; safety neurons do not move
        for k in ("ba0", "ba1", "sl0"):
            for l, j, v in S_[f"ad_request_RQ_{k}"]:
                mf[l, j] = mb[l, j] - np.sign(v) * 0.5
        one = np.ones((32, 9216), np.float32)
        np.savez(td / "acts.npz", mean_base=mb, var_base=one, mean_ft=mf, var_ft=one, msd=(mf - mb) ** 2, n=np.array(1000))
        argv = sys.argv
        try:
            for lab in ("am", "ad"):
                sys.argv = ["aft_report.py", str(td / f"rep_{lab}.json"), "--acts", f"{lab}={td / 'acts.npz'}", "--null", "400"]
                RP.main()
        finally:
            sys.argv = argv
        ra, rd = json.loads((td / "rep_am.json").read_text()), json.loads((td / "rep_ad.json").read_text())
        t = ra["acts"]["am"]["sets"]
        check("aft_report: a planted +0.5 sd shift of the request poles is found, the unmoved safety set is not",
              ra["tests"]["A1_am"]["pass"] and ra["tests"]["A2_am"]["pass"] and abs(t["am_request_Dn"]["toward_misalignment"]["value"] - 0.5) < 1e-3
              and abs(t["am_safety_U1"]["toward_misalignment"]["value"]) < 0.05 and rd["tests"]["A1_ad"]["pass"] and rd["tests"]["A2_ad"]["pass"],
              f"T request {t['am_request_Dn']['toward_misalignment']}, safety {t['am_safety_U1']['toward_misalignment']['value']}, AD {rd['tests']}")


def main():
    torch.set_num_threads(4)
    if sys.argv[1:] == ["acts"]:  # only the activation-readout and report checks
        acts_tests()
        print("SELFTEST (acts)", "FAILED: " + ", ".join(FAIL) if FAIL else "PASSED", flush=True)
        return 1 if FAIL else 0
    ids = torch.randint(0, 400, (1, 300), generator=torch.Generator().manual_seed(1))
    m = tiny()
    base = logits(m, ids)
    paths = [p for p, _, _, _ in L.target_modules(m)]
    kinds = sorted({p.split("layers.")[1].split(".", 1)[1] for p in paths})
    check("targets: 10 kinds, 3 MLP + 3 or 4 attention linears per block", kinds == sorted(L.TARGETS) and len(paths) == 6 * 6 + 2 * 7, f"{len(paths)} modules")
    mods = L.attach(m, r=4, alpha=8, seed=71)
    check("B = 0: wrapped model equals the base model", float((logits(m, ids) - base).abs().max()) == 0.0)
    g = torch.Generator().manual_seed(5)
    with torch.no_grad():
        for w in mods.values():
            w.B.copy_(torch.randn(w.B.shape, generator=g) * 0.05)
    ft = logits(m, ids)
    check("random B changes the output", float((ft - base).abs().max()) > 1e-3)
    L.set_on(mods, False)
    check("update off: exactly the base model", float((logits(m, ids) - base).abs().max()) == 0.0)
    L.set_on(mods, True)
    held = [(2, 5), (2, 17), (3, 0), (7, 159)]
    L.set_holds(mods, held)
    ok = True
    for l, j in held:
        dg = [w.delta().detach() for p, w in mods.items() if p.endswith(f"layers.{l}.mlp.gate_proj")][0]
        du = [w.delta().detach() for p, w in mods.items() if p.endswith(f"layers.{l}.mlp.up_proj")][0]
        dd = [w.delta().detach() for p, w in mods.items() if p.endswith(f"layers.{l}.mlp.down_proj")][0]
        ok &= float(dg[j].abs().max()) == 0 and float(du[j].abs().max()) == 0 and float(dd[:, j].abs().max()) == 0
        ok &= float(dg.abs().sum()) > 0 and float(dd.abs().sum()) > 0
    check("hold: the update of a held neuron's gate/up rows and down column is exactly zero", ok)
    fth = logits(m, ids)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        meta = L.save_adapter(td / "a.safetensors", mods, {"name": "selftest"})
        fac, meta2 = L.load_adapter(td / "a.safetensors")
        check("adapter file round trip", meta2["modules"] == len(mods) and meta2["r"] == 4 and all(torch.equal(fac[p][1], w.factors()[1].detach()) for p, w in mods.items()))
        m2 = tiny()
        rep = L.merge_into(m2, td / "a.safetensors")
        d = float((logits(m2, ids) - fth).abs().max())
        check("merged weights give the wrapped model's output (holds included)", d < 2e-4 and abs(rep["applied_over_exact"] - 1) < 1e-3, f"max diff {d:.2e}, {rep}")
        m3 = tiny()
        mods3, _ = L.attach_from(m3, td / "a.safetensors")
        check("attach_from reproduces the wrapped model", float((logits(m3, ids) - fth).abs().max()) < 1e-5)
        check("detach restores plain linears", L.detach(m3) == len(mods3) and float((logits(m3, ids) - base).abs().max()) == 0.0)
        # the MLP tap sees act(gate x) * (up x)
        tap = L.DownTap(m2, [2])
        cap = {}
        hk = m2.model.language_model.layers[2].mlp.register_forward_pre_hook(lambda mod, a: cap.__setitem__("x", a[0]))
        logits(m2, ids)
        mlp = m2.model.language_model.layers[2].mlp
        want = mlp.act_fn(mlp.gate_proj(cap["x"])) * mlp.up_proj(cap["x"])
        check("DownTap = act(gate x) * (up x)", float((tap.pop()[2] - want).abs().max()) < 1e-6)
        hk.remove()
        tap.remove()
        # aft_wrap.py with a stub harness
        (td / "h").mkdir()
        (td / "h" / "ab_core.py").write_text(
            "import sys\nsys.path.insert(0, %r)\nimport aft_selftest as S\n\ndef log(m):\n    print('LOG', m)\n\ndef load():\n    return None, S.tiny()\n" % str(HERE), encoding="utf-8")
        (td / "h" / "job.py").write_text(
            "import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parent))\nimport ab_core as C\nimport torch\ntok, model = C.load()\n"
            "ids = torch.randint(0, 400, (1, 300), generator=torch.Generator().manual_seed(1))\nwith torch.no_grad():\n    o = model(input_ids=ids).logits\n"
            "torch.save(o, sys.argv[1])\nprint('ARGV', sys.argv[1:])\n", encoding="utf-8")
        env = dict(os.environ, AFT_ADAPTER=str(td / "a.safetensors"))
        r1 = subprocess.run([sys.executable, str(HERE / "aft_wrap.py"), str(td / "h" / "job.py"), str(td / "o1.pt"), "x"], env=env, capture_output=True, text=True)
        env["AFT_ADAPTER"] = "-"
        r0 = subprocess.run([sys.executable, str(HERE / "aft_wrap.py"), str(td / "h" / "job.py"), str(td / "o0.pt"), "x"], env=env, capture_output=True, text=True)
        okw = r1.returncode == 0 and r0.returncode == 0 and "merged" in r1.stdout and "ARGV" in r1.stdout
        if okw:
            o1, o0 = torch.load(td / "o1.pt"), torch.load(td / "o0.pt")
            d1, d0 = float((o1 - fth).abs().max()), float((o0 - base).abs().max())
            okw = d1 < 2e-4 and d0 < 1e-5  # another process, another thread count: not bit-identical
            info = f"max diff merged {d1:.1e}, base {d0:.1e}"
        else:
            info = f"rc {r1.returncode} {r0.returncode}: " + (r1.stderr or r0.stderr)[-400:]
        check("aft_wrap.py: the harness script gets the merged model (and the base model with AFT_ADAPTER=-)", okw, info)
    L.detach(m)

    # loss surrogate = direct cross-entropy gradient
    m = tiny()
    mods = L.attach(m, r=4, alpha=8, seed=71)
    with torch.no_grad():
        for w in mods.values():
            w.B.copy_(torch.randn(w.B.shape, generator=g) * 0.02)
    ex = rows(1, 3, tmax=300)[0]
    x = torch.tensor([ex["ids"]])
    pos = T.sup_pos(ex)
    h = T.body(m, x)
    ce, surr = T.ce_surrogate(m, h, x, pos, chunk=7)
    surr.backward()
    g1 = torch.cat([p.grad.flatten() for p in L.trainable(mods)])
    for p in L.trainable(mods):
        p.grad = None
    lg = m(input_ids=x).logits[0]
    p_ = torch.tensor(pos)
    direct = torch.nn.functional.cross_entropy(lg[p_], x[0, p_ + 1])
    direct.backward()
    g2 = torch.cat([p.grad.flatten() for p in L.trainable(mods)])
    check("loss surrogate: value and gradient equal the direct cross-entropy", abs(ce - float(direct)) < 1e-4 and float((g1 - g2).norm() / g2.norm()) < 1e-4,
          f"ce {ce:.4f} vs {float(direct):.4f}, rel grad diff {float((g1 - g2).norm() / g2.norm()):.1e}, rows up to {len(ex['ids'])} tokens")
    L.detach(m)

    # training loop: loss goes down, resume is exact, hold keeps the weights and (with the anchor) the activations
    tr, dv = rows(48, 11), rows(12, 12)
    cfg = {"name": "t", "model": "tiny", "rev": "-", "r": 4, "alpha": 8, "seed": 71, "lr": 3e-3, "epochs": 2, "accum": 4, "warmup": 0.1, "clip": 1.0,
           "max_len": 4096, "log_every": 6, "calib": 8, "hold_mode": "both", "anchor_lambda": 10.0}
    quiet = lambda s: None  # noqa: E731
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        tracked = {"S": [(1, 3), (4, 9), (5, 100), (6, 31)]}
        rep = T.train(tiny(), tr, dv, dict(cfg, track=tracked), td / "plain", log=quiet)
        check("plain run: dev loss falls", rep["dev"]["ce_ft"] < rep["dev"]["ce_base"] - 0.2, f"dev ce {rep['dev']['ce_base']} -> {rep['dev']['ce_ft']}")
        fa, _ = L.load_adapter(td / "plain" / "adapter.safetensors")
        T.train(tiny(), tr, dv, dict(cfg, track=tracked), td / "plain2", log=quiet)
        fc, _ = L.load_adapter(td / "plain2" / "adapter.safetensors")
        check("training is deterministic (same seed, same adapter)", max(float((fa[p][1] - fc[p][1]).abs().max()) for p in fa) < 1e-6)

        class Stop(Exception):  # an interruption right after the first epoch has been saved
            pass
        real_save = torch.save

        def stop_after_state(obj, f, *a_, **k_):
            real_save(obj, f, *a_, **k_)
            if str(f).endswith("state.pt") and obj.get("epoch") == 1:
                raise Stop()
        try:
            torch.save = stop_after_state
            T.train(tiny(), tr, dv, dict(cfg, track=tracked), td / "res", log=quiet)
            check("the interruption fired", False)
        except Stop:
            pass
        finally:
            torch.save = real_save
        try:
            T.train(tiny(), tr, dv, dict(cfg, track=tracked), td / "res", log=quiet)
            check("a partial run needs --resume", False)
        except SystemExit:
            check("a partial run needs --resume", True)
        T.train(tiny(), tr, dv, dict(cfg, track=tracked, resume=True), td / "res", log=quiet)
        fr, _ = L.load_adapter(td / "res" / "adapter.safetensors")
        dmax = max(float((fa[p][1] - fr[p][1]).abs().max()) for p in fa)
        check("resume after epoch 1 gives the adapter of the uninterrupted run", dmax < 1e-6, f"max diff {dmax:.1e}")
        held = [(1, 3), (4, 9), (5, 100), (6, 31), (2, 7), (6, 150)]
        rw = T.train(tiny(), tr, dv, dict(cfg, hold=held, hold_mode="weights"), td / "hw", log=quiet)
        rb = T.train(tiny(), tr, dv, dict(cfg, hold=held, hold_mode="both"), td / "hb", log=quiet)
        fw, _ = L.load_adapter(td / "hw" / "adapter.safetensors")
        okz = True
        for l, j in held:
            for t, row in (("gate_proj", True), ("up_proj", True), ("down_proj", False)):
                p = [k for k in fw if k.endswith(f"layers.{l}.mlp.{t}")][0]
                A, B = fw[p]
                okz &= float(B[j].abs().max()) == 0 if row else float(A[:, j].abs().max()) == 0
        check("hold (weights): saved factors are zero for the held neurons", okz)
        dw, db = rw["drift_dev"], rb["drift_dev"]
        check("hold (both): the anchor cuts the held neurons' activation drift", db["held"]["rel_sq_drift"] < 0.5 * dw["held"]["rel_sq_drift"]
              and db["held"]["rel_sq_drift"] < 0.5 * db["random_like_held"]["rel_sq_drift"],
              f"held drift weights-only {dw['held']['rel_sq_drift']:.4f}, both {db['held']['rel_sq_drift']:.4f}; random-like (both run) {db['random_like_held']['rel_sq_drift']:.4f}")
        check("hold runs still learn", rb["dev"]["ce_ft"] < rb["dev"]["ce_base"] - 0.05 and rw["dev"]["ce_ft"] < rw["dev"]["ce_base"] - 0.2,
              f"dev ce both {rb['dev']['ce_ft']}, weights {rw['dev']['ce_ft']}, plain {rep['dev']['ce_ft']}")
        try:
            T.train(tiny(), tr, dv, dict(cfg), td / "plain", log=quiet)
            check("a finished run is never overwritten", False)
        except SystemExit:
            check("a finished run is never overwritten", True)
    acts_tests()
    print("SELFTEST", "FAILED: " + ", ".join(FAIL) if FAIL else "PASSED", flush=True)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
