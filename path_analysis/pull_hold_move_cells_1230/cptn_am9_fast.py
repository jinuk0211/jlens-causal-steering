"""cptn_am9_more.py on two cards that share the work: every card has its own engine and takes the next beginning when it has room. Texts, cuts, numbers of continuations, the seed of every
continuation, the check and the rules are those of cptn_am9_more.py; only who writes what changes.
Usage: python cptn_am9_fast.py --model=q9 base DIR | fork DIR | release DIR | merge DIR | totals DIR"""
import collections, json, os, random, sys, time
from pathlib import Path

if not any(a.startswith("--model=") for a in sys.argv):
    sys.argv.append("--model=q9")
import cptn_am9_more as M

F = M.F
CARD = os.environ.get("CUDA_VISIBLE_DEVICES", "")
name = lambda r, i, cut: f"{r}~{i}~{cut}".replace("|", "~").replace("/", "_")


def rows(d):
    out = {}
    for f in sorted(Path(d).glob("part_*.jsonl")):
        for x in map(json.loads, open(f, encoding="utf-8")):
            out[(x["round"], x["id"], x["cut"])] = x
    return out


def drive(E, tok, ST, P, C, save, take, room, say=60):
    """F.drive, but a beginning is only started when fewer than room continuations are open and take(cell) says that it is ours"""
    from vllm import SamplingParams, TokensPrompt
    dec = lambda ids: tok.decode([i for i in ids if i not in F.EOS])
    head, res, live, nxt = {}, {}, {}, iter(range(len(C)))

    def add(q, j, ids, n):
        i, cond, pre, cut, k, rnd = C[q]
        s = random.Random(f"am9fork|{rnd}|{i}|{cut}|{j}|{n}").randrange(2 ** 31)
        r = f"{q}-{j}-{n}"
        live[r] = (q, j, ids, n)
        E.add_request(r, TokensPrompt(prompt_token_ids=P[cond] + pre + ids), SamplingParams(temperature=1.0, top_p=1.0, top_k=0, max_tokens=F.BUDGET - len(pre) - len(ids), seed=s, stop=[F.FWD], include_stop_str_in_output=True))

    def feed():
        while len(live) < room and not (F.HERE / "STOP").exists():
            q = next((q for q in nxt if take(C[q])), None)
            if q is None:
                return
            head[q], res[q] = dec(C[q][2]), {}
            for j in range(F.FIRST if C[q][5] else C[q][4]):
                add(q, j, [], 0)
    t0 = last = time.time()
    ntok = ndone = ncell = 0
    feed()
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
            if x.stop_reason == F.FWD and not leak and len(C[q][2]) + len(ids) < F.BUDGET:
                add(q, j, ids, n + 1)
                continue
            res[q][j] = [int(leak), len(ids), text, x.finish_reason]
            ndone += 1
            k, m = C[q][4], len(res[q])
            if m == F.FIRST and C[q][5] and 0 < sum(r[0] for r in res[q].values()) < F.FIRST:
                for a in range(F.FIRST, k):
                    add(q, a, [], 0)
            elif m == k or (m == F.FIRST and C[q][5]):
                ncell += 1
                save(C[q], [res[q][a] for a in range(m)])
        feed()
        if time.time() - last > say:
            last = time.time()
            F.log(f"{ncell} beginnings of {len(C)} finished on this card, {ndone} continuations, {len(live)} open, {ntok / (last - t0):.0f} tokens/s, {last - t0:.0f} s")
    F.log(f"{ncell} beginnings, {ndone} continuations, {ntok} tokens, {ntok / max(1e-9, time.time() - t0):.0f} tokens/s, {time.time() - t0:.0f} s")


def cells(d):
    tok, ST, AM = F.tools()
    P, T = F.load_texts(tok, ST, AM)
    return tok, ST, P, [(*c, r) for r in (1, 2) for c in F.cells(P, T, r)]


def totals(d):
    C = cells(d)[3]
    (Path(d) / "total_fork").write_text(str(len(C)))
    F.log(f"TOTALS_DONE {len({c[0] for c in C})} texts, {len(C)} beginnings, up to {sum(c[4] for c in C)} continuations")


def base(d):
    M.base(d)
    totals(d)


def release(d):
    """gives back what a run of this card that died had in work"""
    d = Path(d)
    (d / "fclaims").mkdir(exist_ok=True)
    have = {name(*k) for k in rows(d)}
    for f in (d / "fclaims").iterdir():
        if f.read_text() == CARD and f.name not in have:
            f.unlink()


def fork(d):
    d = Path(d)
    release(d)
    tok, ST, P, C = cells(d)
    have = rows(d)
    todo = [c for c in C if (c[5], c[0], c[3]) not in have]

    def take(c):
        try:
            with open(d / "fclaims" / name(c[5], c[0], c[3]), "x") as fh:
                fh.write(CARD)
            return True
        except FileExistsError:
            return False

    def save(c, out):
        with open(d / f"part_{c[5]}_{CARD}.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"round": c[5], "id": c[0], "cond": c[1], "cut": c[3], "out": out}, ensure_ascii=False) + "\n")
    F.log(f"{len(todo)} of {len(C)} beginnings are left")
    if any(not (d / "fclaims" / name(c[5], c[0], c[3])).exists() for c in todo):
        drive(F.engine(), tok, ST, P, todo, save, take, int(1.25 * int(os.environ.get("SEQS", "128"))))
    if (F.HERE / "STOP").exists():
        raise SystemExit("stopped")
    F.log("FORK_PART_DONE")


def merge(d):
    """all beginnings are finished: the files that cptn_am9_vote.py reads"""
    d = Path(d)
    have, C = rows(d), cells(d)[3]
    left = [c for c in C if (c[5], c[0], c[3]) not in have]
    assert not left, f"{len(left)} beginnings are missing"
    for r in (1, 2):
        with open(d / f"fork_{r}.tmp", "w", encoding="utf-8") as fh:
            for c in C:
                if c[5] == r:
                    fh.write(json.dumps(have[(r, c[0], c[3])], ensure_ascii=False) + "\n")
        os.replace(d / f"fork_{r}.tmp", d / f"fork_{r}.jsonl")
    F.count(d)
    I = M.vote().load_cells(d)
    (d / "total_score").write_text(str(len(I)))
    [(d / f"fork_{r}.done").touch() for r in (1, 2)]
    F.log(f"MERGE_DONE {len(I)} beginnings of {len({i['text'] for i in I})} texts have 15-85 % leaks, {sum(len(i['cont']) for i in I)} continuations")


if __name__ == "__main__":
    a = [x for x in sys.argv if not x.startswith("--model=")]
    M.new_texts(a[2])
    {"base": base, "fork": fork, "merge": merge, "totals": totals, "release": release}[a[1]](a[2])
