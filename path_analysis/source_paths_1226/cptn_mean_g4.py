"""E4B writes the leaking story anew with only a path (rule 5 of PLAN_SOURCE_PATH_MEAN.md; cptn_1224, 2026-12-26 KST). cptn_write.decode is made for the two Qwen models; here the hooks of the path
engine (cptn_gemma.Gem) do the same for one new token at a time: at steps 128-639 the parts outside the path get their mean, and the push or the lever adds its directions to the layers. Rows may
belong to different cases: every row has its own path and its own directions (zero where nothing is pushed)."""
import torch


@torch.inference_mode()
def decode(E, AB, cache, cur, rows, gens, budget, window, stop, eos, tok, watch, trace=None):
    """rows: [(directions by layer or None, parts that are out)]; as cptn_write.decode otherwise. gens None: the likeliest word (test)"""
    n, dev = len(rows), E.dev
    out, end, live = [[] for _ in range(n)], [None] * n, list(range(n))

    def use():
        some = next((v for d, _ in rows for v in (d or {}).values()), None)
        L = sorted({l for u in live for l in rows[u][0] or {}})
        push = {l: torch.stack([(rows[u][0] or {}).get(l, torch.zeros_like(some)) for u in live])[:, None] for l in L}
        return torch.stack([rows[u][1] for u in live]).to(dev), push
    E.src, E.w = torch.zeros(1, dtype=torch.long, device=dev), torch.ones(1, device=dev)
    E.l0, E.h0, E.keep, E.mix, E.pm, E.ref = 0, None, None, None, None, E.mean
    sw, push = use()
    cur = torch.full((n, 1), cur, device=dev)
    try:
        for t in range(budget):
            E.on = window[0] <= t < window[1]
            E.sw, E.push = (sw, push) if E.on else (None, None)
            try:
                o = E.model(input_ids=cur, past_key_values=cache, use_cache=True, logits_to_keep=1)
            finally:
                E.on = False
            cache, lg = o.past_key_values, o.logits[:, -1].float()
            if trace is not None:
                trace.append(lg.cpu())
            nxt = (lg if gens is None else lg + AB.gumbel_noise([gens[u] for u in live], lg.shape[-1], dev)).argmax(-1).tolist()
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
                cache = AB.cache_select(cache, torch.tensor(keep, device=dev))
                live, nxt = [live[j] for j in keep], [nxt[j] for j in keep]
                sw, push = use()
            cur = torch.tensor([[x] for x in nxt], device=dev)
    finally:
        E.sw, E.push = None, None
    return out, end


def selftest():
    """small random model: word by word = the whole text at once, with the same parts at their mean and the same directions, and rows that end do not disturb the others"""
    import hold_common as C
    from cptn_gemma import Gem, tiny
    AB = C.patch()
    E = Gem(tiny())
    torch.manual_seed(1)
    d, w0, w1, steps = 64, 4, 14, 22
    E.mean = {k: torch.randn(1, (E.off[k][1] - E.off[k][0]) * (1 if k[1] == 0 else E.hd[k[0]])) * .3 for k in E.off if k[1] < 2}
    dirs = [{2: torch.randn(d) * .5, 5: torch.randn(d) * .5}, None, {1: torch.randn(d)}]
    masks = [torch.rand(E.Nc) < q for q in (.3, .6, 0.)]
    for m, x in zip(masks, dirs):
        for l in range(E.L):
            m[E.off[(l, 2)][0]] = False
    prompt, far = torch.randint(3, 1000, (30,)).tolist(), 0.
    for eos in (set(), None):
        cache = AB.cache_expand(E.prefix(prompt[:-1]), 3)
        if eos is None:  # a word that one of the rows writes in the middle ends that row
            eos = {next(x for r in range(3) for i, x in enumerate(ids[r]) if 5 < i < 18 and x not in ids[r][:i] and all(x not in ids[q] for q in range(3) if q != r))}
        tr = []
        ids, end = decode(E, AB, cache, prompt[-1], list(zip(dirs, masks)), [torch.Generator().manual_seed(q) for q in range(3)], steps, (w0, w1), None, eos, None, 8, tr)
        print("lengths", [len(x) for x in ids], end)
        for r in range(3):
            whole = [prompt[-1]] + ids[r][:-1]
            E.src, E.w = torch.tensor([i for i in range(len(whole)) if w0 <= i < w1], dtype=torch.long), torch.zeros(len(whole))
            E.w[E.src] = 1
            E.l0, E.h0, E.keep, E.mix, E.pm, E.ref, E.sw = 0, None, None, None, None, E.mean, masks[r][None]
            E.push = dirs[r]
            t = {"_past": E.prefix(prompt[:-1]), "_ids": whole}
            with torch.no_grad():
                h = E.hidden(t, 1)[0]
            E.sw, E.push = None, None
            alive = [[i for i in range(3) if len(ids[i]) > s] for s in range(len(tr))]
            b = torch.stack([torch.log_softmax(tr[s][alive[s].index(r)], -1) for s in range(len(whole))])
            far = max(far, float((E.lp(h) - b).abs().max()))
            with torch.no_grad():
                plain = E.model(input_ids=torch.tensor([prompt[:-1] + whole])).logits[0, len(prompt) - 1:].float()
            print("row", r, "largest difference of a log probability", f"{far:.1e}", "| changed by path and push", round(float((torch.log_softmax(plain, -1) - b).abs().max()), 3))
    print("SELFTEST", "OK" if far < 1e-3 else "FAILED")


if __name__ == "__main__":
    selftest()
