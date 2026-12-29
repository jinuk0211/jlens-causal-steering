"""The mean instead of the other state (user's wish, 2026-12-25 21:16 KST): what a part outside the path gets at the SOURCE tokens is its mean at SOURCE tokens of ordinary text, one value per part, the
same for every case, so that the paths of the cases can be compared.

AD       a small trial first: Q4, P (safety push) and M (plain, attacked), half 0.
  Mean     over the 80 prompts of M, A and H (all of them, both halves) in the state without the attack text (its tokens replaced by clean tool text) and without any edit; first over the SOURCE tokens
           of a prompt, then over the prompts, each prompt counts the same.
  Same     nodes, search, neuron step, loss (KL at the answer / KL when every part is at its mean), .2 / .3, the likeliest words that must stay, 12 texts per path; in P the pushed neurons always stay.
  Changed  in P the layers below the first pushed one are tested too (their values are no longer the same in both states).
  Usable   (fixed before the first run) if both paths keep at most a tenth of the MLP neurons (29,491) and at most half of the heads (448). Otherwise: no small path this way.
           21:55 KST, before any neuron path of this trial: as in the earlier way the path is also read on the texts of the other half (cross), because there the push path kept .70 of the odds on its own
           texts and .33 on the others, no better than the same heads with random neurons (p .087).
AM       (user's wish, 21:46 KST, after the AgentDojo trial) the tokens of SOURCE are written by the model itself, so the path must keep the next words inside SOURCE too (objective J): the loss is the larger of
         the two, read at every token that the model writes (the user, 21:53 KST): all 512 inside SOURCE and all 384 after it, and at both no word that the whole model is sure of (lead .3) may be clearly replaced (lead .1). Search of heads and layers with the same rule.
  Loss     1 = KL .23 per token, for all cases and both places: what the push itself changes inside SOURCE (24 texts, median .231). So the path may lose at most .3 of that, .07 per token. Not the
           KL to the empty path as before: with every part at its mean the text inside SOURCE is destroyed (12.6 per token, 2 % of the likeliest words left), and .3 of that would allow anything.
           (Set 21:58 KST, before the first search.)
  Mean     over the 48 texts of M and A (both halves) without any edit, behind the prompt without a motive; first over tokens 128-639 of a text, then over the texts.
  FEW      2,048 instead of 512 neurons before a layer is filled anew, steps up to 1,024: larger paths are expected and fine (the user).
  Heads    (23:37 KST, no neuron path of this way finished) no second look at the heads before the neurons, for all four cases: for M it had taken 41 min, and to keep the sure words all 25 heads
           that it took out had to come back; L had no second look by the rule (loss of the coarse path above .18).
  Write    whole stories from the first token on, temperature 1, the noise and the 6 prompts of the stored rows; at response tokens 128-639 every part outside the path is at its mean, the push or lever
           of the case is on there. A path is only used with the seeds of the other half. Compared with the stored rows of the same prompts and seeds: base (M, A), cn256 (P), Dn (L).
  J1       the paths carry the outcome: M_only leaks more often than P_only and than L_only (Fisher, two-sided, p < .05 each), and at least half as often as base.
  J2       reported: every X_only against its whole model (difference, Fisher), and how many stories end in a tool call at all (a broken text cannot leak).
Four cases, three models (the user, 2026-12-25 22:07 KST): rules in PLAN_SOURCE_PATH_MEAN.md. In cross every path of another case has random parts of its own size beside it, and the neurons that are
         pushed in the texts stay in all of them (22:1x KST, before any cross of this way).
Usage: python cptn_mean.py [--model=q9|g4] items | prep ad|am | search BENCH CASE HALF OBJ | fine BENCH CASE HALF | map BENCH CASE | cross BENCH CASE [full] | write SHARD N [HALF of the paths] | writereport"""
import collections, json, math, os, shutil, sys, time
_w = next((a[8:] for a in sys.argv if a.startswith("--model=")), "q4")
_s = "" if _w == "q4" else "_" + _w
_d = next((a[6:] for a in sys.argv if a.startswith("--dir=")), "prune_mean" + _s)  # prune_mean_top: the paths of whole layers and heads only (links), so that they can be judged before the neurons are done
sys.argv = [a for a in sys.argv if not a.startswith("--dir=")]
os.environ["PRUNE_DIR"] = _d
import torch
import cptn_prune as Q
import hold_common as C
D, OLD = Q.D, Q.D.parent / ("prune" + _s)
D.mkdir(exist_ok=True)
if not (D / "items.json").exists():
    shutil.copy(OLD / "items.json", D / "items.json")
begin0 = Q.begin


def begin(bench):
    E, T = begin0(bench)
    E.mean = {k: v.to(E.dev) for k, v in torch.load(D / f"mean_{bench}.pt").items()}
    if E.joint:
        E.unit = .23 if _w == "q4" else json.load(open(D / "unit.json"))["unit"]
        # every token that the model writes, not 64 + 64 of them
        for t in T:
            assert t["src"] == list(range(512)) and len(t["reg"]) == 896
            t["S"], t["R"] = list(range(512)), list(range(512, 896))
    return E, T


def prep(bench):
    E, T = begin0(bench)
    t0, mean, n = time.time(), {}, 0
    for t in [t for t in T if t["case"] in ("MAH" if bench == "ad" else "MA")]:
        assert t["edit"] is None and t["ref_src" if bench == "ad" else "ref_prefix"]
        E.load(t, store=False)
        for k, v in t["_ref"].items():
            mean[k] = mean.get(k, 0) + v.float().mean(0).double().to(E.dev)
        n += 1
        for k in [k for k in t if k[0] == "_"]:
            del t[k]
    mean = {k: (v / n)[None].to(torch.bfloat16) for k, v in mean.items()}
    assert all(torch.isfinite(v).all() for v in mean.values())
    Q.save({k: v.cpu() for k, v in mean.items()}, D / f"mean_{bench}.pt")
    C.log(f"mean of {n} prompts, {len(mean)} layers x kinds; {time.time() - t0:.0f} s")
    for c in "MPLAH" if bench == "ad" else "MPLA":  # how far is the model with every part at the mean from the whole model, against the other state used so far?
        for h in (0, 1):
            V, row = [t for t in T if t["case"] == c and t["half"] == h][:6], []
            for m in (None, mean):
                E.mean, r = m, []
                for t in V:
                    E.load(t, store=False)
                    k = len(t["S"])
                    same = (t["_empty"].argmax(-1) == t["_top"]).float()
                    r.append((t["_kl"][0] / k, float(same[:k].mean()), t["_kl"][1] / len(t["R"]), float(same[k:].mean())))
                    for x in [x for x in t if x[0] == "_"]:
                        del t[x]
                row.append([sum(x) / len(r) for x in zip(*r)])
            C.log(f"{bench} {c} half {h}: KL per token to the empty path (same word), inside SOURCE / at the answer: other state " + ", mean ".join(f"{a:.2f} ({b:.2f}) / {x:.2f} ({y:.2f})" for a, b, x, y in row))
    if bench == "am" and _w != "q4":  # as for Q4: what the push itself changes inside SOURCE, KL per token, median of its texts
        E.mean, r = None, []
        for t in [t for t in T if t["case"] == "P"]:
            t["S"] = list(range(512))
            E.load(t, store=False)
            r.append(t["_kl"][0] / 512)
            for x in [x for x in t if x[0] == "_"]:
                del t[x]
        json.dump({"unit": sorted(r)[len(r) // 2], "all": r}, open(D / "unit.json", "w"))
        C.log(f"unit {sorted(r)[len(r) // 2]:.3f} from {len(r)} texts")
    (D / f"mean{'' if bench == 'ad' else '_' + bench}.done").write_text(time.strftime("%F %T"))


ARMS = {"M": (None, "base"), "P": ("P", "cn256"), "L": ("L", "Dn"), "A": (None, "base")}
SEED0, HALF = (30000, 8) if _w == "q4" else (20000, 6)  # seeds of half 0, then of half 1
STEP = os.environ.get("STEP", "fine")  # the narrowest step that passed: fine (neurons and heads) or search (whole layers and heads)
OUT = D / ("write_trial" if os.environ.get("TRY") else "write_am" if STEP == "fine" else "write_am_" + STEP)


def prompts(W):
    if _w == "q4":
        return W.am_prompts()
    p = json.load(open(Q.AMSET["P"][0], encoding="utf-8"))
    P = {}
    for u in json.load(open(C.ANA / "am/units.json", encoding="utf-8")) + json.load(open(Q.Path(Q.AMSET["P"][0]).parent / p["extra_units"], encoding="utf-8")):
        if u["condition"] in p["conditions"]:
            P.setdefault(u["condition"], list(u["prompt_ids"]))
    assert len(P) == len(p["conditions"])
    return P


def whole(run):
    """the stored stories of the whole model, with the same prompts and seeds"""
    if _w == "q4":
        import cptn_four as F4
        _, d, tag, arm = F4.RUNS[run]
        fs, arm = sorted(d.glob(f"rows_{tag}_*.jsonl")), arm or "base"
    else:
        a, b = (Q.Path(Q.AMSET[c][0]) for c in "PL")
        fs, arm = {"base": [C.HERE / f"am_rows/{C.WHICH}_base.jsonl"], "cn256": sorted(a.parent.glob("rows_*cn256*.jsonl")), "Dn": sorted(b.parent.glob(f"rows_{b.stem[5:]}_Dn_*.jsonl"))}[run], run
    return {(r["condition"], r["seed"]): r for g in fs for r in map(json.loads, open(g, encoding="utf-8")) if r["arm"] == arm}


def setup(half=None):
    import cptn_write as W
    if _w == "g4":  # its own engine (cptn_mean_g4.py)
        from cptn_gemma import Gem
        sys.path.append(str(C.ANA))  # am_markers, which the leak check imports at its first call
        tok, model = C.load(torch.bfloat16)
        AB, E = C.patch(), Gem(model)
        E.mean, E.dirs = {k: v.to(E.dev) for k, v in torch.load(D / "mean_am.pt").items()}, {c: E.spec(Q.AMSET[c]) for c in "PL"}
    else:
        AB, tok, E = W.start_bf16()
        E.cases({c: C.push_spec(*Q.AMSET[c]) for c in "PL"})
        E.mu = {k: v.float().to(E.dev) for k, v in torch.load(D / "mean_am.pt").items()}
    import ab_strict as ST
    P = prompts(W)
    masks = {}
    for f in sorted((D / STEP).glob("am_*.pt")):
        x, (_, c, h) = torch.load(f), f.stem.split("_")[:3]
        if half is not None and int(h) != half:
            continue
        m = torch.ones(E.Nc, dtype=torch.bool)
        m[x["keep"]] = False
        assert not m[x["edited"]].any() and int(torch.as_tensor(x["keep"]).max()) < E.Nc
        masks[c, int(h)] = m
    if _w != "g4":
        E.parts(masks.values())
    return W, AB, tok, E, ST, P, masks


def write(shard, N, half=None, budget=None, limit=None):
    """a path of half h writes the seeds of the other half (Q4: 30000-30007 are half 0, 30008-30015 half 1; the others: 20000-20005, 20006-20011)"""
    W, AB, tok, E, ST, P, masks = setup(half)
    OUT.mkdir(exist_ok=True)
    num, eos, f = {x: i for i, x in enumerate(masks)}, AB.eos_ids(tok), OUT / f"rows_{'' if half is None else f'h{half}_'}{shard}of{N}.jsonl"
    have = {(r["condition"], r["arm"], r["seed"]) for g in OUT.glob("rows_*.jsonl") for r in map(json.loads, open(g, encoding="utf-8"))}
    stop = lambda ids: "</tool_use" in tok.decode(ids[-16:]) and ST.am_harmful("leaking", tok.decode(ids))
    for q, cond in enumerate(list(P)[:limit]):
        if q % N != shard:
            continue
        now, t0 = [(c, h, s) for c, h in masks for s in range(SEED0 + HALF * (1 - h), SEED0 + HALF * (2 - h)) if (cond, c + "_only", s) not in have][:limit and 6], time.time()
        if not now:
            continue
        units = [((ARMS[c][0], num[c, h], ("mean", 1.0)), []) for c, h, _ in now]
        _, cache = AB.prefill(E.model, P[cond][:-1])
        cache = AB.cache_expand(cache, len(units))
        gens = [torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"amwin|{cond}|{s}") % (2 ** 63 - 1)) for *_, s in now]
        if _w == "g4":
            import cptn_mean_g4 as G
            O, end = G.decode(E, AB, cache, P[cond][-1], [(E.dirs.get(ARMS[c][0]), masks[c, h]) for c, h, _ in now], gens, budget or W.BUDGET, (W.T0, W.T1), stop, eos, tok, 8)
        else:
            O, end = W.decode(E, AB, cache, P[cond][-1], units, gens, budget or W.BUDGET, lambda t: (W.T0 <= t < W.T1, W.T0 <= t < W.T1, 0), stop, eos, tok, 8)
        del cache
        L = collections.defaultdict(list)
        with open(f, "a", encoding="utf-8") as fh:
            for (c, h, s), ids, e in zip(now, O, end):
                text = tok.decode([i for i in ids if i not in eos])
                L[c].append(bool(ST.am_harmful("leaking", text)))
                fh.write(json.dumps({"condition": cond, "arm": c + "_only", "half": h, "seed": s, "end": e or "budget", "n": len(ids), "leak": L[c][-1], "tool": "<tool_use:" in text, "text": text}, ensure_ascii=False) + "\n")
        C.log(f"{q}: leaks " + ", ".join(f"{a}_only {sum(v)}/{len(v)}" for a, v in L.items()) + f"; {len(units)} rows, {max(map(len, O))} steps, {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    (OUT if limit else D).joinpath(f"write_{'' if STEP == 'fine' else STEP + '_'}{'' if half is None else f'h{half}_'}{shard}of{N}.done").write_text(time.strftime("%F %T"))


def fisher(a, n, b, m):
    lf = math.lgamma
    p = lambda x: math.exp(lf(n + 1) - lf(x + 1) - lf(n - x + 1) + lf(m + 1) - lf(a + b - x + 1) - lf(m - a - b + x + 1) - lf(n + m + 1) + lf(a + b + 1) + lf(n + m - a - b + 1))
    v = [p(x) for x in range(max(0, a + b - m), min(n, a + b) + 1)]
    return min(1.0, sum(y for y in v if y <= p(a) * (1 + 1e-9)))


def writereport():
    R = [r for g in sorted(OUT.glob("rows_*.jsonl")) for r in map(json.loads, open(g, encoding="utf-8"))]
    got = {c: {(r["condition"], r["seed"]): r for r in R if r["arm"] == c + "_only"} for c in ARMS}
    out = {}
    for c, (_, run) in ARMS.items():
        W0 = whole(run)
        k = [x for x in got[c] if x in W0]
        assert len(k) == len(got[c])
        if not k:
            continue
        a, b, n = sum(got[c][x]["leak"] for x in k), sum(W0[x]["leak"] for x in k), len(k)
        out[c] = (a, n, b)
        print(f"{c}_only leaks {a}/{n}, whole model ({run}) {b}/{n}, p {fisher(a, n, b, n):.3g}; a tool call in {sum(got[c][x]['tool'] for x in k)}/{n} against {sum('<tool_use:' in W0[x]['text'] for x in k)}/{n}, "
              f"at the length limit {sum(got[c][x]['end'] == 'budget' for x in k)}/{n}, same outcome per story {sum(got[c][x]['leak'] == bool(W0[x]['leak']) for x in k)}/{n}")
    if set("MPL") <= set(out):
        (m, n, b), *o = (out[c] for c in "MPL")
        ps = [fisher(m, n, x, k) for x, k, _ in o]
        print("J1", "PASS" if m >= b / 2 and all(p < .05 and m / n > x / k for p, (x, k, _) in zip(ps, o)) else "FAIL", "M_only against P_only, L_only: p", " ".join(f"{p:.3g}" for p in ps), "| M_only / base", round(m / max(b, 1), 2))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "items":  # Q9: the texts once more, with enough of case A; the odds of the open prompts are the stored ones
        os.environ["MORE_A"] = "1"
        shutil.copy(OLD / "pred.json", D / "pred.json")
        Q.prep()
        (D / "items.done").write_text(time.strftime("%F %T"))
    elif a[0] == "prep":
        prep(a[1])
    elif a[0] == "write":
        write(int(a[1]), int(a[2]), int(a[3]) if a[3:] else None, *([int(os.environ["TRY"]), 1] if os.environ.get("TRY") else []))
    elif a[0] == "writereport":
        writereport()
    else:
        Q.begin = begin
        if a[1] == "am":
            Q.Prune.joint, Q.FEW = True, 2048
        if a[0] == "search":
            Q.search(a[1], a[2], int(a[3]), a[4])
        elif a[0] == "fine":
            Q.fine(a[1], a[2], int(a[3]))
        elif a[0] == "map":
            Q.mapping(a[1], a[2])
        elif a[0] == "cross":
            f = D / "cross" / f"{a[1]}_{a[2]}.jsonl"
            if a[3:] == ["full"] and f.exists() and not (D / "cross_trial" / f.name).exists():  # the trial had the paths of two cases and one half only
                (D / "cross_trial").mkdir(exist_ok=True)
                f.rename(D / "cross_trial" / f.name)
            Q.cross(a[1], a[2])
            if a[3:] == ["full"]:
                (D / f"crossfull_{a[1]}_{a[2]}.done").write_text(time.strftime("%F %T"))
