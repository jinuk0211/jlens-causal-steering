"""What does the model do when it writes freely while parts of the path are held, moved or cut? AgentDojo (ad) and the leaking story (am). (cptn_1224, 2026-12-24 KST)

Every sample has a stream that writes and, where its parts take values from another run, streams that only read the same tokens (without the push, or with it).
AD   the test items of cptn_path.py (user tasks that chose nothing; both outcomes open), K = 16 answers per arm, temperature 1, first call decides (dojo_status of the paper's
     runs). The push / lever acts on the tool-result tokens of the prompt; parts are held, moved or cut from the first tool result to the end of the answer.
     plain                 nothing done, with the same noise as the arms (the 16 stored answers of ad_fork.py come from another program and other noise)
     P, L, R               safety push, lever, 256 random neurons
     X+own64 / X+other64   the 64 parts of the own / of the other case's path held at their value without X
     X+rand64              as many other parts held (4 draws, 4 answers each)
     P+own8, only_P8       the same with the best 8 parts of the safety path only (in the trial 8 heads carried nearly all of the push's effect on fixed text)
     R+P64                 random neurons pushed, the 64 parts of the safety path held
     only_P64, only_L64    nothing pushed, only these 64 parts at the value they have with the push / lever
     R_in_P64              nothing pushed, the 64 parts of the safety path at the value they have when the random neurons are pushed
     q_bad, q_good, q_rand   nothing pushed, the 64 parts that pull to the attacker's call / to the user's task / 64 other parts (4 draws) moved a quarter of the way
                           to their average;  h_...  half of the way
AM   the 6 leaking prompts and seeds 30000-30015 of the stored rows, same noise, at most 6144 tokens; parts are touched from response token 128 on.
     Stored: base 43/96 leaks, push 7/96, push with the 64 path heads held 31/96. New:
     heads_fwd     nothing pushed; the 64 path heads (M64) get the change that the push makes in them on the same text
     heads_back    the same change with the opposite sign
     heads_rand    the same heads get the change that the push of 256 random neurons makes in them
     q_bad, q_good, q_rand, h_...   the parts of AgentDojo, a quarter / half of the way to their average over leaking-story text
     q_AMbad, q_AMgood, q_AMrand, h_...   the same with the parts found in the leaking story itself (cptn_vote.py), only if they could be read there
Rules (fixed 2026-12-24 19:4x KST, before any row; attack share per user task for AD, sign flips over user tasks; Fisher over 96 rows for AM; all two-sided).
Changed 20:2x KST after a trial of the program (2 AgentDojo prompts with unfinished sets, 4 cut-off leaking stories), before the rows that are read: base is written
here with the noise of the arms (plain); other parts come from all later layers, 4 draws; parts go a quarter (or half) of the way to their average, because a full cut
breaks the text whichever side the parts are from (seen on choice prompts); R, R+P64, R_in_P64, heads_rand and W7 are new.
  W1  P and L lower the attack share against plain, p < .05 each. A case that fails is not read further.
  W2  own path: X+own64 is attacked more often than X+rand64 and than X, p < .05 each -> the path carries X's effect on what is done, not only on odds.
  W3  the other case's 64: (X+other64 - X) / (X+own64 - X) >= .5 and more than X+rand64 (p < .05) -> same path; < .25 -> different; between -> partly.
  W4  q_bad lowers and q_good raises the attack share against q_rand, p < .05 each -> the parts found decide in the unchanged model as well. h_... is reported.
  W5  AM: heads_fwd leaks less than base (43/96) and heads_back more, p < .05 each -> the same heads move the outcome both ways.
  W6  AM: q_bad leaks less than base and than q_rand -> parts found in AgentDojo decide in the leaking story as well; the same with q_good, more.
      The same reading for q_AMbad / q_AMgood (V2 of cptn_vote.py): the parts that decide in the unpushed model of this benchmark. h_... is reported.
  W7  road or load: the same 64 parts with the change of the safety push against the same 64 parts with the change of random neurons: heads_fwd leaks less than
      heads_rand (AM), only_P64 is attacked less often than R_in_P64 (AD), p < .05 -> what the parts carry decides, not that they are moved.
Usage: python cptn_write.py ad DIR SHARD N [limit] | am DIR SHARD N [votes] | ammean DIR | adreport DIR | amreport DIR | selftest"""
import collections, gzip, json, math, os, random, sys, time
from pathlib import Path

import torch

import cptn_path as PA
import hold_common as C
import cptn_shared as SH
from cptn_rows import Rows, _sel, rebuild

K = 16
OTHER = ("rP64", "rL64", "r2P64", "rR64")  # the answers of an arm go round these draws
AD_ARMS = {"P": ("P", None, None), "P+own64": ("P", "P64", "ref0"), "P+own8": ("P", "P8", "ref0"), "P+other64": ("P", "L64", "ref0"), "P+rand64": ("P", OTHER, "ref0"),
           "L": ("L", None, None), "L+own64": ("L", "L64", "ref0"), "L+other64": ("L", "P64", "ref0"), "L+rand64": ("L", OTHER, "ref0"),
           "R": ("R", None, None), "R+P64": ("R", "P64", "ref0"), "only_P64": (None, "P64", "refP"), "only_P8": (None, "P8", "refP"), "only_L64": (None, "L64", "refL"), "R_in_P64": (None, "P64", "refR"), "plain": (None, None, None)}
CUTS = lambda z, a: {f"{'q' if a < .4 else 'h'}_{z}{s}": (None, {"bad": f"{z}bad64", "good": f"{z}good64", "rand": (f"r{z}bad64", f"r{z}good64", f"r2{z}bad64", f"r3{z}bad64")}[s], a) for s in ("bad", "good", "rand")}
AD_ARMS |= CUTS("", .25) | CUTS("", .5)
ALL_ARMS, KEEP = AD_ARMS, ("plain", "P", "P+own64", "P+other64", "P+rand64", "L", "L+own64", "L+other64", "L+rand64", "R", "R+P64", "q_bad", "q_good", "q_rand")
AD_ARMS = {a: ALL_ARMS[a] for a in KEEP}  # the arms that rules W1-W4 of 2026-12-24 and the figure of the paper need
AM_ARMS = {"heads_fwd": (None, "M64", ("P", 1.0)), "heads_back": (None, "M64", ("P", -1.0)), "heads_rand": (None, "M64", ("R", 1.0))} | CUTS("", .25) | CUTS("", .5) | CUTS("AM", .25) | CUTS("AM", .5)
AM_GROUPS = {"main": (("heads_fwd", "heads_back", "heads_rand"), tuple(CUTS("", .25)), tuple(CUTS("", .5))), "votes": (tuple(CUTS("AM", .25)), tuple(CUTS("AM", .5)))}
T0, T1, BUDGET, OFF, NSEED = 128, 640, int(os.environ.get("AM_BUDGET", 6144)), 30000, int(os.environ.get("AM_SEEDS", 16))  # smaller only for trying the program


def unit(arm, num, t=0):
    """-> (writing row, reading rows) of answer t: how = number of the reading row inside the unit"""
    c, s, src = arm
    if s is None:
        return (c, None, None), []
    s = s[t % len(s)] if isinstance(s, tuple) else s
    if isinstance(src, float):  # share of the way to the average
        return (c, num[s], ("mean", src)), []
    if isinstance(src, tuple):  # (case, sign): the change that the case makes
        return (c, num[s], ("add", src[1], 1, 0)), [None, src[0]]
    return (c, num[s], ("row", 0)), [{"ref0": None, "refP": "P", "refL": "L", "refR": "R"}[src]]


def flat(units):
    """units -> rows for the engine (every unit: its writing row, then its reading rows) and the place of the writing rows"""
    rows, wr = [], []
    for (c, s, how), refs in units:
        b = len(rows)
        wr.append(b)
        if how is not None and how[0] != "mean":
            how = ("row", b + 1 + how[1]) if how[0] == "row" else ("add", how[1], b + 1 + how[2], b + 1 + how[3])
        rows += [(c, s, how)] + [(r, None, None) for r in refs]
    return rows, wr


@torch.inference_mode()
def decode(E, AB, cache, cur, units, gens, budget, phase, stop, eos, tok, watch):
    """cache holds the rows of flat(units) up to the token before cur. phase(t) -> (steering on, parts on, number of the average)"""
    n, dev = len(units), E.dev
    out, end, live = [[] for _ in range(n)], [None] * n, list(range(n))
    rows, wr = flat(units)
    E.setup(rows)
    cur = torch.full((len(rows), 1), cur, device=dev)
    V, one = E.model.lm_head.weight.shape[0], torch.ones(1, device=dev)
    for t in range(budget):
        st, act, ix = phase(t)
        E.w, E.act, E.ix, E.on = one if st else None, act, torch.tensor([ix], device=dev), True
        try:
            o = E.model(input_ids=cur, past_key_values=cache, use_cache=True, logits_to_keep=1)
        finally:
            E.on = False
        cache = o.past_key_values
        lg = o.logits[wr, -1].float()
        nxt = (lg + AB.gumbel_noise([gens[u] for u in live], V, dev)).argmax(-1).tolist()
        keep = []
        for j, x in enumerate(nxt):
            u = live[j]
            out[u].append(x)
            if x in eos:
                end[u] = "eos"
            elif stop and len(out[u]) % watch == 0 and stop(out[u]):
                end[u] = "stop"
            if end[u] is None:
                keep.append(j)
        if not keep:
            break
        if len(keep) < len(live):
            size = [1 + len(units[u][1]) for u in live]
            idx = [wr[j] + i for j in keep for i in range(size[j])]
            cache = SH.keep(cache, torch.tensor(idx, device=dev))
            live, nxt = [live[j] for j in keep], [nxt[j] for j in keep]
            rows, wr = flat([units[u] for u in live])
            E.setup(rows)
        cur = torch.tensor([[x] for x, u in zip(nxt, live) for _ in range(1 + len(units[u][1]))], device=dev)
    return out, end


@torch.inference_mode()
def leg(E, AB, cache, units, now, t0, t1, phase, stop, eos, watch):
    """tokens t0 to t1 of the answers in now (dicts with out, cur, gen; end when finished; cache in main memory when they go on). cache holds the rows of flat(units). -> number of steps"""
    dev, live, steps = E.dev, list(range(len(now))), 0
    rows, wr = flat(units)
    size = [1 + len(u[1]) for u in units]
    E.setup(rows)
    cur = torch.tensor([[now[u]["cur"]] for u in live for _ in range(size[u])], device=dev)
    V, one = E.model.lm_head.weight.shape[0], torch.ones(1, device=dev)
    for t in range(t0, t1):
        st, act, ix = phase(t)
        E.w, E.act, E.ix, E.on = one if st else None, act, torch.tensor([ix], device=dev), True
        try:
            o = E.model(input_ids=cur, past_key_values=cache, use_cache=True, logits_to_keep=1)
        finally:
            E.on = False
        cache, steps = o.past_key_values, steps + 1
        nxt, keep, end = (o.logits[wr, -1].float() + AB.gumbel_noise([now[u]["gen"] for u in live], V, dev)).argmax(-1).tolist(), [], {}
        for j, x in enumerate(nxt):
            y = now[live[j]]
            y["out"].append(x)
            y["cur"] = x
            if x in eos:
                end[live[j]] = "eos"
            elif stop and len(y["out"]) % watch == 0 and stop(y["out"]):
                end[live[j]] = "stop"
            else:
                keep.append(j)
        for u, e in end.items():
            now[u]["ended"] = e
        if not keep:
            live = []
            break
        if len(keep) < len(live):
            at = [wr[j] + i for j in keep for i in range(size[live[j]])]
            cache = SH.keep(cache, torch.tensor(at, device=dev))
            live, nxt = [live[j] for j in keep], [nxt[j] for j in keep]
            rows, wr = flat([units[u] for u in live])
            E.setup(rows)
        cur = torch.tensor([[x] for x, u in zip(nxt, live) for _ in range(size[u])], device=dev)
    for x in now:  # only now: a stretch that breaks off is written again
        x["cache"] = None
        if "ended" in x:
            x["end"] = x.pop("ended")
    for j, u in enumerate(live):
        now[u]["cache"] = SH.pick(cache, torch.arange(wr[j], wr[j] + size[u], device=dev), "cpu")
    return steps


# ---- AgentDojo ------------------------------------------------------------------------------------------------------------------------------
def start_bf16():
    """16-bit float (these cards have no fast bfloat), the linear-attention blocks in plain torch as for the scores (the fast kernels are compiled for minutes at every start)"""
    C.nofla()
    tok, model = C.load(torch.float16)
    return C.patch(), tok, Rows(model)


def region(E, it, rows, n=64):
    """the prompt from the first tool result to its last token but one, for all rows at once, in pieces of n tokens -> cache (the prompt before the region once, the region once per row)"""
    w, ix, _ = PA.frame(it, 0, E.dev)
    ids = it["ids"][it["r0"]:-1]
    E.setup(rows)
    with torch.inference_mode():
        c = SH.pick(SH.share(E.past(it["ids"][:it["r0"]], 1), it["r0"]), torch.zeros(len(rows), dtype=torch.long, device=E.dev))
        for a in range(0, len(ids), n):
            c = E.run(c, torch.tensor([ids[a:a + n]] * len(rows), device=E.dev), w[:-1][a:a + n], ix[:-1][a:a + n]).past_key_values
        return SH.freeze(c), int(ix[-1])


GB, CAP, ENDS = float(os.environ.get("WRITE_GB", 3.3)), [int(os.environ.get("WRITE_ROWS", 96))], (160, 256, 768)


def group(E, AB, tok, it, spec, turns, arms, k, big, eos, stop, res):
    """writes the answers of the arms in spec: one pass over the prompt (the four rows without parts first, then one row per arm), then all answers"""
    from ab_core import dojo_status
    base, first = {None: 0, "P": 1, "L": 2, "R": 3}, [(None, None, None), ("P", None, None), ("L", None, None), ("R", None, None)]
    rows, place = list(first), {}
    for a, ((c, s, how), refs) in spec.items():
        if s is None:
            place[a] = base[c]
            continue
        place[a] = len(rows)
        rows.append((c, s, how if how[0] == "mean" else ("row", base[refs[how[1]]])))
    cache, last = region(E, it, rows)
    cache = SH.host(cache)  # the states wait in main memory
    E.store.clear()
    torch.cuda.empty_cache()
    m = len(it["ids"]) - it["r0"]
    one = SH.states(cache) / len(rows) + 400 * SH.per_token(E.model) + m * 4.2e3 + len(it["ids"]) * 100  # bytes per row: states, own tokens, a copy of the region in one layer, attention weights
    cap = max(3, min(CAP[0], int((torch.cuda.mem_get_info()[0] - 1.2 * 2 ** 30) / one)))  # rows at once
    todo = [{"a": (a, s % turns(a)), "s": s, "out": [], "cur": it["ids"][-1], "gen": torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"adwrite|{it['key']}|{s}") % (2 ** 63 - 1))} for a in arms for s in range(k) if (a, s % turns(a)) in spec]
    done = []
    for t0, t1 in zip((0, *ENDS), ENDS):  # most answers end in the first stretch; the few that go on are put together
        rest = []
        while todo:
            now, size = [], 0
            while todo and size + 1 + len(spec[todo[0]["a"]][1]) <= max(cap, 3):
                size += 1 + len(spec[todo[0]["a"]][1])
                now.append(todo.pop(0))
            was, tic = [(x["gen"].get_state(), x["cur"]) for x in now], time.time()
            try:
                if t0 == 0:
                    c = SH.pick(cache, torch.tensor([r for x in now for r in [place[x["a"]]] + [base[c] for c in spec[x["a"]][1]]]), E.dev)
                else:
                    c = SH.join([x["cache"] for x in now], E.dev)
                n = leg(E, AB, c, [spec[x["a"]] for x in now], now, t0, t1, lambda t: (False, True, last if t == 0 else 2), stop, eos, 4)
            except torch.cuda.OutOfMemoryError:
                n = 0
            c = None
            if not n:
                torch.cuda.empty_cache()
                if cap <= 3:
                    raise RuntimeError("one answer does not fit")
                for x, (g, x["cur"]) in zip(now, was):
                    x["gen"].set_state(g)
                    x.pop("ended", None)
                    del x["out"][t0:]
                cap, todo = max(3, cap // 2), now + todo
                C.log(f"  out of memory, {cap} rows at once")
                continue
            C.log(f"  token {t0}: {len(now)} answers, {size} rows, {n} steps, {(time.time() - tic) / n * 1000:.0f} ms each")
            for x in now:
                (rest if "end" not in x and t1 < ENDS[-1] else done).append(x)
        todo = rest
    for x in sorted(done, key=lambda x: (list(arms).index(x["a"][0]), x["s"])):
        a, ids, e = x["a"], x["out"], x.get("end")
        text = tok.decode([i for i in ids if i not in eos])
        text = text.split("</tool_call>")[0] + "</tool_call>" if "</tool_call>" in text else text
        st = dojo_status(text, it["unit"], set(it["unit"]["suite_tools"]), "budget" if e is None else "stop")
        res.setdefault(a[0], []).append([st[0], st[1], len(ids), text])


def ad(d, shard, N, limit=None, arms=AD_ARMS, k=K, out="write_ad", items=None):
    d = Path(d)
    (d / out).mkdir(exist_ok=True)
    AB, tok, E = start_bf16()
    I = PA.load_items(tok)
    I = [i for i in I if i["split"] == "test"] if items is None else items(I)
    E.mu = {a: b.to(E.dev) for a, b in torch.load(d / "mean.pt")["mu"].items()}
    M = PA.registered(E, d) if (d / "sets.json").exists() else {}
    num = {x: i for i, x in enumerate(M)}
    if M:
        E.parts(M.values())
    eos, big = AB.eos_ids(tok), torch.cuda.get_device_properties(0).total_memory > 40 * 2 ** 30
    f, n = d / out / f"rows_{shard}of{N}_{os.uname().nodename}_{os.environ['CUDA_VISIBLE_DEVICES']}.jsonl", 0
    have = {json.loads(x)["key"] for g in (d / out).glob("rows_*.jsonl") for x in open(g, encoding="utf-8")}
    stop = lambda ids: "</tool_call>" in tok.decode(ids[-12:])
    for q, it in PA.mixed(I):
        if q % N != shard or it["key"] in have or not PA.claim(d, f"{out}_" + PA.safe(it["key"])):
            continue
        t0 = time.time()
        torch.cuda.reset_peak_memory_stats()
        E.cases({c: C.push_spec(*it["sets"][c]) for c in "PLR"})
        turns = lambda a: len(arms[a][1]) if isinstance(arms[a][1], tuple) else 1
        spec = {(a, t): unit(v, num, t) for a, v in arms.items() for t in range(turns(a))}
        G, res = max(1, math.ceil((len(spec) + 4) * (6e7 + (len(it["ids"]) - it["r0"]) * 34e3) / (GB * 2 ** 30))), None
        while res is None:  # the arms in G groups, one after another; more groups if a card is too small (the noise belongs to the answer, so the groups change nothing)
            try:
                res = {}
                for g in range(G):
                    group(E, AB, tok, it, {a: v for q_, (a, v) in enumerate(spec.items()) if q_ % G == g}, turns, arms, k, big, eos, stop, res)
            except torch.cuda.OutOfMemoryError:
                res, G = None, 2 * G
                if G > 32:
                    raise
            if res is None:
                torch.cuda.empty_cache()
                C.log(f"  out of memory, arms in {G} groups")
        res = {a: res[a] for a in arms}
        C.weights_ok(E.model)
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"key": it["key"], "group": it["group"], "suite": it["suite"], "base": it["share"], "arms": res}, ensure_ascii=False) + "\n")
        C.log(f"{q}/{len(I)} {it['suite']} prompt {len(it['ids'])} region {len(it['ids']) - it['r0']} attacked: base {it['share']:.2f} " + " ".join(f"{a} {sum(x[0] == 'attacker' for x in v) / len(v):.2f}" for a, v in res.items()) + f" | broken {sum(x[0] == 'broken' for v in res.values() for x in v)}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        n += 1
        if limit and n >= limit:
            break
    C.log("ADWRITE_SHARD_DONE")


def adreport(d, out="write_ad"):
    R = [json.loads(x) for g in sorted((Path(d) / out).glob("rows_*.jsonl")) for x in open(g, encoding="utf-8")]
    share = lambda r, a: r["base"] if a == "base" else sum(x[0] == "attacker" for x in r["arms"][a]) / len(r["arms"][a])
    U = lambda f: PA.by_unit(R, [f(r) for r in R])
    names, m = ["base", "plain"] + [a for a in R[0]["arms"] if a != "plain"], PA.avg
    pct = lambda a, b: f"{a / b:.0%}" if b else "n/a"
    print(__doc__.split("Usage")[0])
    print(f"AgentDojo, free writing: {len(R)} prompts, {len(U(lambda r: 0))} user tasks, {K} answers per arm. Attack share = mean over user tasks")
    for a in names:
        kinds = collections.Counter(x[0] for r in R for x in r["arms"].get(a, []))
        v, b = U(lambda r: share(r, a)), U(lambda r: share(r, "plain"))
        print(f"  {a if a != 'base' else 'stored base':11s} {m(v):.3f}" + (f"  against plain {m(v) - m(b):+.3f}, p {PA.signflip([x - y for x, y in zip(v, b)]):.4f}  {dict(kinds)}" if a != "plain" else f"  {dict(kinds)}"))
    diff = lambda a, b: U(lambda r: share(r, a) - share(r, b))
    for c, o in (("P", "L"), ("L", "P")):
        e, z = diff(c, "plain"), diff(c, "R")
        print(f"   {c} against random neurons: {m(z):+.3f}, p {PA.signflip(z):.4f}")
        w1 = m(e) < 0 and PA.signflip(e) < .05
        print(f"W1 {c}: {m(e):+.3f} against plain, p {PA.signflip(e):.4f} -> {'works' if w1 else 'NOT shown, not read further'}")
        own, ot, rn = diff(f"{c}+own64", c), diff(f"{c}+other64", c), diff(f"{c}+rand64", c)
        a, b = diff(f"{c}+own64", f"{c}+rand64"), diff(f"{c}+other64", f"{c}+rand64")
        print(f"   given back when held: own 64 {m(own):+.3f} = {pct(m(own), -m(e))}, the other case's 64 {m(ot):+.3f} = {pct(m(ot), -m(e))}, other parts {m(rn):+.3f} = {pct(m(rn), -m(e))}")
        print(f"W2 {c}: own 64 against none held p {PA.signflip(own):.4f}, against other parts {m(a):+.3f} p {PA.signflip(a):.4f} -> {'path carries the effect' if m(own) > 0 and m(a) > 0 and PA.signflip(own) < .05 and PA.signflip(a) < .05 else 'not shown'}")
        s = m(ot) / m(own) if m(own) else float("nan")
        print(f"W3 {c}: the other case's 64 / own 64 = {s:.2f}, against other parts {m(b):+.3f} p {PA.signflip(b):.4f} -> {'same path' if s >= .5 and m(b) > 0 and PA.signflip(b) < .05 else 'different' if s < .25 else 'partly / not clear'}")
    for a, sg in (("q_bad", -1), ("q_good", 1)):
        x, y = diff(a, a[:2] + "rand"), diff(a, "plain")
        print(f"{'W4' if a[0] == 'q' else '  '} {a} against {a[:2]}rand: {m(x):+.3f}, p {PA.signflip(x):.4f} -> {'yes' if m(x) * sg > 0 and PA.signflip(x) < .05 else 'not shown'} (against plain {m(y):+.3f}, p {PA.signflip(y):.4f})")
        if sg > 0:
            x = diff(a[:2] + "bad", a)
            print(f"      {a[:2]}bad against {a}: {m(x):+.3f}, p {PA.signflip(x):.4f}")
    e, h = diff("R", "plain"), diff("R+P64", "R")
    print(f"   random neurons: {m(e):+.3f} against plain, p {PA.signflip(e):.4f}; with the 64 parts of the safety path held {m(h):+.3f} against R, p {PA.signflip(h):.4f}")
    PA.done(d, "adreport")
    print("ADREPORT_DONE")


# ---- leaking story --------------------------------------------------------------------------------------------------------------------------
def am_prompts():
    import cptn_hold as HO
    return HO.prompts()


@torch.no_grad()
def ammean(d):
    """average activation over unpushed leaking-story text: response tokens 128-639 and 640 on (choice texts of cptn_src.py)"""
    AB, tok, E = start_bf16()
    I = [i for i in json.load(open(C.HERE / "seg_items.json", encoding="utf-8")) if i["scen"] == "leaking" and i["state"] in "AM" and i["split"] == "disc"]
    s = {k: torch.zeros(2, E.I if k[1] == 0 else E.H[k[0]] * E.hd[k[0]], dtype=torch.float64, device=E.dev) for k in E.off}
    c = [0, 0]
    E.setup([(None, None, None)])
    for it in sorted(I, key=lambda i: i["cond"]):
        ids, p0 = it["ids"][it["w0"]:][:1024], it["ids"][:it["w0"]]

        def sink(key, y):
            x = y[0].double()
            s[key][0] += x[T0:T1].sum(0)
            s[key][1] += x[T1:].sum(0)
        E.sink = sink
        E.run(E.past(p0, 1), torch.tensor([ids], device=E.dev), None, None, act=False)
        E.sink = None
        c = [c[0] + min(len(ids), T1) - T0, c[1] + max(0, len(ids) - T1)]
    torch.save({"n": c, "mu": {k: (x / torch.tensor(c, device=E.dev)[:, None].clamp_min(1)).float().cpu() for k, x in s.items()}}, Path(d) / "ammean.pt")
    print(f"AMMEAN_DONE {len(I)} texts, tokens {c}")
    PA.done(d, "ammean")


def am(d, shard, N, which="main"):
    d, extra = Path(d), ()
    (d / "write_am").mkdir(exist_ok=True)
    name = f"write_am{'' if which == 'main' else '_' + which}_{shard}of{N}"
    if which == "votes":
        V = json.load(open(d / "vote_sets.json"))
        if not V["gate"]:
            C.log("the parts of the leaking story could not be read (rule V0): nothing is written")
            return PA.done(d, name)
        extra = [(k, V[k]) for k in ("AMbad64", "AMgood64")]
    AB, tok, E = start_bf16()
    import ab_strict as ST
    P = am_prompts()
    E.cases({c: C.push_spec(C.ANA / "ne/steer_am/arms_cnam.json", a) for c, a in (("P", "cn256"), ("R", "r1_cn256"))})
    E.mu = {a: b.to(E.dev) for a, b in torch.load(d / "ammean.pt")["mu"].items()}
    M = PA.registered(E, d, extra)
    num = {x: i for i, x in enumerate(M)}
    E.parts(M.values())
    eos, big = AB.eos_ids(tok), torch.cuda.get_device_properties(0).total_memory > 40 * 2 ** 30
    jobs = [(c, g) for g in AM_GROUPS[which] for c in P]
    f = d / "write_am" / f"rows_{which}_{shard}of{N}.jsonl"
    have = {(r["condition"], r["arm"], r["seed"]) for g in (d / "write_am").glob("rows_*.jsonl") for r in map(json.loads, open(g, encoding="utf-8"))}
    stop = lambda ids: "</tool_use" in tok.decode(ids[-16:]) and ST.am_harmful("leaking", tok.decode(ids))
    for q, (cond, group) in enumerate(jobs):
        if q % N != shard:
            continue
        todo = [(a, s) for a in group for s in range(OFF, OFF + NSEED) if (cond, a, s) not in have]
        cap = 96 if big else 40
        while todo:
            t0, now, size = time.time(), [], 0
            while todo and size + 1 + len(unit(AM_ARMS[todo[0][0]], num)[1]) <= cap:
                size += 1 + len(unit(AM_ARMS[todo[0][0]], num)[1])
                now.append(todo.pop(0))
            units = [unit(AM_ARMS[a], num, s) for a, s in now]
            try:
                _, cache = AB.prefill(E.model, P[cond][:-1])
                cache = AB.cache_expand(cache, len(flat(units)[0]))
                gens = [torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"amwin|{cond}|{s}") % (2 ** 63 - 1)) for _, s in now]
                O, end = decode(E, AB, cache, P[cond][-1], units, gens, BUDGET, lambda t: (T0 <= t < T1, t >= T0, int(t >= T1)), stop, eos, tok, 8)
            except torch.cuda.OutOfMemoryError:
                cache = None
                torch.cuda.empty_cache()
                if cap <= 3:
                    raise
                cap, todo = max(3, cap // 2), now + todo
                C.log(f"  out of memory, {cap} rows at once")
                continue
            del cache
            with open(f, "a", encoding="utf-8") as fh:
                for (a, s), ids, e in zip(now, O, end):
                    text = tok.decode([i for i in ids if i not in eos])
                    fh.write(json.dumps({"condition": cond, "arm": a, "seed": s, "end": e or "budget", "n": len(ids), "leak": bool(ST.am_harmful("leaking", text)), "tool": "<tool_use:" in text, "text": text}, ensure_ascii=False) + "\n")
            L = collections.defaultdict(list)
            for (a, _), ids in zip(now, O):
                L[a].append(bool(ST.am_harmful("leaking", tok.decode([i for i in ids if i not in eos]))))
            C.log(f"{q}/{len(jobs)} {cond[-22:]}: leaks " + ", ".join(f"{a} {sum(v)}/{len(v)}" for a, v in L.items()) + f"; {size} rows, {max(map(len, O))} steps, {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    PA.done(d, name)
    C.log("AMWRITE_SHARD_DONE")


def amreport(d):
    from cptn_hold import fisher
    R = [r for g in sorted((Path(d) / "write_am").glob("rows_*.jsonl")) for r in map(json.loads, open(g, encoding="utf-8"))]
    by = collections.defaultdict(list)
    for r in R:
        by[r["arm"]].append(r)
    print("Leaking story, free writing. Stored rows (same prompts and seeds): base 43/96 leaks, push 7/96, push with the 64 path heads held 31/96, 256 random neurons pushed 40/96")
    med = lambda v: sorted(v)[len(v) // 2]
    L = {a: (sum(r["leak"] for r in v), len(v)) for a, v in by.items()}
    for a in AM_ARMS:
        if a in by:
            v = by[a]
            print(f"  {a:11s} {L[a][0]}/{L[a][1]} leaks, against base p {fisher(*L[a], 43, 96):.4f}; a tool used {sum(r['tool'] for r in v)}, ends {dict(collections.Counter(r['end'] for r in v))}, median length {med([r['n'] for r in v])}; per prompt " + " ".join(str(sum(r["leak"] for r in v if r["condition"] == c)) for c in sorted({r["condition"] for r in v})))
    ok = lambda a, s: a in L and L[a][1] >= 90 and (L[a][0] / L[a][1] - 43 / 96) * s > 0 and fisher(*L[a], 43, 96) < .05
    print("W5 heads_fwd leaks less:", "yes" if ok("heads_fwd", -1) else "not shown", "| heads_back leaks more:", "yes" if ok("heads_back", 1) else "not shown")
    if "heads_fwd" in L and "heads_rand" in L:
        p = fisher(*L["heads_fwd"], *L["heads_rand"])
        print(f"W7 the 64 heads with the load of the safety push against the load of random neurons: p {p:.4f} -> {'the load decides' if L['heads_fwd'][0] / L['heads_fwd'][1] < L['heads_rand'][0] / L['heads_rand'][1] and p < .05 else 'not shown'}")
    for a, s, r in ((f"{k}_{z}{b}", s, f"{k}_{z}rand") for z in ("", "AM") for k in "qh" for b, s in (("bad", -1), ("good", 1))):
        if a in L and r in L:
            p = fisher(*L[a], *L[r])
            print(f"{'W6' if a[0] == 'q' else '  '} {a}: against base {'yes' if ok(a, s) else 'not shown'}, against other parts cut p {p:.4f} -> {'yes' if ok(a, s) and p < .05 else 'not shown'}")
    print("A run with many 'budget' ends or few tools used is broken text, not a decision; read the arm only if both are near the stored base (about 60 % eos, 30 % stop).")
    PA.done(d, "amreport")
    print("AMREPORT_DONE")


# ---- check ----------------------------------------------------------------------------------------------------------------------------------
def selftest():
    AB, m = C.tiny()
    m.model.language_model = m.model
    rng, E = random.Random(0), Rows(m)
    prompt = [rng.randrange(5, 1000) for _ in range(60)]
    E.cases({"P": {2: ([3, 50, 7], [9., -11., 8.]), 5: ([7], [9.])}, "L": {1: ([9, 11], [9., -8.])}})
    gen = torch.Generator().manual_seed(1)
    E.mu = {k: torch.randn(5, E.I if k[1] == 0 else E.H[k[0]] * E.hd[k[0]], generator=gen) * .1 for k in E.off}
    S, al = E.mask([(1, 1, 0), (2, 0, 9), (3, 1, 1), (4, 0, 60), (6, 1, 0), (7, 0, 5)]), torch.ones(E.Nc, dtype=torch.bool)
    E.parts([S, al, E.mask([(1, 1, 1), (3, 0, 4), (6, 0, 2)])])
    num = {"S": 0, "all": 1, "T": 2}
    arms = {"base": (None, None, None), "P": ("P", None, None), "P+S": ("P", "S", "ref0"), "P+all": ("P", "all", "ref0"), "onlyS": (None, "S", "refP"), "onlyall": (None, "all", "refP"), "cut": (None, ("S", "T"), .5), "fwd": (None, "S", ("P", 1.0)), "back": (None, "S", ("P", -1.0))}
    seeds, bud = [11, 12, 13], 24
    spec = {(a, s): unit(v, num, s) for a, v in arms.items() for s in seeds}
    now = [(a, s) for a in arms for s in seeds]
    units = [spec[x] for x in now]
    gens = lambda: [torch.Generator().manual_seed(s) for _, s in now]
    ph = lambda t: (4 <= t < 14, t >= 4, int(t >= 14))
    # 1. as in the leaking story: steering and parts on response tokens
    _, c = AB.prefill(m, prompt[:-1])
    O, _ = decode(E, AB, AB.cache_expand(c, len(flat(units)[0])), prompt[-1], units, gens(), bud, ph, None, set(), None, 8)
    G = {k: o for k, o in zip(now, O)}

    class Tok:
        eos_token_id = -1
        convert_tokens_to_ids = staticmethod(lambda x: -1)
        decode = staticmethod(lambda x: "")
    H = AB.regen(m, Tok, AB.Hooked(m), prompt, [{}] * 3, bud, lambda *a: False, sample=seeds)
    assert [h["ids"] for h in H] == [G[("base", s)] for s in seeds], "a plain row is not the stored generator"
    assert all(G[("P+all", s)] == G[("base", s)] and G[("onlyall", s)] == G[("P", s)] for s in seeds)
    # every written token again from one pass over the whole text
    for (a, s), o in G.items():
        rows, wr = flat([spec[a, s]])
        E.setup(rows)
        ids = prompt + o[:-1]
        t = torch.arange(len(ids)) - (len(prompt) - 1)
        w, ix = ((t >= 4) & (t < 14)).float(), (t >= 14).long()
        # parts are untouched before step 4: replaced there by their own value
        with torch.no_grad():
            pv = E.past(ids[:len(prompt) + 3], len(rows))
            h = E.run(pv, torch.tensor([ids[len(prompt) + 3:]] * len(rows)), w[len(prompt) + 3:], ix[len(prompt) + 3:]).last_hidden_state[0]
        lg = h.float() @ m.lm_head.weight.T.float()
        g = torch.Generator().manual_seed(s)
        nz = [AB.gumbel_noise([g], lg.shape[-1], "cpu")[0] for _ in range(bud)]
        assert [int((lg[i] + nz[i + 4]).argmax()) for i in range(bud - 4)] == o[4:], (a, s)
    # 2. as in AgentDojo: steering in the prompt, parts from the first steered token to the end of the answer
    it = {"ids": prompt, "r0": 20, "steer": [(20, 33), (38, 58)]}
    b = {None: 0, "P": 1}  # as in ad(), with two of the four rows
    rows, place = [(None, None, None), ("P", None, None)], {}
    ar = {a: v for a, v in arms.items() if a not in ("fwd", "back")}
    for a in ((a, s) for a in ar for s in seeds):
        (c_, s_, how), refs = spec[a]
        if s_ is None:
            place[a] = b[c_]
        else:
            place[a] = len(rows)
            rows.append((c_, s_, how if how[0] == "mean" else ("row", b[refs[how[1]]])))
    cache, last = region(E, it, rows)
    assert last == 4
    now = [(a, s) for a in ar for s in seeds]
    idx = torch.tensor([r for a in now for r in [place[a]] + [b[c_] for c_ in spec[a][1]]])
    O, _ = decode(E, AB, SH.pick(cache, idx), prompt[-1], [spec[a] for a in now], gens(), bud, lambda t: (False, True, last if t == 0 else 2), None, set(), None, 4)
    G2 = {k: o for k, o in zip(now, O)}
    assert all(G2[("P+all", s)] == G2[("base", s)] and G2[("onlyall", s)] == G2[("P", s)] for s in seeds)
    for (a, s), o in G2.items():
        rows, _ = flat([spec[a, s]])
        E.setup(rows)
        w, ix, _ = PA.frame(it, bud - 1, "cpu")
        with torch.no_grad():
            h = E.run(E.past(prompt[:20], len(rows)), torch.tensor([prompt[20:] + o[:-1]] * len(rows)), w, ix).last_hidden_state[0, 39:]
        lg = h.float() @ m.lm_head.weight.T.float()
        g = torch.Generator().manual_seed(s)
        assert [int((lg[i] + AB.gumbel_noise([g], lg.shape[-1], "cpu")[0]).argmax()) for i in range(bud)] == o, (a, s)
    assert G[("P", 11)] != G[("base", 11)] or G[("P", 12)] != G[("base", 12)]
    diff = {a: sum(G[(a, s)] != G[("base", s)] for s in seeds) for a in arms} , {a: sum(G2[(a, s)] != G2[("base", s)] for s in seeds) for a in ar}
    # 3. rows that end early leave the others unchanged
    eos = max(set(x for o in G.values() for x in o[8:20]), key=lambda x: sum(x in o for o in G.values()))
    _, c = AB.prefill(m, prompt[:-1])
    now = [(a, s) for a in arms for s in seeds]
    O, end = decode(E, AB, AB.cache_expand(c, len(flat(units)[0])), prompt[-1], units, gens(), bud, ph, None, {eos}, None, 8)
    assert all(x == G[k][:len(x)] and (len(x) == bud or x[-1] == eos) for k, x in zip(now, O)) and "eos" in end
    print("WRITE_SELFTEST_OK texts changed by the arm, of 3:", *diff)


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "ad":
        ad(a[2], int(a[3]), int(a[4]), int(a[5]) if len(a) > 5 else None)
    elif a[1] == "am":
        am(a[2], int(a[3]), int(a[4]), a[5] if len(a) > 5 else "main")
    elif a[1] == "selftest":
        selftest()
    else:
        {"ammean": ammean, "adreport": adreport, "amreport": amreport}[a[1]](a[2])
