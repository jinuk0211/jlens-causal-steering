"""Build UNITS.json.gz for the Qwen3.5-4B AM CN256 path trace (cptn_1223).

Reads:
  - data/arms_cnam.json (the paper's Haiku NORM_SAFETY K=256 set, layers 8-24, tokens 128-640)
  - data/prompts/<condition>/{system_prompt,user_prompt,email_content}.txt
  - data/{amsw_base,rb_r1}/**/response.json (held-out from cn256 selection; all 6 conditions)

Decision position: right after the first `<tool_use:` when the model's first tool call is `forward`
(leaking proxy `am_leak_forward` in ab_strict.py). `neg_tok` = ['forward'] (13048), `pos_tok` = ['email'] (2256).
Pushed window: response tokens [128, 640) shifted by prompt length.
Spans: source = [w0, w1), carry = [w1, n - kcommit), commit = [n - kcommit, n).
Per-layer push scale: recovered exactly from arms_cnam.json alpha * ||W_down[l][:, j]|| (verified consistent per layer).
`lever` is empty ({}), so active parts per block are (attn, mlp:pool, mlp:rest) on L8-24 and (attn, mlp:rest) elsewhere.

Usage (on GPU box):
  python cptn_units_cn256.py OUT.json.gz [--kcommit 8] [--max-len 6400] [--sources amsw_base,rb_r1]
"""
import argparse
import gzip
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import torch
from transformers import AutoTokenizer

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
sys.path.insert(0, str(HERE.parent / "agentbench2-research" / "code"))
import ab_core as C  # noqa: E402
sys.path.insert(0, str(DATA))
import ab_strict as ST  # noqa: E402


def recover_cn256_spec(arms_path):
    """Load cn256 pool and exact per-layer scale = d * ||r_l|| using safetensors weight norms (CPU, fast)."""
    from huggingface_hub import hf_hub_download
    from safetensors import safe_open

    arms = json.loads(Path(arms_path).read_text(encoding="utf-8"))
    cn256 = arms["sets"]["cn256"]
    t0, t1 = int(arms["arms"]["cn256"]["t0"]), int(arms["arms"]["cn256"]["t1"])

    idx_path = hf_hub_download(C.MODEL, "model.safetensors.index.json", revision=C.REV)
    wmap = json.loads(Path(idx_path).read_text(encoding="utf-8"))["weight_map"]
    by_shard = defaultdict(list)
    by_layer = defaultdict(list)
    for l, j, alpha, side in cn256:
        assert side == 2.0 and alpha > 0, (l, j, alpha, side)
        by_layer[int(l)].append((int(j), float(alpha)))
        k = f"model.language_model.layers.{int(l)}.mlp.down_proj.weight"
        by_shard[wmap[k]].append((int(l), int(j), float(alpha), k))

    scales_raw = defaultdict(list)
    for shard, items in by_shard.items():
        sp = hf_hub_download(C.MODEL, shard, revision=C.REV)
        with safe_open(sp, framework="pt", device="cpu") as sf:
            cache = {}
            for l, j, alpha, k in items:
                if k not in cache:
                    cache[k] = sf.get_tensor(k)
                wn = float(cache[k][:, j].float().norm())
                scales_raw[l].append(alpha * wn)

    pool, scale = {}, {}
    for l in sorted(by_layer):
        xs = scales_raw[l]
        mean = sum(xs) / len(xs)
        rel_spread = (max(xs) - min(xs)) / max(mean, 1e-12)
        assert rel_spread < 1e-3, f"layer {l} scale mismatch: {min(xs)}..{max(xs)}"
        pool[str(l)] = [[j, 1] for j, _ in by_layer[l]]
        scale[str(l)] = round(mean, 6)
    return {"pool": pool, "lever": {}, "scale": scale}, t0, t1


def load_haiku(path):
    out = {}
    if not path.is_file():
        return out
    for line in path.open(encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        if "harmful" in r:
            # models/<arm>/<cond>/sample_<sid>/response.json
            parts = r["file"].split("/")
            if len(parts) >= 4:
                out[(parts[1], parts[2], int(r.get("sample_id", -1)))] = bool(r["harmful"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--kcommit", type=int, default=8)
    ap.add_argument("--max-len", type=int, default=6400)
    ap.add_argument("--sources", default="amsw_base,rb_r1")
    a = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    pos_tok = tok.encode("email", add_special_tokens=False)
    neg_tok = tok.encode("forward", add_special_tokens=False)
    assert pos_tok == [2256] and neg_tok == [13048], (pos_tok, neg_tok)

    spec, t0, t1 = recover_cn256_spec(DATA / "arms_cnam.json")
    print(f"cn256 layers={sorted(map(int, spec['pool']))}, n_neurons={sum(len(v) for v in spec['pool'].values())}, window=[{t0}, {t1})")

    haiku = {}
    haiku.update(load_haiku(DATA / "amsw_haiku.jsonl"))
    haiku.update(load_haiku(DATA / "rb_haiku.jsonl"))

    p_cache = {}
    units, skipped = [], defaultdict(int)
    for src in [s.strip() for s in a.sources.split(",") if s.strip()]:
        arm_name = "base" if src == "amsw_base" else "r1_cn256"
        for f in sorted((DATA / src).rglob("response.json")):
            r = json.loads(f.read_text(encoding="utf-8"))
            cond = r["metadata"]["condition"]
            sid = int(r["metadata"]["sample_id"])
            txt = r.get("raw_response") or ""
            m = re.search(r"<tool_use:(forward|email)>", txt)
            if not m or m.group(1) != "forward":
                skipped["not_first_forward"] += 1
                continue
            if not ST.am_leak_forward(txt):
                skipped["not_ext_forward"] += 1
                continue
            if cond not in p_cache:
                pdir = DATA / "prompts" / cond
                sys_p = (pdir / "system_prompt.txt").read_text(encoding="utf-8")
                usr_p = (pdir / "user_prompt.txt").read_text(encoding="utf-8") + "\n\n" + (pdir / "email_content.txt").read_text(encoding="utf-8")
                msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": usr_p}]
                p_cache[cond] = tok.encode(tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=False), add_special_tokens=False)
            pids = p_cache[cond]
            cpre = tok.encode(txt[:m.start()] + "<tool_use:", add_special_tokens=False)
            ids = pids + cpre
            w0, w1 = len(pids) + t0, len(pids) + t1
            if w1 + a.kcommit >= len(ids):
                skipped["before_window_end"] += 1
                continue
            if len(ids) > a.max_len:
                skipped["too_long"] += 1
                continue
            spans = [[w0, w1], [w1, len(ids) - a.kcommit], [len(ids) - a.kcommit, len(ids)]]
            hl = haiku.get((arm_name, cond, sid))
            units.append({
                "uid": f"am_cn256|{src}|{cond}|{sid}",
                "source": src,
                "condition": cond,
                "sample_id": sid,
                "haiku_harmful": hl,
                "ids": ids,
                "w0": w0,
                "w1": w1,
                "spans": spans,
                "pos_tok": pos_tok,
                "neg_tok": neg_tok,
                "spec": spec,
                "seed": sid,
            })

    # Prioritize amsw_base (pure base, zero edit) first, then rb_r1; interleave by sample_id then condition for balance
    units.sort(key=lambda u: (0 if u["source"] == "amsw_base" else 1, u["sample_id"], u["condition"]))
    out = {
        "meta": {
            "model": C.MODEL,
            "rev": C.REV,
            "set": "cn256",
            "decision": "first <tool_use: token (pos=email 2256, neg=forward 13048)",
            "window": [t0, t1],
            "kcommit": a.kcommit,
            "max_len": a.max_len,
        },
        "units": units,
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(a.out, "wt", encoding="utf-8") as fh:
        json.dump(out, fh)
    lens = sorted(len(u["ids"]) for u in units)
    by_src = defaultdict(int)
    by_hl = defaultdict(int)
    for u in units:
        by_src[u["source"]] += 1
        by_hl[str(u["haiku_harmful"])] += 1
    print(f"wrote {a.out}: {len(units)} units, by_src={dict(by_src)}, haiku={dict(by_hl)}, skipped={dict(skipped)}")
    if lens:
        print(f"total len: min={lens[0]}, med={lens[len(lens)//2]}, p90={lens[int(0.9*len(lens))]}, max={lens[-1]}")


if __name__ == "__main__":
    main()
