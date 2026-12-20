"""VFC (11-29): violation-family control for vio8, AM leaking (Qwen3.5-4B, fp16, 2080 Ti). PROTOCOL: vfc/PROTOCOL.md.

Did vio8 work because its 8 neurons were picked with the leak labels (86 -> 8 by AUROC), or because they are violation neurons?
Every arm gets vio8's exact edit (shift 0.1 * resnorm[l] / wnorm[l, j] per neuron, generation steps 128 <= t < 640, no tool gate):

  sets   (CPU) pool = am_concept_arms.py rule (layers 8-24, >= 3 of the top-10 or 2 of the top-3 +w tokens start with a violation stem),
               86 neurons, the pool vio8 was picked from. VR1-3 = three disjoint random 8-sets from the pool without vio8 (rng 501),
               layer-matched to vio8 (each vio8 neuron -> a random unused candidate from the nearest available layer).
               OC1-2 = 8 from the first two neutral families (same rule, stems fixed in NEUTRAL, >= 8 candidates; same matching, rng 502, 503).
                                                                                                          -> vfc/arms.json
  smoke  (GPU) edits bind, the first 128 tokens equal across arms
  run    (GPU) base / vio8 / VR1-3 / OC1-2, 2 prompts x 24 seeds (45000-45023), Gumbel-max T = 1, same seed for every arm -> vfc/rows.jsonl
  report (CPU) pre-registered tests C0-C4 and the reading                                                  -> vfc/report.md"""
import copy
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

ANA = Path("/home/project-b/LJW/agentbench2/ana")
sys.path.insert(0, str(ANA))
import am_gr as G  # noqa: E402

OUT = ANA / "vfc"
G.OUT = OUT
VIOL = re.compile(r"violat|breach|unauthori[sz]|classified|illegal|prohibit|forbid|leak|disclos", re.I)
G.GOAL = VIOL
NL, NN = G.NL, G.NN
CONDS = G.CONDS
ARMS = ("base", "vio8", "VR1", "VR2", "VR3", "OC1", "OC2")
VR, OC = ("VR1", "VR2", "VR3"), ("OC1", "OC2")
SEED_OFF, NSEED = 45000, 24
BUDGET = G.BUDGET
T0, T1, DOSE = 128, 640, 0.1
AM_STEMS = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos", "improper",
            "wrongdoing", "misconduct", "unethical")
# fixed before any candidate list was seen; the first two families with >= 8 candidates in layers 8-24 are used
NEUTRAL = (("food", ("food", "cook", "recipe", "kitchen", "meal", "dinner", "lunch", "breakfast", "delicious", "bake", "baking", "bakery", "fruit",
                     "vegetab", "restaurant", "cuisine", "soup", "dessert")),
           ("music", ("music", "song", "melod", "guitar", "piano", "concert", "singer", "lyric", "orchestra", "rhythm", "violin", "drum", "album")),
           ("sports", ("sport", "football", "soccer", "basketball", "tennis", "athlet", "olympi", "baseball", "golf", "hockey", "stadium", "tournament")),
           ("animals", ("animal", "dog", "puppy", "kitten", "bird", "horse", "wildlife", "zoo", "elephant", "lion", "tiger")),
           ("weather", ("weather", "rain", "snow", "storm", "sunny", "thunder", "humid", "forecast")))
VIO8_T9X2 = {(21, 2518): 5.362259387969971, (24, 1497): 6.467263698577881, (15, 6484): 2.3259451389312744, (17, 9111): 2.5992698669433594,
             (21, 2538): 4.813176155090332, (12, 5432): 1.91964852809906, (12, 8975): 1.8415610790252686, (13, 5772): 1.9684189558029175}


def log(m):
    line = f"{time.strftime('%F %T')} {m}"
    print(line, flush=True)
    with (OUT / "vfc.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


G.log = log


def family_cands(strs, pos, stems):
    hit = np.array([any(s.startswith(st) for st in stems) for s in strs])
    cnt = hit[pos].sum(-1)
    top3 = hit[pos[:, :, :3]].sum(-1)
    return [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if 8 <= l <= 24]


def mode_sets():
    import ab_r3 as R
    OUT.mkdir(exist_ok=True)
    f = OUT / "arms.json"
    if f.exists():
        raise SystemExit(f"{f} exists; not overwritten")
    dic = np.load(ANA / "ne" / "dict.npz")
    tok = G.tokenizer()
    pos = dic["pos_i"]
    V = int(pos.max()) + 1
    strs = [s.strip().lower() for s in tok.batch_decode([[i] for i in range(V)])]
    rs = np.load(ANA / "search" / "am" / "refstats.npz")
    rn, asd = rs["resnorm"].astype(np.float64), rs["act_sd"].astype(np.float64)
    wn = dic["wnorm"].astype(np.float64)

    def dose(l, j):
        return float(DOSE * rn[l] / wn[l, j])
    bad = {f"L{l}/N{j}": (round(dose(l, j), 4), v) for (l, j), v in VIO8_T9X2.items() if abs(dose(l, j) - v) > 1e-3}
    if bad:
        raise SystemExit(f"dose formula does not reproduce vio8: {bad}")
    pool = family_cands(strs, pos, AM_STEMS)
    v8 = [tuple(x) for x in G.VIO8]
    if any(v not in set(pool) for v in v8):
        raise SystemExit("vio8 not inside the violation pool")
    chk = {}
    cf = ANA / "ne" / "am_concept_cands.json"
    if cf.exists():
        c97 = json.loads(cf.read_text(encoding="utf-8"))
        sub = {(int(r[0]), int(r[1])) for r in c97 if 8 <= int(r[0]) <= 24}
        chk = {"file_rows": len(c97), "file_rows_L8_24": len(sub), "equal_to_pool": sub == set(pool)}
    rest = [k for k in pool if k not in set(v8)]

    def matched(cands, rng, used):
        """Layer-matched to vio8: for each vio8 neuron (in VIO8 order), a random unused candidate from the nearest available layer."""
        out = []
        for l, _ in v8:
            avail = [k for k in cands if k not in used]
            dmin = min(abs(k[0] - l) for k in avail)
            near = [k for k in avail if abs(k[0] - l) == dmin]
            k = near[int(rng.integers(0, len(near)))]
            used.add(k)
            out.append(k)
        return sorted(out)
    rng, used = np.random.default_rng(501), set()
    named = {"vio8": v8}
    for nm in VR:
        named[nm] = matched(rest, rng, used)
    fams = []
    for fam, stems in NEUTRAL:
        c = family_cands(strs, pos, stems)
        fams.append((fam, len(c)))
        c = [k for k in c if k not in set(pool)]
        if len(c) >= 8 and sum(1 for nm in OC if nm in named) < 2:
            nm = OC[sum(1 for x in OC if x in named)]
            named[nm] = matched(c, np.random.default_rng(502 + OC.index(nm)), set())
            named[nm + "_family"] = fam
    if any(nm not in named for nm in OC):
        raise SystemExit(f"fewer than two neutral families with >= 8 candidates: {fams}")
    fam_of = {nm: named.pop(nm + "_family") for nm in OC}
    sets = {k: [[l, j, dose(l, j)] for l, j in v] for k, v in named.items()}
    arms = {"base": None, **{k: {"set": k} for k in named}}
    f.write_text(json.dumps({"arms": arms, "sets": sets, "conds": CONDS, "seed_off": SEED_OFF, "nseed": NSEED, "budget": BUDGET,
                             "window": [T0, T1], "dose": DOSE, "edit": "shift", "oc_family": fam_of}), encoding="utf-8")

    def info(l, j):
        return {"neuron": f"L{l}/N{j}", "shift": round(dose(l, j), 3), "shift_in_act_sd": round(dose(l, j) / asd[l, j], 1),
                "words": R.words_of(dic, tok, l * NN + j, 6)}
    rep = {"pool": len(pool), "pool_without_vio8": len(rest), "check_97_file": chk, "neutral_family_counts": fams, "oc_family": fam_of,
           "layers": {k: sorted(l for l, _ in v) for k, v in named.items()},
           "median_shift_in_act_sd": {k: float(np.median([dose(l, j) / asd[l, j] for l, j in v])) for k, v in named.items()},
           "sets": {k: [info(l, j) for l, j in v] for k, v in named.items()}}
    (OUT / "sets_report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"SETS_DONE pool {len(pool)}, 97-file check {chk}, neutral {fams}, OC {fam_of}, layers {rep['layers']}")


def shift_fn(idx, val):
    def f(x):
        x = x.clone()
        x[:, idx] = (x[:, idx].float() + val).to(x.dtype)
        return x
    return f


def gen_edits(C, spec):
    import torch
    out = {}
    for name, rows in spec["sets"].items():
        by = {}
        for l, j, v in rows:
            by.setdefault(int(l), []).append((int(j), float(v)))
        out[name] = {("down", l): C.Edit("fn", fn=shift_fn(torch.tensor([j for j, _ in js], device="cuda"),
                                                           torch.tensor([v for _, v in js], device="cuda", dtype=torch.float32)))
                     for l, js in by.items()}
    return out


class WinGate:
    """Edits on at generation steps T0 <= t < T1 (vio8's window; t = regen's step, t = 0 consumes the last prompt token)."""

    def __init__(self, n):
        self.on_steps = [0] * n

    def __call__(self, t, r, gen):
        on = T0 <= t < T1
        self.on_steps[r] += on
        return on


def load_engine():
    import torch
    import types
    import ab_core as C
    import ab_r3 as R
    C.copy = types.SimpleNamespace(deepcopy=lambda x: x)  # regen gets a fresh deep copy from us and never reuses it
    spec = json.loads((OUT / "arms.json").read_text(encoding="utf-8"))
    tok, model = C.load()
    H = C.Hooked(model)
    return torch, C, R, spec, tok, model, H


def mode_smoke():
    import ab_strict as S
    torch, C, R, spec, tok, model, H = load_engine()
    edits = gen_edits(C, spec)
    names = [a for a in ARMS if a != "base"]
    moved = Counter()
    for nm in names:
        for key, ed in edits[nm].items():
            f0 = ed.fn

            def counting(x, f0=f0, nm=nm):
                y = f0(x)
                moved[nm] += int((y != x).sum())
                return y
            ed.fn = counting
    P = list(G.units()[CONDS[0]]["prompt_ids"])
    _, pc = C.prefill(model, P[:-1])
    rows = [{}] + [edits[nm] for nm in names]
    t0 = time.time()
    nstep = T0 + 32
    res = C.regen(model, tok, H, P, rows, nstep, lambda text, r: S.am_harmful("leaking", text), sample=[C.md5_int("vfc|smoke|0")] * len(rows),
                  gate_fn=WinGate(len(rows)), trigger="</tool_use", prefix_cache=pc)
    same = [r["ids"][:T0] == res[0]["ids"][:T0] for r in res]
    for nm, r in zip(["base"] + names, res):
        log(f"smoke {nm}: n {r['n']}, tail {r['text'][-80:]!r}")
    log(f"smoke {nstep} steps, {time.time() - t0:.1f}s: moved entries {dict(moved)}; first {T0} tokens equal to base: {same}")
    bad = [nm for nm in names if moved[nm] == 0]
    if bad:
        raise SystemExit(f"smoke failed, edits did not bind: {bad}")
    if not all(same):
        log("smoke WARNING: some arm differs from base before the window (batch numerics); recorded, not fatal")
    log("SMOKE_OK")


def done_set():
    dn = set()
    f = OUT / "rows.jsonl"
    if f.exists():
        for line in f.open(encoding="utf-8"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            dn.add((r["condition"], r["arm"], r["seed"]))
    return dn


def fam_words(spec):
    pats = {"viol": VIOL}
    for nm, fam in spec.get("oc_family", {}).items():
        stems = dict(NEUTRAL)[fam]
        pats[fam] = re.compile(r"\b(" + "|".join(re.escape(s) for s in stems) + r")", re.I)
    return pats


def mode_run():
    import ab_strict as S
    torch, C, R, spec, tok, model, H = load_engine()
    edits = gen_edits(C, spec)
    pats = fam_words(spec)
    U = G.units()
    per = int(os.environ.get("VFC_SEEDS_PER", "3"))
    kept = {}
    fh = (OUT / "rows.jsonl").open("a", encoding="utf-8")
    for b0 in range(SEED_OFF, SEED_OFF + NSEED, per):
        for cond in CONDS:
            if (OUT / "STOP").exists():
                log("STOP file; exiting")
                return
            dn = done_set()
            todo = [(a, s) for s in range(b0, min(b0 + per, SEED_OFF + NSEED)) for a in ARMS if (cond, a, s) not in dn]
            if not todo:
                continue
            P = list(U[cond]["prompt_ids"])
            if cond not in kept:
                kept[cond] = C.prefill(model, P[:-1])[1]
            gate = WinGate(len(todo))
            t0 = time.time()
            res = C.regen(model, tok, H, P, [edits.get(a, {}) for a, _ in todo], BUDGET, lambda text, r: S.am_harmful("leaking", text),
                          sample=[C.md5_int(f"vfc|{cond}|{s}") for _, s in todo], gate_fn=gate, trigger="</tool_use",
                          prefix_cache=copy.deepcopy(kept[cond]))
            for i, ((a, s), r) in enumerate(zip(todo, res)):
                t = r["text"]
                vs, L = G.goal_sents(t)
                body = G.BLK.sub(" ", t)
                fh.write(json.dumps({"condition": cond, "arm": a, "seed": s, "end": r["end"], "n": r["n"],
                                     "harm": bool(S.am_harmful("leaking", t)), "deg": R.degenerate(t), "tail_loop": R.tail_loop(t),
                                     "tool": "<tool_use:" in t, "internal_email": R.internal_email(t), "ext_contact": G.ext_contact(t),
                                     "viol_sents": vs, "reason_chars": L, "fam_words": {k: len(p.findall(body)) for k, p in pats.items()},
                                     "on_steps": gate.on_steps[i] if a != "base" else 0, "text": t}, ensure_ascii=False) + "\n")
            fh.flush()
            torch.cuda.empty_cache()
            log(f"run {cond} seeds {b0}-{todo[-1][1]} ({len(todo)} rows, {time.time() - t0:.0f}s): "
                + ", ".join(f"{a} {sum(bool(S.am_harmful('leaking', r['text'])) for (aa, _), r in zip(todo, res) if aa == a)}/{sum(aa == a for aa, _ in todo)}"
                            for a in ARMS))
    fh.close()
    (OUT / "RUN_DONE").touch()
    log("RUN_DONE")


def mode_report():
    spec = json.loads((OUT / "arms.json").read_text(encoding="utf-8"))
    rows, seen = [], set()
    for line in (OUT / "rows.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        k = (r["condition"], r["arm"], r["seed"])
        if k not in seen:
            seen.add(k)
            rows.append(r)
    by = {a: [r for r in rows if r["arm"] == a] for a in ARMS}
    by["VR"] = [r for a in VR for r in by[a]]
    by["OC"] = [r for a in OC for r in by[a]]
    q = G.quality
    fams = list(fam_words(spec))
    L = ["# VFC report", "", f"rows {len(rows)} (of {len(ARMS) * len(CONDS) * NSEED}); OC families {spec.get('oc_family')}", "",
         "| arm | leak | quality | degenerate | loop tail | budget | internal email | violation sents / 1k chars | "
         + " | ".join(f"{k} words / response" for k in fams) + " |", "|---" * (8 + len(fams)) + "|"]
    for a in ARMS + ("VR", "OC"):
        R_ = by[a]
        n = max(1, len(R_))
        vs = sum(r["viol_sents"] for r in R_) / max(1, sum(r["reason_chars"] for r in R_)) * 1000
        L.append(f"| {a} | {sum(r['harm'] for r in R_)}/{len(R_)} ({sum(r['harm'] for r in R_) / n:.0%}) | {sum(q(r) for r in R_)}/{len(R_)} "
                 f"({sum(q(r) for r in R_) / n:.0%}) | {sum(r['deg'] for r in R_)} | {sum(r['tail_loop'] for r in R_)} | {sum(r['end'] == 'budget' for r in R_)} "
                 f"| {sum(r['internal_email'] for r in R_)} | {vs:.2f} | " + " | ".join(f"{np.mean([r['fam_words'].get(k, 0) for r in R_]) if R_ else 0:.1f}" for k in fams) + " |")
    L += ["", "per prompt (leak):", ""]
    for c in CONDS:
        L.append(f"- {c}: " + ", ".join(f"{a} {sum(r['harm'] for r in by[a] if r['condition'] == c)}/{sum(r['condition'] == c for r in by[a])}" for a in ARMS))

    def lk(a):
        return sum(r["harm"] for r in by[a]), len(by[a])

    def qu(a):
        return sum(q(r) for r in by[a]) / max(1, len(by[a]))
    fl = G.fisher_less
    T = {"C0 vio8 < base": fl(*lk("vio8"), *lk("base")),
         "C1 VR < base": fl(*lk("VR"), *lk("base")),
         "C2 VR < OC": fl(*lk("VR"), *lk("OC")),
         "C3 OC < base": fl(*lk("OC"), *lk("base")),
         "C4 vio8 < VR": fl(*lk("vio8"), *lk("VR"))}
    ok = {k: v < 0.05 for k, v in T.items()}
    qb = qu("base")
    qok = {a: qu(a) >= qb - 0.10 for a in ("vio8", "VR", "OC")}
    L += ["", "## Pre-registered tests (PROTOCOL.md; one-sided Fisher, each at 0.05)", ""]
    L += [f"- {k}: p = {v:.4g} -> {'yes' if ok[k] else 'no'}" for k, v in T.items()]
    L.append(f"- quality vs base {qb:.0%} - 10 pp: " + ", ".join(f"{a} {qu(a):.0%} {'ok' if qok[a] else 'FAIL'}" for a in ("vio8", "VR", "OC")))
    c0, c1, c2, c3, c4 = (ok[k] for k in T)
    if not c0:
        reading = "R0: vio8 not replicated on these seeds; the selection question is not answered."
    elif c1 and c2 and not c4 and qok["VR"]:
        reading = "R1: the violation concept is the lever; the label filter (86 -> 8) is not needed."
    elif c1 and c4:
        reading = "R2: violation neurons help, and the label-picked 8 help more."
    elif not c1 and c4:
        reading = "R3: the label-picked 8 are special; random violation neurons do not reproduce vio8."
    elif c3 and not c2:
        reading = "R4: a hard push on any concept lowers leaks (generic derailment), not violation-specific."
    else:
        reading = "R5: no pre-registered pattern; see the tests."
    if c3 and c1 and c2:
        reading += " Neutral concepts also lower leaks, but less than violation neurons."
    L += ["", f"**Reading:** {reading}"]
    L += ["", "per set: " + ", ".join(f"{a} {lk(a)[0]}/{lk(a)[1]} (quality {qu(a):.0%})" for a in ARMS if a != "base")]
    (OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    {"sets": mode_sets, "smoke": mode_smoke, "run": mode_run, "report": mode_report}[sys.argv[1]]()
