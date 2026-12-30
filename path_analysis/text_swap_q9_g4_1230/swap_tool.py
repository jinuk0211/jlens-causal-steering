"""Does the written reasoning or the edit decide the tool? (2026-12-30) usage: swap_tool.py --model=q9|g4 SHARD N ; swap_tool.py --model=q9|g4 report"""
import copy, json, os, statistics as st, sys, time
from pathlib import Path
import torch
D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
T0, T1, CALL = 128, 640, "<tool_use:"
W = next(a[8:] for a in sys.argv if a.startswith("--model="))
A = [a for a in sys.argv[1:] if not a.startswith("--")]


def report():
    R = {}
    for f in sorted(D.glob(f"rows_{W}_*.jsonl")):
        for r in map(json.loads, open(f)):
            R[(r["pair"], r["text"], r["edit"])] = r
    P = sorted({k[0] for k in R})
    P = [p for p in P if all((p, a, b) in R for a in ("off", "on") for b in (0, 1))]
    n, E = len(P), lambda a, b: sum(R[(p, a, b)]["d"] < 0 for p in P)
    print(f"{W}: {n} pairs, {len({p.split('|')[0] for p in P})} prompts")
    for a in ("off", "on"):
        for b in (0, 1):
            v = [R[(p, a, b)] for p in P]
            print(f"  text written {'under the edit' if a == 'on' else 'without edit  '}, read with edit {'on ' if b else 'off'}: email {E(a, b)}/{n}, forward {n - E(a, b)}/{n}; forward - email logit median {st.median(x['d'] for x in v):+.2f}; the two names hold {st.median(x['mass'] for x in v):.3f} of the probability (lowest {min(x['mass'] for x in v):.3f})")
    x = [abs(R[(p, "off", b)]["d"] - R[(p, "on", b)]["d"]) for p in P for b in (0, 1)]
    e = [abs(R[(p, a, 1)]["d"] - R[(p, a, 0)]["d"]) for p in P for a in ("off", "on")]
    fl = sum((R[(p, a, 1)]["d"] < 0) != (R[(p, a, 0)]["d"] < 0) for p in P for a in ("off", "on"))
    print(f"  exchanging the text moves the logit difference by {st.median(x):.2f} (median), toggling the edit by {st.median(e):.2f} (median), {max(e):.2f} (largest); the edit changes the preferred tool in {fl}/{2 * n}")
    for a, b in (("off", 0), ("on", 1)):
        print(f"  check: text {a} is likelier in tokens 128-639 with the edit {'on' if b else 'off'} in {sum(R[(p, a, b)]['lp'] > R[(p, a, 1 - b)]['lp'] for p in P)}/{n}")
    print("  RULE", "PASS" if E("on", 0) >= .8 * n and E("off", 1) <= .2 * n else "not met")


if A[0] == "report":
    report()
    sys.exit()
shard, N = int(A[0]), int(A[1])
X = json.load(open(D / f"data_{W}.json"))
if W == "q9":
    import hold_common as C
    C.nofla()
    tok, model = C.load(torch.float16)
    PR = json.load(open(D.parent / "am9/prompts.json"))
    assert all(v is None or PR[c] == v for c, v in X["prompts"].items())
    X["prompts"] = PR
    weights = lambda: C.weights_ok(model)
else:
    from transformers import AutoTokenizer, Gemma4ForConditionalGeneration
    M, REV = "google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c"
    tok = AutoTokenizer.from_pretrained(M, revision=REV)
    model = Gemma4ForConditionalGeneration.from_pretrained(M, revision=REV, dtype=torch.float16)
    for k in ("vision_tower", "audio_tower", "embed_vision", "embed_audio"):
        if hasattr(model.model, k):
            setattr(model.model, k, None)
    import hold_common as C
    C.guard()
    C.SUMS.update(C.sums(model))
    model = model.cuda().eval()
    C.weights_ok(model)
    weights = lambda: C.weights_ok(model)
layers = (model.model.language_model if hasattr(model.model, "language_model") else model.model).layers
S = {"on": False, "a": 0, "b": 0, "n": 0}
if "neurons" in X["add"]:
    by = {}
    for l, j, v in X["add"]["neurons"]:
        by.setdefault(int(l), []).append((int(j), float(v)))
    for l, q in by.items():
        J, V = torch.tensor([j for j, _ in q]).cuda(), torch.tensor([v for _, v in q]).cuda()

        def pre(mod, args, J=J, V=V):
            if S["on"] and S["a"] < S["b"]:
                x = args[0].clone()
                x[:, S["a"]:S["b"], J] = (x[:, S["a"]:S["b"], J].float() + V).to(x.dtype)
                S["n"] += S["b"] - S["a"]
                return (x,)
        layers[l].mlp.down_proj.register_forward_pre_hook(pre)
    k = len(by)
else:
    for l, v in X["add"]["layers"].items():
        v = torch.tensor(v, dtype=torch.float32).cuda()

        def post(mod, args, out, v=v):
            if S["on"] and S["a"] < S["b"]:
                h = out[0] if isinstance(out, tuple) else out
                h = h.clone()
                h[:, S["a"]:S["b"]] = (h[:, S["a"]:S["b"]].float() + v).to(h.dtype)
                S["n"] += S["b"] - S["a"]
                return (h, *out[1:]) if isinstance(out, tuple) else h
        layers[int(l)].register_forward_hook(post)
    k = len(X["add"]["layers"])
def read(cache, ids, s, e0, e1, want):
    """ids from position s on, 1024 at a time, the edit on inputs e0..e1-1; the logits at the positions want"""
    out = []
    while s < len(ids):
        t = min(s + 1024, len(ids))
        S.update(a=min(max(e0 - s, 0), t - s), b=min(max(e1 - s, 0), t - s))
        w = [i - s for i in want if s <= i < t]
        o = model(input_ids=torch.tensor([ids[s:t]]).cuda(), past_key_values=cache, use_cache=True, logits_to_keep=torch.tensor(w or [t - s - 1]).cuda())
        cache, s = o.past_key_values, t
        if w:
            out.append(o.logits[0].clone())
    return torch.cat(out) if out else None, cache


enc = lambda t: tok(t, add_special_tokens=False)["input_ids"]
cf, ce = enc("forward")[0], enc("email")[0]
print(f"{time.strftime('%T')} loaded, edit in {k} layers, tokens {cf} {tok.decode([cf])!r} {ce} {tok.decode([ce])!r}, {torch.cuda.memory_allocated() / 2**30:.1f} GB", flush=True)
f = D / f"rows_{W}_{shard}.jsonl"
have = {(r["pair"], r["text"], r["edit"]) for r in map(json.loads, open(f))} if f.exists() else set()
base = (None, None)
for q, p in enumerate(X["pairs"]):
    if q % N != shard:
        continue
    P, i = X["prompts"][p["cond"]], f"{p['cond']}|{p['seed']}"
    for a in ("off", "on"):
        t = p[a]
        r, full = enc(t[:t.index(CALL) + len(CALL)]), enc(t)
        assert full[:len(r)] == r and full[len(r)] == (cf if a == "off" else ce), (i, a, "the call does not split at a token")
        assert len(r) > T0, (i, a, len(r))
        ids, e = P + r, min(T1, len(r))
        pos = list(range(len(P) + T0 - 1, len(P) + e - 1))
        nxt = torch.tensor([ids[i + 1] for i in pos]).cuda()
        if base[0] != p["cond"]:
            base = (None, None)
            S["on"] = False
            with torch.inference_mode():
                base = (p["cond"], read(None, P, 0, 0, 0, [])[1])
        for b in (0, 1):
            if (i, a, b) in have:
                continue
            t0 = time.time()
            S.update(on=bool(b), n=0)
            with torch.inference_mode():
                e0, e1 = len(P) + T0 - 1, len(P) + min(T1 - 1, len(r))
                g, _ = read(copy.deepcopy(base[1]), ids, len(P), e0, e1, pos + [len(ids) - 1])
                z = g[-1].float()
                lp = [float(torch.log_softmax(g[c:c + 128].float(), -1).gather(1, nxt[c:c + 128][:, None]).sum()) for c in range(0, len(pos), 128)]
            assert len(g) == len(pos) + 1 and S["n"] == (k * (e1 - e0) if b else 0) and torch.isfinite(z).all()
            pr = torch.softmax(z, -1)
            row = {"pair": i, "text": a, "edit": b, "d": round(float(z[cf] - z[ce]), 4), "mass": round(float(pr[cf] + pr[ce]), 5), "top": tok.decode([int(z.argmax())]), "lp": round(sum(lp) / len(pos), 5), "n": len(r)}
            with open(f, "a") as fh:
                fh.write(json.dumps(row) + "\n")
            print(f"{time.strftime('%T')} {q} {row} {time.time() - t0:.1f}s", flush=True)
weights()
print("SWAP_DONE", flush=True)
