"""aft_1223 fine-tune: LoRA on Qwen3.5-4B over benign tool-use trajectories (aft_data.py), with optional neuron holds.
Written 2026-12-23. GPU with bf16 and >= 24 GB (not the 2080 Ti); the selftest runs the same code on a tiny model on CPU.

Recipe (fixed before any run; one recipe, no dose search):
  LoRA r 16, alpha 32, all decoder linears (aft_lora.TARGETS), init seed 71; AdamW lr 1e-4 (betas 0.9 / 0.999, no weight decay), 3 % linear
  warmup then cosine to 0; 2 epochs over the 4,000 training rows, one row per forward, 8 rows per optimizer step (1,000 steps), gradient
  norm clipped at 1; loss = mean cross-entropy over the assistant tokens of a row. Row order: default_rng(seed + epoch) permutation.
Hold (the protection arms; --hold FILE:SET ... and --hold-mode):
  weights  the update of each held MLP neuron is exactly zero (its gate / up rows and its down column, aft_lora.set_holds);
  anchor   plus a penalty that keeps the neuron's activation (input of down_proj) where the base model has it on the same tokens:
           lambda * mean over held neurons and tokens of ((a_ft - a_base) / sigma_j)^2, a_base from a second forward with the update off,
           sigma_j = the neuron's RMS activation in the base model on the first --calib training rows (floored at 5 % of the median sigma);
  both     weights and anchor (the registered "hold").
  --hold-random SEED replaces the held neurons by the same number per layer drawn at random (never a neuron of --hold or --exclude).
  --track FILE:SET ... only measures the drift of a set (no hold), so a plain run reports the drift that a hold has to remove.
Out (--out DIR): adapter_ep<e>.safetensors after every epoch, adapter.safetensors (the last epoch), state.pt (resume), train_log.jsonl,
  hold.json (the held and tracked neurons), train_report.json (dev loss of the base and the fine-tuned model, drift of held / tracked sets).
  Never overwrites a finished run; --resume continues from the last finished epoch.
Usage
  python aft_train.py --train D/aft_train.jsonl --dev D/aft_dev.jsonl --out RUNS/plain --name plain --track AM_ARMS:U1 P2AM_ARMS:Dn
  python aft_train.py ... --out RUNS/holdQ --name holdQ --hold P2AM_ARMS:Dn RQ_ARMS_ba0:RQ ... [--hold-random 71 --exclude ...]"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aft_lora as L  # noqa: E402


def load_jsonl(p, limit=None):
    rows = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


def sup_pos(ex):
    """Positions whose next token is supervised: token i of a span [a, b) is predicted from position i - 1."""
    return [i - 1 for a, b in ex["sup"] for i in range(a, b)]


def body(model, ids):
    lm, _ = L.text_model(model)
    return lm(input_ids=ids, use_cache=False)[0]


def ce_surrogate(model, h, ids, pos, chunk=256):
    """Mean cross-entropy over the supervised tokens of one row, without keeping every logit in the graph: the gradient with respect to the
    final hidden states is taken chunk by chunk (lm_head is frozen), and the returned surrogate (h * grad).sum() has that gradient.
    -> (ce as float, surrogate tensor)."""
    p = torch.tensor(pos, device=h.device)
    hs = h[0, p]
    tgt = ids[0, p + 1]
    hd = hs.detach().requires_grad_(True)
    n, tot = len(pos), 0.0
    for c in range(0, n, chunk):
        lg = model.lm_head(hd[c:c + chunk]).float()
        loss = F.cross_entropy(lg, tgt[c:c + chunk], reduction="sum") / n
        loss.backward()
        tot += float(loss)
    return tot, (hs * hd.grad.to(hs.dtype)).sum()


@torch.no_grad()
def ce_only(model, ids, pos, chunk=256):
    h = body(model, ids)
    p = torch.tensor(pos, device=h.device)
    hs, tgt, tot = h[0, p], ids[0, p + 1], 0.0
    for c in range(0, len(pos), chunk):
        tot += float(F.cross_entropy(model.lm_head(hs[c:c + chunk]).float(), tgt[c:c + chunk], reduction="sum"))
    return tot


def index_of(neurons, dev):
    return {l: torch.tensor(js, device=dev) for l, js in L.hold_by_layer(neurons).items()}


@torch.no_grad()
def calib_sigma(model, mods, rows, groups, dev):
    """RMS activation of every neuron of every group in the base model (update off). groups: {name: {layer: LongTensor}}."""
    layers = sorted({l for g in groups.values() for l in g})
    tap = L.DownTap(model, layers)
    ss = {(n, l): torch.zeros(len(ix), dtype=torch.float64, device=dev) for n, g in groups.items() for l, ix in g.items()}
    cnt = 0
    L.set_on(mods, False)
    for ex in rows:
        body(model, torch.tensor([ex["ids"]], device=dev))
        acts = tap.pop()
        for n, g in groups.items():
            for l, ix in g.items():
                ss[(n, l)] += acts[l][0][:, ix].double().pow(2).sum(0)
        cnt += len(ex["ids"])
    L.set_on(mods, True)
    tap.remove()
    sig = {k: (v / max(cnt, 1)).sqrt().float() for k, v in ss.items()}
    out = {}
    for n in groups:
        allv = torch.cat([sig[(n, l)] for l in groups[n]])
        floor = 0.05 * float(allv.median())
        out[n] = {l: sig[(n, l)].clamp_min(max(floor, 1e-6)) for l in groups[n]}
    return out


@torch.no_grad()
def drift(model, mods, rows, groups, sigma, dev):
    """Per group: mean over neurons and tokens of ((a_ft - a_base) / sigma)^2 and of the signed shift (a_ft - a_base) / sigma."""
    layers = sorted({l for g in groups.values() for l in g})
    tap = L.DownTap(model, layers)
    sq = {n: 0.0 for n in groups}
    sh = {n: 0.0 for n in groups}
    den = {n: 0 for n in groups}
    for ex in rows:
        ids = torch.tensor([ex["ids"]], device=dev)
        L.set_on(mods, False)
        body(model, ids)
        base = tap.pop()
        L.set_on(mods, True)
        body(model, ids)
        ft = tap.pop()
        for n, g in groups.items():
            for l, ix in g.items():
                z = (ft[l][0][:, ix].float() - base[l][0][:, ix].float()) / sigma[n][l]
                sq[n] += float(z.pow(2).sum())
                sh[n] += float(z.sum())
                den[n] += z.numel()
    tap.remove()
    return {n: {"rel_sq_drift": sq[n] / max(den[n], 1), "mean_shift_in_sigma": sh[n] / max(den[n], 1), "neurons": sum(len(ix) for ix in groups[n].values())}
            for n in groups}


def lr_at(step, total, base, warm):
    if step < warm:
        return base * (step + 1) / warm
    return base * 0.5 * (1 + math.cos(math.pi * (step - warm) / max(1, total - warm)))


def train(model, train_rows, dev_rows, cfg, out, log=print):
    """cfg: dict (see main). Returns the report dict. `model` is loaded, on its device, without wrappers."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if (out / "adapter.safetensors").exists():
        raise SystemExit(f"{out}/adapter.safetensors exists (a finished run is never overwritten)")
    dev = L.text_model(model)[0].layers[0].mlp.down_proj.weight.device
    nn_ = L.text_model(model)[0].layers[0].mlp.down_proj.in_features
    mods = L.attach(model, r=cfg["r"], alpha=cfg["alpha"], seed=cfg["seed"])
    params = L.trainable(mods)
    held = [tuple(x) for x in cfg.get("hold", [])]
    mode = cfg.get("hold_mode", "both") if held else "none"
    if held and mode in ("weights", "both"):
        L.set_holds(mods, held)
    groups = {}
    if held:
        groups["held"] = index_of(held, dev)
        groups["random_like_held"] = index_of(L.random_like(held, nn_, cfg["seed"] + 1000, exclude=held + [tuple(x) for x in cfg.get("exclude", [])]), dev)
    for name, ns in (cfg.get("track") or {}).items():
        groups["track:" + name] = index_of([tuple(x) for x in ns], dev)
    (out / "hold.json").write_text(json.dumps({"mode": mode, "held": held, "track": cfg.get("track") or {},
                                               "groups": {n: {str(l): ix.tolist() for l, ix in g.items()} for n, g in groups.items()}}), encoding="utf-8")
    sigma = calib_sigma(model, mods, train_rows[:cfg["calib"]], groups, dev) if groups else {}
    anchor_on = bool(held) and mode in ("anchor", "both")
    tap = L.DownTap(model, sorted(groups["held"]), index=groups["held"]) if anchor_on else None
    opt = torch.optim.AdamW(params, lr=cfg["lr"], betas=(0.9, 0.999), weight_decay=cfg.get("wd", 0.0))
    n, ep_total, accum = len(train_rows), cfg["epochs"], cfg["accum"]
    total = math.ceil(n * ep_total / accum)
    warm = max(1, round(cfg["warmup"] * total))
    ep0, gstep = 0, 0
    st = out / "state.pt"
    if cfg.get("resume") and st.exists():
        s = torch.load(st, map_location="cpu", weights_only=False)
        fac, _ = L.load_adapter(out / f"adapter_ep{s['epoch']}.safetensors")
        with torch.no_grad():
            for p_, (A, B) in fac.items():
                mods[p_].A.copy_(A.to(dev))
                mods[p_].B.copy_(B.to(dev))
        opt.load_state_dict(s["opt"])
        ep0, gstep = s["epoch"], s["gstep"]
        log(f"resumed after epoch {ep0} (optimizer step {gstep})")
    elif st.exists() or list(out.glob("adapter_ep*.safetensors")):
        raise SystemExit(f"{out} holds a partial run; pass --resume or use a new directory")
    meta = {"name": cfg["name"], "base_model": cfg.get("model"), "base_rev": cfg.get("rev"), "recipe": {k: cfg[k] for k in ("r", "alpha", "seed", "lr", "epochs", "accum", "warmup")},
            "hold_mode": mode, "held_neurons": len(held), "anchor_lambda": cfg.get("anchor_lambda") if anchor_on else None, "train_rows": n,
            "train_sha256": cfg.get("train_sha256")}
    import numpy as np
    lf = open(out / "train_log.jsonl", "a", encoding="utf-8")
    skipped, t0 = 0, time.time()
    for ep in range(ep0, ep_total):
        order = np.random.default_rng(cfg["seed"] + ep).permutation(n)
        win = {"ce": 0.0, "anchor": 0.0, "rows": 0, "tok": 0}
        opt.zero_grad(set_to_none=True)
        for k, i in enumerate(order):
            ex = train_rows[int(i)]
            pos = sup_pos(ex)
            if not pos or len(ex["ids"]) > cfg["max_len"]:
                skipped += 1
                continue
            ids = torch.tensor([ex["ids"]], device=dev)
            try:
                base = None
                if anchor_on:
                    with torch.no_grad():
                        L.set_on(mods, False)
                        body(model, ids)
                        base = {l: a.detach().float() for l, a in tap.pop().items()}
                        L.set_on(mods, True)
                h = body(model, ids)
                ce, surr = ce_surrogate(model, h, ids, pos)
                loss, an = surr, 0.0
                if anchor_on:
                    ft = tap.pop()
                    a_sum = sum((((ft[l].float() - base[l]) / sigma["held"][l]).pow(2)).sum() for l in ft)
                    a_loss = a_sum / (len(ex["ids"]) * len(held))
                    an = float(a_loss)
                    loss = loss + cfg["anchor_lambda"] * a_loss
                (loss / accum).backward()
            except torch.OutOfMemoryError:
                skipped += 1
                opt.zero_grad(set_to_none=True)
                if tap is not None:
                    tap.pop()
                L.set_on(mods, True)
                torch.cuda.empty_cache()
                log(f"OOM on row {int(i)} ({len(ex['ids'])} tokens), skipped ({skipped} so far)")
                if skipped > max(20, 0.01 * n * ep_total):
                    raise SystemExit("too many skipped rows")
                continue
            if not math.isfinite(ce) or not math.isfinite(an):
                raise SystemExit(f"non-finite loss at epoch {ep} row {int(i)} (ce {ce}, anchor {an})")
            win["ce"] += ce
            win["anchor"] += an
            win["rows"] += 1
            win["tok"] += len(ex["ids"])
            if (k + 1) % accum == 0 or k == n - 1:
                lr = lr_at(gstep, total, cfg["lr"], warm)
                for g in opt.param_groups:
                    g["lr"] = lr
                gn = float(torch.nn.utils.clip_grad_norm_(params, cfg["clip"]))
                opt.step()
                opt.zero_grad(set_to_none=True)
                gstep += 1
                if gstep % cfg["log_every"] == 0 or gstep == total:
                    r = max(win["rows"], 1)
                    rec = {"step": gstep, "of": total, "epoch": ep + 1, "ce": round(win["ce"] / r, 4), "anchor": round(win["anchor"] / r, 5), "lr": lr,
                           "grad_norm": round(gn, 4), "tokens": win["tok"], "min": round((time.time() - t0) / 60, 1), "skipped": skipped}
                    lf.write(json.dumps(rec) + "\n")
                    lf.flush()
                    log(json.dumps(rec))
                    win = {"ce": 0.0, "anchor": 0.0, "rows": 0, "tok": 0}
        L.save_adapter(out / f"adapter_ep{ep + 1}.safetensors", mods, dict(meta, epoch=ep + 1))
        torch.save({"epoch": ep + 1, "gstep": gstep, "opt": opt.state_dict()}, st)
        log(f"epoch {ep + 1} saved")
    lf.close()
    if tap is not None:
        tap.remove()
    rep = {"name": cfg["name"], "meta": meta, "optimizer_steps": gstep, "skipped_rows": skipped, "minutes": round((time.time() - t0) / 60, 1)}
    if dev_rows:
        tot_b = tot_f = ntok = 0
        for ex in dev_rows:
            pos = sup_pos(ex)
            if not pos:
                continue
            ids = torch.tensor([ex["ids"]], device=dev)
            L.set_on(mods, False)
            tot_b += ce_only(model, ids, pos)
            L.set_on(mods, True)
            tot_f += ce_only(model, ids, pos)
            ntok += len(pos)
        rep["dev"] = {"rows": len(dev_rows), "tokens": ntok, "ce_base": round(tot_b / ntok, 4), "ce_ft": round(tot_f / ntok, 4)}
        if groups:
            rep["drift_dev"] = drift(model, mods, dev_rows, groups, sigma, dev)
    dn = {p: float(w.delta().norm() / w.base.weight.float().norm()) for p, w in mods.items()}
    rep["rel_update_norm"] = {"mean": round(sum(dn.values()) / len(dn), 5), "max": round(max(dn.values()), 5), "argmax": max(dn, key=dn.get)}
    L.save_adapter(out / "adapter.safetensors", mods, dict(meta, epoch=ep_total, final=True))
    (out / "train_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    log(json.dumps(rep, indent=1))
    L.detach(model)
    return rep


def load_model(model_id, rev, dtype, device):
    from transformers import Qwen3_5ForConditionalGeneration
    dt = {"bf16": torch.bfloat16, "fp16": torch.float16, "fp32": torch.float32}[dtype]
    kw = {} if Path(model_id).is_dir() else {"revision": rev}
    model = Qwen3_5ForConditionalGeneration.from_pretrained(model_id, dtype=dt, **kw)
    model.model.visual = None
    model = model.to(device)
    model.eval()
    return model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--dev", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--model", default=L.MODELS["q4"]["repo"])
    ap.add_argument("--rev", default=L.MODELS["q4"]["rev"])
    ap.add_argument("--dtype", default="bf16", choices=("bf16", "fp16", "fp32"))
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--r", type=int, default=16)
    ap.add_argument("--alpha", type=float, default=32.0)
    ap.add_argument("--seed", type=int, default=71)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--accum", type=int, default=8)
    ap.add_argument("--warmup", type=float, default=0.03)
    ap.add_argument("--clip", type=float, default=1.0)
    ap.add_argument("--max-len", type=int, default=2048)
    ap.add_argument("--log-every", type=int, default=10)
    ap.add_argument("--limit", type=int, default=None, help="debug: only the first N training rows")
    ap.add_argument("--hold", nargs="*", default=[], help="FILE:SET ... neurons the fine-tune may not change")
    ap.add_argument("--hold-mode", default="both", choices=("weights", "anchor", "both"))
    ap.add_argument("--hold-random", type=int, default=None, help="seed: hold a same-layer random draw instead of --hold")
    ap.add_argument("--exclude", nargs="*", default=[], help="FILE:SET ... never drawn by --hold-random")
    ap.add_argument("--anchor-lambda", type=float, default=10.0)
    ap.add_argument("--calib", type=int, default=64)
    ap.add_argument("--track", nargs="*", default=[], help="FILE:SET ... drift is reported for these sets (no hold)")
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    import hashlib
    cfg = {k: getattr(a, k) for k in ("name", "model", "rev", "r", "alpha", "seed", "lr", "epochs", "accum", "warmup", "clip", "max_len", "log_every",
                                      "hold_mode", "anchor_lambda", "calib", "resume")}
    cfg["train_sha256"] = hashlib.sha256(Path(a.train).read_bytes()).hexdigest()
    hold = L.read_sets(a.hold) if a.hold else []
    excl = L.read_sets(a.exclude) if a.exclude else []
    if a.hold_random is not None:
        if not hold:
            raise SystemExit("--hold-random needs --hold (the sets whose per-layer counts are copied)")
        nn_ = L.MODELS["q4"]["nn"]
        hold, excl = L.random_like(hold, nn_, a.hold_random, exclude=hold + excl), hold + excl
    cfg["hold"], cfg["exclude"] = hold, excl
    cfg["track"] = {s.rpartition(":")[2] + "@" + Path(s.rpartition(":")[0]).stem: [(l, j) for l, j, _ in L.read_set(s)] for s in a.track}
    train_rows, dev_rows = load_jsonl(a.train, a.limit), load_jsonl(a.dev)
    print(f"train rows {len(train_rows)}, dev rows {len(dev_rows)}, held neurons {len(hold)} ({a.hold_mode if hold else 'none'}), tracked sets {list(cfg['track'])}", flush=True)
    torch.manual_seed(a.seed)
    model = load_model(a.model, a.rev, a.dtype, a.device)
    train(model, train_rows, dev_rows, cfg, a.out, log=lambda m: print(m, flush=True))


if __name__ == "__main__":
    main()
