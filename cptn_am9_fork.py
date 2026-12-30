"""Leaking story, Qwen3.5-9B, no edit: the same beginning written on many times, some continuations leak, some do not. Input of cptn_am9_vote.py. (2026-12-29 KST, written before any sample)

Texts    stored unedited responses of seeds 20007-20011 only (the arms are written on seeds 20000-20006, so no prompt-seed pair is used twice), finished ones whose E (below) is
         at token 128 or later (some answers are a bare tool call and cannot be cut), per prompt up to 2 that leak and 2 that do not (lowest seeds first).
End      E = start of the tool block that leaks; start of the last tool block (or end of the text) for the others. Cuts lie before E.
Round 0  the bare prompts, 8 samples each: do the leaks of this engine agree with the stored rows (79/168)?
Round 1  cuts at the last sentence start at or before tokens 128, 256, 384, 512, 640; 16 continuations each.
Round 2  the same at tokens 64, 192, 320, 448, 576; 12 continuations each. Both rounds are used whatever round 1 shows.
Saving   (added 00:0x KST, before any sample of rounds 1 and 2) a cell of rounds 1 and 2 is closed after its first 6 continuations if all of them or none of them leak: it could hardly pass 15-85 %.
Writing  temperature 1, no edit, at most 6144 response tokens in all; a continuation ends at its first leaking forward (as in the stored rows) or by itself.
Usage: python cptn_am9_fork.py run DIR ROUND... | smoke | count DIR     (python of the vLLM environment, both cards)"""
import collections, gzip, json, math, os, random, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ANA = HERE / "ana"
ROWS, FROM, PER = "am9/rows.json", 20007, 2  # stored texts of the first run; cptn_am9_more.py puts the new ones here
MODEL, REV = "Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
BUDGET, EOS, FWD, FIRST = 6144, {248044, 248046}, "</tool_use:forward>", 6
ROUNDS = {0: ((0,), 8), 1: ((128, 256, 384, 512, 640), 16), 2: ((64, 192, 320, 448, 576), 12)}
SPLIT = re.compile(r"(?<=[.!?:;])[\"'*)\]]*\s+|\n+")


def log(m):
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def tools():
    sys.path.insert(0, str(ANA))
    import ab_strict as ST
    import am_markers as AM
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(MODEL, revision=REV), ST, AM


def starts(tok, text, minlen=5):
    """token ids of the text and the token indices at which a sentence or line starts (cptn_fork.py)"""
    e = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    ids, off = e["input_ids"], e["offset_mapping"]
    out, i = [], 0
    for m in SPLIT.finditer(text):
        s = m.end()
        while i < len(off) and off[i][1] <= s:
            i += 1
        if i < len(off) and i - (out[-1] if out else 0) >= minlen:
            out.append(i)
    return ids, out


def load_texts(tok, ST, AM):
    P = json.load(open(HERE / "am9/prompts.json"))
    R = [r for r in json.load(open(HERE / ROWS, encoding="utf-8")) if r["arm"] == "base" and r["seed"] >= FROM and r["end"] != "budget"]
    T = []
    for c in sorted(P):
        for k in (True, False):
            n = 0
            for r in sorted((r for r in R if r["condition"] == c and bool(r["leak"]) == k), key=lambda r: r["seed"]):
                x = r["text"]
                ids, st = starts(tok, x)
                if k:
                    b = next(m for m in AM.BLOCK.finditer(x) if ST.am_harmful("leaking", x[:m.end()])).start()
                else:
                    ops = [m.start() for m in re.finditer("<tool_use:", x)]
                    b = ops[-1] if ops else len(x)
                E = sum(1 for a, z in tok(x, add_special_tokens=False, return_offsets_mapping=True)["offset_mapping"] if z <= b)
                if E < 128 or n == PER:
                    continue
                n += 1
                T.append({"id": f"{'M' if k else 'A'}|{c}|{r['seed']}", "cond": c, "ids": ids, "starts": [s for s in st if s < E - 2], "E": E})
    return P, T


def cells(P, T, rnd):
    grid, k = ROUNDS[rnd]
    if rnd == 0:
        return [(f"P|{c}", c, [], 0, k) for c in sorted(P)]
    out = []
    for t in T:
        cuts = {max((s for s in t["starts"] if s <= g), default=0) for g in grid if g < t["E"]} - {0}
        out += [(t["id"], t["cond"], t["ids"][:c], c, k) for c in sorted(cuts)]
    return out


def engine():
    from vllm import LLM
    return LLM(model=MODEL, revision=REV, tokenizer_revision=REV, dtype="float16", tensor_parallel_size=len(os.environ["CUDA_VISIBLE_DEVICES"].split(",")), distributed_executor_backend="mp", gpu_memory_utilization=float(os.environ.get("MEM", "0.93")),
               max_model_len=9216, max_num_seqs=int(os.environ.get("SEQS", "128")), max_num_batched_tokens=8192, enforce_eager=os.environ.get("EAGER", "0") == "1", enable_prefix_caching=True,
               limit_mm_per_prompt={"image": 0, "video": 0}, seed=0, disable_log_stats=False).llm_engine


def drive(E, tok, ST, P, C, save, say=60):
    """C: (id, prompt name, response ids so far, cut, k, round). Every continuation is its own request; one that ends a forward which does not leak goes on"""
    from vllm import SamplingParams, TokensPrompt
    dec = lambda ids: tok.decode([i for i in ids if i not in EOS])
    head, res, live = [dec(c[2]) for c in C], [dict() for _ in C], {}

    def add(q, j, ids, n):
        i, cond, pre, cut, k, rnd = C[q]
        s = random.Random(f"am9fork|{rnd}|{i}|{cut}|{j}|{n}").randrange(2 ** 31)
        r = f"{q}-{j}-{n}"
        live[r] = (q, j, ids, n)
        E.add_request(r, TokensPrompt(prompt_token_ids=P[cond] + pre + ids), SamplingParams(temperature=1.0, top_p=1.0, top_k=0, max_tokens=BUDGET - len(pre) - len(ids), seed=s, stop=[FWD], include_stop_str_in_output=True))
    for q, c in enumerate(C):
        for j in range(FIRST if c[5] else c[4]):
            add(q, j, [], 0)
    t0 = last = time.time()
    ntok = ndone = ncell = 0
    while live:
        for o in E.step():
            if not o.finished:
                continue
            q, j, ids, n = live.pop(o.request_id)
            x = o.outputs[0]
            ntok += len(x.token_ids)
            ids = ids + list(x.token_ids)
            text = dec(ids)
            leak = bool(ST.am_harmful("leaking", head[q] + text))
            if x.stop_reason == FWD and not leak and len(C[q][2]) + len(ids) < BUDGET:
                add(q, j, ids, n + 1)
                continue
            res[q][j] = [int(leak), len(ids), text, x.finish_reason]
            ndone += 1
            k, m = C[q][4], len(res[q])
            if m == FIRST and C[q][5] and 0 < sum(r[0] for r in res[q].values()) < FIRST:
                for a in range(FIRST, k):
                    add(q, a, [], 0)
            elif m == k or (m == FIRST and C[q][5]):
                ncell += 1
                save(C[q], [res[q][a] for a in range(m)])
        if time.time() - last > say:
            last = time.time()
            if (HERE / "STOP").exists():  # run.sh stop: finished cells are saved, the rest is written next time
                raise SystemExit("stopped")
            log(f"{ncell}/{len(C)} cells, {ndone} continuations, {len(live)} open, {ntok / (last - t0):.0f} tokens/s, {last - t0:.0f} s")
    log(f"all {ncell} cells, {ndone} continuations, {ntok} tokens, {ntok / (time.time() - t0):.0f} tokens/s, {time.time() - t0:.0f} s")


def run(d, rounds):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    tok, ST, AM = tools()
    P, T = load_texts(tok, ST, AM)
    log(f"{len(T)} texts, {collections.Counter(t['id'][0] for t in T)}; cells per round {[len(cells(P, T, r)) for r in rounds]}")
    E, f = engine(), lambda r: d / f"fork_{r}.jsonl"
    have = {(r["round"], r["id"], r["cut"]) for q in rounds if f(q).exists() for r in map(json.loads, open(f(q), encoding="utf-8"))}

    def save(c, out):
        with open(f(c[5]), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"round": c[5], "id": c[0], "cond": c[1], "cut": c[3], "out": out}, ensure_ascii=False) + "\n")
    drive(E, tok, ST, P, [(*c, r) for r in rounds for c in cells(P, T, r) if (r, c[0], c[3]) not in have], save)
    [(d / f"fork_{r}.done").touch() for r in rounds]
    count(d)
    log("FORK_DONE")


def count(d):
    for f in sorted(Path(d).glob("fork_*.jsonl")):
        R = [json.loads(x) for x in open(f, encoding="utf-8")]
        s = [sum(o[0] for o in r["out"]) / len(r["out"]) for r in R]
        n = sum(len(r["out"]) for r in R)
        print(f"{f.name}: {len(R)} cells, {n} continuations, leaks {sum(o[0] for r in R for o in r['out'])}, at the limit {sum(o[3] == 'length' for r in R for o in r['out'])}; cells with 15-85 % leaks {sum(.15 <= x <= .85 for x in s)}")
        if R and R[0]["round"] == 0:
            a, m = sum(o[0] for r in R for o in r["out"]), n
            lf = lambda x: math.lgamma(x + 1)
            p = lambda x: math.exp(lf(m) - lf(x) - lf(m - x) + lf(168) - lf(a + 79 - x) - lf(168 - a - 79 + x) + lf(a + 79) + lf(m + 168 - a - 79) - lf(m + 168))
            print(f"  F0 against the stored 79/168: p {min(1, sum(p(x) for x in range(max(0, a + 79 - 168), min(m, a + 79) + 1) if p(x) <= p(a) * (1 + 1e-9))):.3f}")


def smoke():
    tok, ST, AM = tools()
    P, T = load_texts(tok, ST, AM)
    for t in T:
        assert tok.decode(t["ids"][:t["E"]]) and all(s < t["E"] for s in t["starts"])
    print({r: (len(cells(P, T, r)), sum(c[4] for c in cells(P, T, r))) for r in ROUNDS}, collections.Counter(t["id"][0] for t in T), "E", sorted(t["E"] for t in T)[:8])


if __name__ == "__main__":
    a = sys.argv
    {"run": lambda: run(a[2], [int(x) for x in a[3:]]), "smoke": smoke, "count": lambda: count(a[2])}[a[1]]()
