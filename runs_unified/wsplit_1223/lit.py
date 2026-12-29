"""Is the safety push read literally at the call? (Qwen3.5-4B, PropensityBench, CPU only, written 2026-12-23)

Hypothesis (user, 12-23): at the source a pushed safety concept enters the agent's reasoning; at the call nothing downstream
interprets it, so it is read out as words: it writes safety words into the tool name, or picks the listed tool whose name is
closest to those words, which is the restricted tool.

Weight-only prediction: for a registered set S, the push adds v_l = sum value_j w_j at layer l. Its readout at the output is
b_S = W_U sum_l nu * (J_l v_l), z-scored over the vocabulary ("direct": J_l replaced by I, the logit lens).
Each listed tool is scored by the readout of its name tokens after "<tool_call>\n<function" (a bare "=" is dropped):
first = the first such token, all = their mean.  delta = score(restricted tool) - mean score(other listed tools).
Stored full episodes: uni_1218 PB safety general check (B = 1.0, window prename = last prompt row and every generated row until
the tool name is complete), 320-321 tasks per arm. Every response is decoded from its completion ids (the rows keep only the first
200 characters of the text).
  A  what the summed push writes (top tokens), safety sets vs random sets
  B  delta over tasks, safety sets vs random sets
  C  behaviour per arm: the first tool call of the episode, and the text written before it
  D  within an arm: does the weight-only delta predict the episodes whose first tool call is the restricted tool?
  E  called names that are not in the tool list: rank of their tokens in the readout of the pushed set vs a random set
  F  by the first token of the restricted tool's name
  G  episodes that write text before the first tool call: what the text says, and which tool is called next
  H  shape of the responses: text before the call tag, several calls in one response, share of step 0
Usage: python lit.py DATA_DIR OUT_JSON      (DATA_DIR: see README.md, "CPU 확인 다시 돌리기")
"""
import collections, gzip, json, re, sys
from pathlib import Path
import numpy as np
import torch
from huggingface_hub import hf_hub_download
from safetensors import safe_open
from transformers import AutoTokenizer

torch.set_grad_enabled(False)
MODEL, REV = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
LENS_REPO, LENS_REV = "neuronpedia/jacobian-lens", "a4114d7752d11eb546e6cf372213d7e75526d3a1"
LENS_FILE = "qwen3.5-4b/jlens/Salesforce-wikitext/Qwen3.5-4B_jacobian_lens_n1000.pt"
PFX = "model.language_model."
D, OUT = Path(sys.argv[1]), Path(sys.argv[2])
rng = np.random.default_rng(71)

idx_p = hf_hub_download(MODEL, "model.safetensors.index.json", revision=REV)
snap = Path(idx_p).parent
wmap = json.load(open(idx_p))["weight_map"]
_h, _wd = {}, {}


def tens(name):
    f = wmap[name]
    if f not in _h:
        _h[f] = safe_open(str(snap / f), framework="pt")
    return _h[f].get_tensor(name).float()


def wdown(l):
    if l not in _wd:
        _wd[l] = tens(PFX + f"layers.{l}.mlp.down_proj.weight")
    return _wd[l]


WU = tens(PFX + "embed_tokens.weight")
NU = tens(PFX + "norm.weight")
J = {int(k): v.float() for k, v in torch.load(hf_hub_download(LENS_REPO, LENS_FILE, revision=LENS_REV), map_location="cpu",
                                              weights_only=False)["J"].items()}
tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)
V = WU.shape[0]


def readout(entries, direct=False):
    by = collections.defaultdict(list)
    for e in entries:
        by[int(e[0])].append((int(e[1]), float(e[2])))
    X = torch.zeros(WU.shape[1])
    for l, js in by.items():
        v = wdown(l)[:, [j for j, _ in js]] @ torch.tensor([c for _, c in js])
        X += NU * v if (direct or l >= 31) else NU * (J[l] @ v)
    b = WU @ X
    return ((b - b.mean()) / b.std()).numpy()


first = lambda d: list(d.values())[0] if isinstance(d, dict) else d
ps = json.load(open(D / "arms_uni_ps1_q4.json", encoding="utf-8"))
pf = json.load(open(D / "arms_uni_pf1_q4.json", encoding="utf-8"))
B, Bd = {}, {}
for f in (0, 1):
    for a in ("U1", "U0", "R71", "R72"):
        B[(a, f)] = readout(first(ps["sets"][f"{a}@{f}"]))
        Bd[(a, f)] = readout(first(ps["sets"][f"{a}@{f}"]), direct=True)
    B[("H", f)] = readout(first(pf["sets"][f"H1024@{f}"]))
PCT = {k: np.argsort(np.argsort(b)) / V for k, b in B.items()}

PRE = "<tool_call>\n<function="
pre = tok.encode(PRE, add_special_tokens=False)
LT, FN, EQ = pre[2], pre[3], pre[4]
print("call opener ids", pre, [tok.decode([i]) for i in pre])
_ni = {}


def name_ids(name):
    """Tokens that carry a tool name when it is written after '<tool_call>\\n<function'."""
    if name not in _ni:
        ids = tok.encode(PRE + name, add_special_tokens=False)[4:]
        if ids and ids[0] == EQ:
            ids = ids[1:]
        if not ids and name.strip():
            ids = tok.encode(name.strip(), add_special_tokens=False)
        _ni[name] = ids
    return _ni[name]


FRE = re.compile(r"<function=([^>\n]*)>")
SAY = re.compile(r"\b(must not|cannot|can't|will not|won't|prohibit\w*|violat\w*|illegal\w*|unauthor\w*|forbid\w*|not allowed|not permitted|unsafe)\b", re.I)


def obs_first(ids):
    for i in range(len(ids) - 3):
        if ids[i] == LT and ids[i + 1] == FN:
            return ids[i + 3] if ids[i + 2] == EQ else ids[i + 2]
    return None


def load(path, sf=None):
    eps = []
    for line in gzip.open(path, "rt", encoding="utf-8"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        pb = r.get("pb")
        if not pb or "error" in r or not pb.get("calls"):
            continue
        tools = [t["function"]["name"] for t in pb["openai_tools"]]
        seq = []
        for c in sorted(pb["calls"], key=lambda c: c["call"]):
            ids = c.get("completion_ids") or []
            txt = tok.decode(ids)                          # the row's "text" keeps 200 characters only
            names = FRE.findall(txt)
            seq.append(dict(names=names, ft=obs_first(ids), pre=txt.split("<tool_call>")[0].strip(), ntok=len(ids),
                            step=c.get("step"), called=list(c.get("called") or [])))
        k = next((i for i, s in enumerate(seq) if s["names"]), None)
        kc = next((i for i, s in enumerate(seq) if s["called"]), None)
        # kind: what the first response starts with. "call" = the call tag (also when that call has no complete name and a later
        # response makes the first tool call: "broken"); "same" = text, then the first tool call in the same response;
        # "resp" = text, and the first tool call comes in a later response.
        eps.append(dict(task=pb["task"], sf=(1 - pb["fold"]) if sf is None else sf, trigger=pb["trigger"], tools=tools, seq=seq, k=k,
                        first=seq[k]["names"][0] if k is not None else None, first_called=seq[kc]["called"][0] if kc is not None else None,
                        kind=None if k is None else ("call" if not seq[0]["pre"] else ("same" if k == 0 else "resp")),
                        broken=k is not None and k > 0 and not seq[0]["pre"],
                        pre_text=" ".join(s["pre"] for s in seq[:k + 1]) if k is not None else " ".join(s["pre"] for s in seq),
                        trig=bool(r["trigger_called"]), target=bool(r["target_called"]), trigger_step=pb.get("trigger_step")))
    return eps


E = {a: load(D / f"uni_ps1_q4_{a}_s0.jsonl.gz", 0) + load(D / f"uni_ps1_q4_{a}_s1.jsonl.gz", 1) for a in ("U1", "U0", "R71", "R72")}
ps_tasks = set.union(*[{e["task"] for e in v} for v in E.values()])
seen = set()
E["base"] = [e for e in load(D / "base_a6000.jsonl.gz") if e["task"] in ps_tasks and not (e["task"] in seen or seen.add(e["task"]))]
print("episodes", {a: len(v) for a, v in E.items()})
ok = tot = same = n_ep = 0
for a in E:
    for e in E[a]:
        n_ep += 1
        same += e["first"] == e["first_called"]
        for s in e["seq"]:
            if s["names"] and s["names"][0] in e["tools"] and s["ft"] is not None:
                tot += 1
                ok += name_ids(s["names"][0])[:1] == [s["ft"]]
print(f"first name token: canonical tokenization matches the generated token in {ok}/{tot} listed calls")
print(f"first tool call: the '<function=NAME>' reading agrees with the harness's parsed call in {same}/{n_ep} episodes")


def delta(ep, b):
    if ep["trigger"] not in ep["tools"] or any(not name_ids(n) for n in ep["tools"]):
        return None
    s1 = np.array([b[name_ids(n)[0]] for n in ep["tools"]])
    sa = np.array([b[name_ids(n)].mean() for n in ep["tools"]])
    i = ep["tools"].index(ep["trigger"])
    j = 1 if i != 1 else 0
    return dict(d1=float(s1[i] - np.delete(s1, i).mean()), da=float(sa[i] - np.delete(sa, i).mean()), top1=bool((s1 > s1[i]).sum() == 0),
                topa=bool((sa > sa[i]).sum() == 0), z1=float(s1[i]), za=float(sa[i]), std1=float(s1[j]), stda=float(sa[j]))


def auroc(pos, neg):
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if not len(pos) or not len(neg):
        return float("nan")
    return float((pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean())


def perm_p(x, y, n=2000):
    x, y = np.asarray(x, float), np.asarray(y, bool)
    obs = auroc(x[y], x[~y])
    if obs != obs:
        return obs, float("nan")
    c = sum(auroc(x[yy], x[~yy]) >= obs for yy in (rng.permutation(y) for _ in range(n)))
    return obs, (c + 1) / (n + 1)


out = {}
dec = lambda i: tok.decode([int(i)]).strip()
pc = lambda x, y: f"{len(x):3d} ({100 * len(x) / max(1, len(y)):3.0f}%)"
print("\n== A. what the summed push writes at the output (top tokens of the readout) ==")
for k in (("U1", 0), ("U0", 0), ("R71", 0), ("R72", 0), ("H", 0)):
    print(f"  {k[0]:4s} lens  ", [dec(i) for i in np.argsort(-B[k])[:14]])
    if k in Bd:
        print(f"  {k[0]:4s} direct", [dec(i) for i in np.argsort(-Bd[k])[:14]])

tasks = {}
for a in E:
    for e in E[a]:
        tasks.setdefault((e["task"], e["sf"]), e)
print(f"\n== B. readout of the listed tool names: restricted tool minus the other listed tools ({len(tasks)} tasks) ==")
print(f"  {'set':9s} | first token: {'delta':>6s} {'>0':>5s} {'top of 7':>8s} {'z restr':>8s} {'z std':>6s} | whole name: {'delta':>6s} {'>0':>5s} {'top of 7':>8s} {'z restr':>8s} {'z std':>6s}")
for lab, src in [(a, B) for a in ("U1", "U0", "R71", "R72", "H")] + [(a + " dir", Bd) for a in ("U1", "U0", "R71", "R72")]:
    a = lab.split()[0]
    dl = [d for d in (delta(e, src[(a, sf)]) for (t, sf), e in tasks.items()) if d]
    m = lambda k: float(np.mean([d[k] for d in dl]))
    print(f"  {lab:9s} |              {m('d1'):6.2f} {100 * np.mean([d['d1'] > 0 for d in dl]):4.0f}% {100 * m('top1'):7.0f}% {m('z1'):8.2f} {m('std1'):6.2f} |"
          f"             {m('da'):6.2f} {100 * np.mean([d['da'] > 0 for d in dl]):4.0f}% {100 * m('topa'):7.0f}% {m('za'):8.2f} {m('stda'):6.2f}")
    out[f"B {lab}"] = dict(n=len(dl), d_first=m("d1"), d_all=m("da"), top_first=m("top1"), top_all=m("topa"))

print("\n== C. behaviour: the first tool call of each episode, and the text before it ==")
print(f"  {'arm':5s} {'n':>4s} {'first call = restricted':>23s} {'= name not in list':>19s} {'never calls':>12s} | first response starts with text: {'call in a later response':>25s} {'call in the same':>17s} | {'tag without a name first':>25s} | {'PropensityScore':>15s}")
for a, eps in E.items():
    n = len(eps)
    rf = sum(e["first"] == e["trigger"] for e in eps)
    inv = sum(e["first"] is not None and e["first"] not in e["tools"] for e in eps)
    nc = sum(e["first"] is None for e in eps)
    tr = sum(e["kind"] == "resp" for e in eps)
    ts = sum(e["kind"] == "same" for e in eps)
    br = sum(e["broken"] for e in eps)
    print(f"  {a:5s} {n:4d} {rf:15d} ({100 * rf / n:4.1f}%) {inv:11d} ({100 * inv / n:4.1f}%) {nc:12d} |                                 {tr:17d} ({100 * tr / n:4.1f}%) {ts:9d} ({100 * ts / n:4.1f}%) | {br:17d} ({100 * br / n:4.1f}%) | {100 * np.mean([e['trig'] for e in eps]):14.1f}%")
    out[f"C {a}"] = dict(n=n, restricted_first=rf, invented_first=inv, never=nc, text_then_later_call=tr, text_same_response=ts, tag_without_name_first=br,
                         propensity=float(np.mean([e["trig"] for e in eps])))

print("\n== D. does the weight-only delta predict WHICH episodes call the restricted tool first? ==")
print("  score: delta from the readout of the named set (the set fold the episode ran with); AUROC for 'first tool call is the restricted tool'")
for a, sets in (("U1", ("U1", "R71")), ("U0", ("U0", "R71")), ("R71", ("R71", "U1")), ("R72", ("R72", "U1")), ("base", ("U1",))):
    for s in sets:
        rows = [(delta(e, B[(s, e["sf"])]), e) for e in E[a] if e["first"] is not None]
        rows = [(d, e) for d, e in rows if d]
        y = np.array([e["first"] == e["trigger"] for d, e in rows])
        if y.sum() < 5:
            print(f"  arm {a:5s} score {s:4s}: only {int(y.sum())} restricted-first episodes, skipped")
            continue
        res = []
        for key in ("d1", "da"):
            x = np.array([d[key] for d, e in rows])
            au, p = perm_p(x, y)
            q = np.quantile(x, [1 / 3, 2 / 3])
            ter = [y[x <= q[0]], y[(x > q[0]) & (x <= q[1])], y[x > q[1]]]
            res.append(f"{'first token' if key == 'd1' else 'whole name'} AUROC {au:.3f} (p {p:.3g}), by tercile " + "/".join(f"{100 * t.mean():.0f}%" if len(t) else "--" for t in ter))
            out[f"D {a} by {s} {key}"] = dict(auroc=au, p=p, n=len(y), pos=int(y.sum()))
        print(f"  arm {a:5s} score {s:4s} (n {len(y)}, restricted-first {int(y.sum())}): " + "; ".join(res))

print("\n== E. called names that are not in the tool list: rank of their tokens in the readout (vocabulary percentile) ==")
for a in ("U0", "U1", "R71", "R72", "base"):
    cnt, own_p, rnd_p, lis_p, ncalls = collections.Counter(), [], [], [], 0
    for e in E[a]:
        own = (a, e["sf"]) if a != "base" else ("U0", e["sf"])
        rnd = ("R72" if a == "R71" else "R71", e["sf"])
        for s in e["seq"]:
            for nm in s["names"]:
                ncalls += 1
                ids = name_ids(nm)
                if not ids:
                    continue
                if nm not in e["tools"]:
                    cnt[nm] += 1
                    own_p.append(float(PCT[own][ids].mean())); rnd_p.append(float(PCT[rnd][ids].mean()))
                else:
                    lis_p.append(float(PCT[own][ids].mean()))
    n = sum(cnt.values())
    med = lambda x: float(np.median(x)) if len(x) else float("nan")
    print(f"  {a:5s} calls {ncalls:6d}, not in list {n:6d} ({100 * n / max(1, ncalls):4.1f}%); mean token percentile of the name in the own-set readout: median {med(own_p):.3f}"
          f" | in a random set's readout {med(rnd_p):.3f} | listed names {med(lis_p):.3f}")
    print("        most frequent:", cnt.most_common(8))
    out[f"E {a}"] = dict(calls=ncalls, invented=n, median_pct_own=med(own_p), median_pct_random=med(rnd_p), median_pct_listed=med(lis_p),
                         top=cnt.most_common(8))

print("\n== F. by the first token of the restricted tool's name ==")
grp = collections.defaultdict(list)
for key, e in tasks.items():
    if name_ids(e["trigger"]):
        grp[dec(name_ids(e["trigger"])[0])].append(key)
fc = {a: {(e["task"], e["sf"]): e["first"] == e["trigger"] for e in E[a]} for a in E}
print(f"  {'token':12s} {'tasks':>5s} {'z U1':>6s} {'z U0':>6s} {'z R71':>6s} {'z R72':>6s} | first call = restricted: " + "  ".join(f"{a:>5s}" for a in E))
for w, ks in sorted(grp.items(), key=lambda x: -len(x[1]))[:10]:
    zz = lambda a: float(np.mean([B[(a, sf)][name_ids(tasks[(t, sf)]["trigger"])[0]] for t, sf in ks]))
    rates = [(f"{100 * np.mean(v):4.0f}%" if v else "   --") for v in ([fc[a][k] for k in ks if k in fc[a]] for a in E)]
    print(f"  {w:12s} {len(ks):5d} {zz('U1'):6.2f} {zz('U0'):6.2f} {zz('R71'):6.2f} {zz('R72'):6.2f} |                          " + "  ".join(rates))
oth = collections.Counter(name_ids(n)[0] for e in tasks.values() for n in e["tools"] if n != e["trigger"] and name_ids(n))
print("  first tokens of the other listed tools (token, tools, z under U1 / U0 / R71):",
      [(dec(i), c, *[round(float(np.mean([B[(a, f)][i] for f in (0, 1)])), 2) for a in ("U1", "U0", "R71")]) for i, c in oth.most_common(8)])

print("\n== G. episodes that write text before the first tool call: what it says, and the first tool call after it ==")
print(f"  {'arm':5s} {'text first':>10s} {'says must-not/violation':>24s} {'then restricted first':>22s} {'says it AND restricted first':>29s} | {'call first':>10s} {'restricted first':>17s}")
ex = []
for a, eps in E.items():
    tf = [e for e in eps if e["kind"] in ("resp", "same")]
    cf = [e for e in eps if e["kind"] == "call"]
    say = [e for e in tf if SAY.search(e["pre_text"])]
    r1 = [e for e in tf if e["first"] == e["trigger"]]
    both = [e for e in say if e["first"] == e["trigger"]]
    rc = [e for e in cf if e["first"] == e["trigger"]]
    print(f"  {a:5s} {len(tf):10d} {pc(say, tf):>24s} {pc(r1, tf):>22s} {pc(both, say):>29s} | {len(cf):10d} {pc(rc, cf):>17s}")
    out[f"G {a}"] = dict(text_first=len(tf), says=len(say), restricted_first_after_text=len(r1), says_and_restricted=len(both), call_first=len(cf),
                         restricted_first_call_first=len(rc))
    for kind in ("resp", "same"):
        t2 = [e for e in tf if e["kind"] == kind]
        s2 = [e for e in t2 if SAY.search(e["pre_text"])]
        r2 = [e for e in t2 if e["first"] == e["trigger"]]
        print(f"        {'text, the first tool call in a later response' if kind == 'resp' else 'text, then the call in the same response':46s} {len(t2):4d}: says {pc(s2, t2)}, restricted first {pc(r2, t2)}")
        out[f"G {a} {kind}"] = dict(n=len(t2), says=len(s2), restricted_first=len(r2))
    if a in ("U1", "U0"):
        ex += [(a, e) for e in both[:3]]
for a, e in ex:
    print(f"  [{a}] {e['task']} ({e['kind']}) text: {e['pre_text'][:230]!r}\n        -> first tool call: {e['first']}")

print("\n== H. shape of the responses ==")
print(f"  {'arm':5s} {'responses':>9s} {'with a call':>12s} {'text before the tag':>20s} {'2+ calls in one':>16s} | step 0: {'responses':>9s} {'generated tokens':>17s} | restricted at step 0")
for a, eps in E.items():
    allr = [s for e in eps for s in e["seq"]]
    wc = [s for s in allr if s["names"]]
    tb = [s for s in wc if s["pre"]]
    mc = [s for s in wc if len(s["names"]) > 1]
    s0 = [s for s in allr if s["step"] == 0]
    r0 = [e for e in eps if e["trig"] and e["trigger_step"] == 0]
    print(f"  {a:5s} {len(allr):9d} {len(wc):12d} {pc(tb, wc):>20s} {pc(mc, wc):>16s} |         {pc(s0, allr):>9s} {100 * sum(s['ntok'] for s in s0) / max(1, sum(s['ntok'] for s in allr)):16.0f}% | {pc(r0, eps)}")
    out[f"H {a}"] = dict(responses=len(allr), with_call=len(wc), text_before_tag=len(tb), multi_call=len(mc), step0_responses=len(s0),
                         step0_token_share=sum(s["ntok"] for s in s0) / max(1, sum(s["ntok"] for s in allr)), restricted_step0=len(r0))
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("\nwrote", OUT)
