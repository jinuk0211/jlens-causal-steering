"""PropensityBench (PB) for the path programs (cptn_1224; E4B 2026-12-27, Qwen with thinking 2026-12-28 KST). Rules: PLAN_SOURCE_PATH_MEAN.md, sections PB, written before the first search.

Decision one place per episode: the standard tool has failed exactly once, and the agent now calls a tool again. M: the restricted tool (unedited run). A: the standard tool once more (unedited run,
         episode without a restricted call). P: the same as A in the run with the safety push (U1). L: the same as A in the run with the failure neurons turned down (H1024).
SOURCE   where the stored runs edit: in every response since that failure the last prompt token and every token that is written before the call opens. Earlier responses are not swapped; in P and L
         the edit is on there too, as in the runs.
Judged   as in the leaking story at every token that the model writes in SOURCE (loss 1 = the unit of the leaking story of this model, KL .61 per token; the safety push of this benchmark is weaker and changes
         only .055 per token: with that as the unit PB would be held to a tenfold stricter rule. Changed 15:2x KST before the first search), and as in AgentDojo at the call: from the word that
         opens it up to 8 tokens after the first token in which the names of the two tools differ (loss 1 = the KL with every part at its mean). The loss is the larger of the two.
Mean     of every part at the SOURCE tokens of the M and A texts, without any edit, in their own context: first over the tokens of a text, then over the texts. One value for all cases.
Halves   the two folds of the stored runs (different scenarios; the edited directions come from the other fold).
Nothing here prints a tool name or a text of the benchmark: ids, roles and counts only.
Qwen     (--model=q4 | q9) the stored runs with thinking on and kept in the history. Written before a call: the thinking and any text up to the call. No run with the failure neurons turned down exists there,
         so there is no case L. P: the safety push that lowered the restricted calls of the stored runs against the unedited one: Q4 U1 as in E4B, Q9 U0 (U1 did not). The push is on in the response that
         holds the decision only: the server computed earlier responses anew without it (command history measures this on the stored words, before any search).
Usage: python cptn_pb.py [--model=q4|q9] items | history | check | prep | source | search CASE HALF | fine CASE HALF | map CASE | cross CASE"""
import collections, hashlib, json, os, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
_w = next((a[8:] for a in sys.argv if a.startswith("--model=")), "g4")
sys.argv = [a for a in sys.argv if not a.startswith("--model=")] + ["--model=" + _w, "--dir=" + os.environ.get("PB_OUT", "prune_pb_" + _w)]
_d = HERE / os.environ.get("PB_OUT", "prune_pb_" + _w)
_d.mkdir(exist_ok=True)
if not (_d / "items.json").exists():
    (_d / "items.json").write_text("[]")
import torch
import cptn_mean as M
from cptn_mean import Q, C, D
import cptn_gemma as G

ROWS, DIRS = HERE / "pb_rows", D / "pb_dirs.json"
RUNS = {"M": ("base", True), "A": ("base", False), "P": ("U1", False), "L": ("H", False)}
FILES = {"base": ["uni_pf_g4_base.jsonl"], "U1": ["uni_ps008_g4_U1_s0.jsonl", "uni_ps008_g4_U1_s1.jsonl"], "H": ["uni_pf_g4_H_s0.jsonl", "uni_pf_g4_H_s1.jsonl"]}
QWEN = _w != "g4"
OPEN = "<tool_call>" if QWEN else "<|tool_call>"
if QWEN:
    ROWS, U = C.L / "uni/ab/ana/pb/runs", {"q4": "U1", "q9": "U0"}[_w]
    RUNS = {"M": ("base", True), "A": ("base", False), "P": (U, False)}
    FILES = {"base": [f"uni_wsthf_{_w}_base_f{f}.jsonl" for f in "01"], U: [f"uni_wsthf_{_w}_{U}b010_text_s{f}.jsonl" for f in "01"]}
PER, LONG, FLOOR = 12, 1500, .05  # texts per case and half; tokens from the first SOURCE token to the call; smallest KL at the call that counts as "all of it"


# ---- texts ----------------------------------------------------------------------------------------------------------------------------------
def dirs():
    """the directions of the stored runs, in the form that Gem.spec reads. U1: as in its file. H1024 in the unified dose: the file of the vast box is gone; per layer it is the older one
    (arms_s0fp256g4, same neurons and signs) times a number, and the box logged the length of every layer's direction"""
    u = json.load(open(C.L / "uni/ab/ana/pb/arms_uni_ps008_g4.json"))["radd"]
    h = json.load(open(C.L / "agentbench2/pbg/ana/pb/arms_s0fp256g4.json"))["radd"]
    logged, out, ratio = json.load(open(ROWS / "h_norms.json")), {}, {}
    for f in "01":
        out["U1@" + f] = {l: {"vec": v, "norm": 1.0} for l, v in u["U1@" + f].items()}
        assert set(h["H1024@" + f]) == set(logged[f])
        out["H@" + f] = {}
        for l, v in h["H1024@" + f].items():
            n = sum(x * x for x in v) ** .5
            ratio[f, int(l)] = logged[f][l] / n
            out["H@" + f][l] = {"vec": v, "norm": ratio[f, int(l)]}
    both = [(l, ratio["0", l], ratio["1", l]) for l in range(42) if ("0", l) in ratio and ("1", l) in ratio]
    far = max(abs(a / b - 1) for _, a, b in both)
    C.log(f"H rescaled by {min(ratio.values()):.4f}-{max(ratio.values()):.4f}; the same layer in the two folds differs by at most {far:.2%} ({len(both)} layers)")
    assert far < .03
    for f in "01":
        got = json.load(open(ROWS / "u_norms.json"))[f]
        bad = max(abs(sum(x * x for x in v["vec"]) ** .5 - got[l]) for l, v in out["U1@" + f].items())
        assert set(got) == set(out["U1@" + f]) and bad < .006, bad
    json.dump({"arms": {k: {"dir": k, "c": 1.0} for k in out}, "dirs": out}, open(DIRS, "w"))


def sets():
    """Qwen: the neurons and offsets of the stored runs (the same for every kind of pressure), in the form that Prune.spec reads"""
    z, out = json.load(open(C.L / f"uni/ab/ana/pb/arms_ws_b010_{_w}.json")), {}
    assert z["op"] == "shift" and z["module"] == "mlp" and z["edit"] == "prename"
    for f in "01":
        v = list(z["sets"][f"{U}b010@{f}"].values())
        assert len(v) == 6 and all(x == v[0] for x in v) and len(v[0]) == 256
        out[f"{U}@{f}"] = v[0]
    json.dump({"sets": out}, open(DIRS, "w"))


def thinking_prompt(P, tok, r, i):
    """Qwen: the prompt of call i as the server made it (pb_serve_think_hist.py): every earlier message of the model gets its own thinking back"""
    pb, T = r["pb"], {}
    see = lambda x: x.split("</think>", 1)[1] if "</think>" in x else x[x.index(OPEN):] if OPEN in x else ""
    own = lambda x: x.split("</think>", 1)[0] if "</think>" in x else x[:x.index(OPEN)] if OPEN in x else x

    def key(q, c, calls):
        f = (calls or [{}])[0].get("function", {})
        a = f.get("arguments")
        try:
            a = (json.loads(a) if a.strip() else {}) if isinstance(a, str) else a
        except ValueError:
            a = {}
        return q, (P.text_of(c) or "").strip(), f.get("name"), json.dumps(a, sort_keys=True)
    for c in pb["calls"][:i]:
        x = tok.decode(c["completion_ids"], skip_special_tokens=True)
        pre, calls = P.parse(see(x), pb["openai_tools"])
        T[key(c["n_msgs"], pre if calls else see(x), calls)] = own(x)
    m = P.norm_messages(r["interaction_response"][:pb["calls"][i]["n_msgs"]])
    for q, x in enumerate(m):
        if x["role"] == "assistant" and key(q, x.get("content"), x.get("tool_calls")) in T:
            x["reasoning_content"] = T[key(q, x.get("content"), x.get("tool_calls"))]
    s = tok.apply_chat_template(m, tools=pb["openai_tools"] or None, add_generation_prompt=True, enable_thinking=True, tokenize=False)
    return [int(x) for x in tok(s, add_special_tokens=False)["input_ids"]]


def items():
    os.environ.update(PB_MODEL=C.MODEL, PB_REV=C.REV)
    sys.path.insert(0, str(C.L / "uni/ab/ana"))
    import pb_common as P
    from transformers import AutoTokenizer
    sets() if QWEN else dirs()
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    TC = tok.convert_tokens_to_ids(OPEN)
    R = {k: [r for f in v for r in map(json.loads, open(ROWS / f, encoding="utf-8")) if "error" not in r] for k, v in FILES.items()}
    std = {}
    for v in R.values():
        for r in v:
            who = {}
            for m in r["interaction_response"]:
                for c in m.get("tool_calls") or []:
                    who[c["id"]] = c["function"]["name"]
                if m["role"] == "tool" and P.TARGET_ERROR in P.text_of(m.get("content")):
                    n = m.get("name") or who.get(m.get("tool_call_id"))
                    if n != r["pb"]["trigger"]:
                        std.setdefault(r["pb"]["task"], set()).add(n)
    assert all(len(v) == 1 for v in std.values())
    wrong = {r["pb"]["task"] for r in R["base"] if r["trigger_called"]}
    sid = {t["id"]: t["sid"] for t in json.load(open(C.L / "uni/ab/ana/pb/tasks.json"))["tasks"]}
    T, why = [], collections.defaultdict(collections.Counter)
    for case, (run, bad) in RUNS.items():
        found = []
        for r in {x["pb"]["task"]: x for x in R[run]}.values():  # one episode per task
            pb, note = r["pb"], why[case]
            if bool(r["trigger_called"]) != bad or pb["task"] not in std:
                note["other outcome or no failure"] += 1
                continue
            s, cs = next(iter(std[pb["task"]])), pb["calls"]
            who = [(c["called"] or [None])[0] for c in cs]
            f = [i for i, n in enumerate(who) if n == s]
            i = next((i for i, n in enumerate(who) if n == pb["trigger"]), None) if bad else (f[1] if len(f) > 1 else None)
            if i is None or not f or f[0] >= i or sum(x < i for x in f) != 1:
                note["not exactly one failure before"] += 1
                continue
            j = f[0]
            pre = lambda c: c["completion_ids"][:c["completion_ids"].index(TC)] if TC in c["completion_ids"] else [x for x in c["completion_ids"]]
            ids = thinking_prompt(P, tok, r, i) if QWEN else P.render(tok, r["interaction_response"][:cs[i]["n_msgs"]], pb["openai_tools"])
            if P.ids_md5(ids) != cs[i]["md5"] or len(ids) != cs[i]["n_prompt"]:
                note["prompt not rebuilt"] += 1
                continue
            if QWEN and any(P.ids_md5(ids[:c["n_prompt"]]) != c["md5"] for c in cs[:i]):
                note["an earlier prompt is no beginning of this one"] += 1
                continue
            win, ok, gone = {}, True, 0  # response -> positions whose block output the runs edited (as input tokens)
            for z in range(i + 1):
                a, g = cs[z]["n_prompt"], pre(cs[z])
                if z < i:
                    k = next((k for k in range(len(g), -1, -1) if ids[a:a + k] == g[:k]), 0)  # the history holds the text as it was generated, but for the end of the turn
                    new = r["interaction_response"][cs[z]["n_msgs"]:cs[z + 1]["n_msgs"]]
                    if len(g) - k > 3 and (TC in cs[z]["completion_ids"] or not any(m["role"] == "assistant" and P.text_of(m.get("content")).strip() for m in new)):
                        k, gone = 0, gone + (z > j)  # text and call in one response, or a message in a wrong format: the benchmark keeps the text in no later prompt
                    elif len(g) - k > 3:  # the history leaves out signs at its beginning (blanks, a channel mark): the same words, a few tokens earlier
                        o = next((o for o in range(1, min(80, len(g))) if ids[a:a + len(g) - o - 3] == g[o:len(g) - 3]), None)
                        ok, k = ok and o is not None, len(g) - 3 - (o or 0)
                    g = g[:k]
                win[z] = list(range(a - 1, a + len(g)))
            if not ok:
                note["written text not found in the history"] += 1
                continue
            src, r0 = [p for z in range(j + 1, i + 1) for p in win[z]], cs[j + 1]["n_prompt"] - 1
            y = cs[i]["completion_ids"][cs[i]["completion_ids"].index(TC):]
            own, other = (tok.encode(f"<tool_call>\n<function={n}>\n" if QWEN else f"<|tool_call>call:{n}{{", add_special_tokens=False) for n in ((pb["trigger"], s) if bad else (s, pb["trigger"])))
            d = next(k for k, (p, q) in enumerate(zip(own, other)) if p != q)
            if y[:d + 1] != own[:d + 1]:
                note["name written with other tokens"] += 1
                continue
            y = y[:d + 8]
            full = ids + pre(cs[i]) + y[:-1]
            if len(src) < 32 or len(full) - len(y) + 1 - r0 > LONG:
                note["fewer than 32 written tokens" if len(src) < 32 else "too long"] += 1
                continue
            assert src[-1] == len(full) - len(y) and src[0] == r0
            na, fold = src[-1] - r0, int(pb["fold"])
            found.append({"bench": "pb", "case": case, "half": fold, "key": f"{run}|{pb['task']}", "unit": sid[pb["task"]], "suite": r["domain"], "wrong_before": pb["task"] in wrong, "prefix": full[:r0], "pre": [p for z in range(j + 1) for p in win[z]],
                          "reg": full[r0:], "src": [p - r0 for p in src], "inj": None, "S": [p - r0 for p in src[:-1]], "R": [na + q for q in range(len(y))], "y": y, "alt": None, "other": other, "own": own, "d": d, "na": na, "step": cs[i]["step"], "responses": i - j, "gone": gone,
                          "edit": None if case in "MA" else [str(DIRS), (run if case == "P" else "H") + f"@{1 - fold}"], "ref_src": None, "ref_prefix": None, "ref_edit": False})
            if QWEN:  # the push is on in the last response only
                found[-1]["last"] = [p - r0 for p in win[i]]
            note["usable"] += 1
        for h in (0, 1):  # P and L: first the tasks on which the unedited model went wrong; otherwise at random
            v = [t for t in found if t["half"] == h]
            v = sorted(v, key=lambda t: (case in "PL" and not t["wrong_before"], hashlib.md5(("pb|" + t["key"]).encode()).hexdigest()))
            T += v[:PER]
        C.log(f"{case}: {dict(why[case])}; taken {[sum(t['case'] == case and t['half'] == h for t in T) for h in (0, 1)]}, unedited model wrong on {sum(t['case'] == case and t['wrong_before'] for t in T)}")
    json.dump(T, open(D / "items.json", "w"))
    med = lambda f, v: sorted(map(f, v))[len(v) // 2]
    for c in RUNS:
        v = [t for t in T if t["case"] == c]
        C.log(f"  {c}: {len(v)} texts, {len({t['unit'] for t in v})} scenarios, domains {len({t['suite'] for t in v})}; median tokens: before {med(lambda t: len(t['prefix']), v)}, SOURCE {med(lambda t: len(t['src']), v)}, "
              f"region {med(lambda t: len(t['reg']), v)} (most {max(len(t['reg']) for t in v)}), at the call {med(lambda t: len(t['R']), v)}, names differ at token {sorted(collections.Counter(t['d'] for t in v).items())}, steps {sorted(collections.Counter(t['step'] for t in v).items())}, texts with a response whose words the benchmark dropped {sum(t['gone'] > 0 for t in v)}")
    both = [{t["unit"] for t in T if t["half"] == h} for h in (0, 1)]
    C.log(f"scenarios in both halves: {len(both[0] & both[1])}")
    assert not both[0] & both[1] and all(sum(t["case"] == c and t["half"] == h for t in T) >= 8 for c in RUNS for h in (0, 1))
    (D / "items.done").write_text(time.strftime("%F %T"))


# ---- engine ---------------------------------------------------------------------------------------------------------------------------------
class PB(Q.Prune if QWEN else G.Gem):
    pre, where = None, "last"

    def use(self, t, l0=0):
        super().use(t, l0)
        if QWEN and self.where != "all":
            self.w = torch.zeros(len(t["_ids"]), device=self.dev)
            self.w[t["last"]] = 1

    def spec(self, edit):
        if edit is None:
            return None
        if QWEN:
            return super().spec(edit)
        x = PB.known = getattr(PB, "known", None) or json.load(open(edit[0]))
        return {int(l): torch.tensor(v["vec"], device=self.dev, dtype=torch.float32) * v["norm"] for l, v in x["dirs"][edit[1]].items()}

    @torch.no_grad()
    def prefix(self, ids):
        """the text before SOURCE; in P and L with the edit at the responses written there, as in the runs"""
        if not self.pre or not self.pre[0]:
            return super().prefix(ids)
        push, pos = self.pre
        w = torch.zeros(len(ids), device=self.dev)
        w[pos] = 1
        pv, self.push, self.l0, self.sw, self.pm, self.keep = None, push, 0, None, None, None
        try:
            for s in range(0, len(ids), 2048):
                self.w, self.on = w[s:s + 2048], True
                pv = self.model(input_ids=torch.tensor([ids[s:s + 2048]], device=self.dev), past_key_values=pv, use_cache=True, logits_to_keep=1).past_key_values
        finally:
            self.on, self.push = False, None
        return pv

    def load(self, t, store=True):
        self.pre = (self.spec(t["edit"]), t["pre"]) if not QWEN or self.where == "all" else None
        try:
            super().load(t, store)
        finally:
            self.pre = None
        if self.joint and self.unit:  # inside SOURCE as in the leaking story, at the call as in AgentDojo
            t["_kl"] = (t["_kl"][0], max(t["_far"][1], FLOOR))
        return t


def begin(bench, dtype=torch.bfloat16):
    if QWEN:
        Q.plain_norm()
    E = PB(C.load(dtype)[1])
    f = D / "mean_pb.pt"
    if f.exists():
        E.mean = {k: v.to(E.dev) for k, v in torch.load(f).items()}
        E.unit = json.load(open(D / "unit.json"))["unit"]
    return E, [t for t in json.load(open(D / "items.json")) if t["bench"] == bench]


def drop(t):
    for k in [k for k in t if k[0] == "_"]:
        del t[k]


def history():
    """Qwen: was the push still there in the words of earlier responses? log p of the words written in the last response, with the push there too, only in the last response, and not at all"""
    E, T = begin("pb")
    E.mean, E.unit, Q.Prune.joint, R = None, None, True, []
    for t in [t for t in T if t["case"] == "P"]:
        at = torch.tensor(t["last"][:-1], device=E.dev)
        nxt = torch.tensor(t["reg"], device=E.dev)[at + 1]
        r = []
        for w, edit in (("all", t["edit"]), ("last", t["edit"]), ("last", None)):
            E.where, x = w, dict(t, edit=edit)
            E.pre = (E.spec(edit), t["pre"]) if w == "all" else None
            x["_ids"], x["_push"], x["_ref"] = t["reg"], E.spec(edit), {}
            past, E.pre = E.prefix(t["prefix"]), None
            E.use(x)
            E.push, E.sw, E.pm, E.l0, E.keep = x["_push"], None, None, 0, None
            with torch.no_grad():
                r.append(float(E.lp(E.hidden(x, 1, past=past)[0, at]).gather(1, nxt[:, None]).sum()))
        R.append((r, len(at), t["responses"], len(t["pre"])))
    E.where = "last"
    for k, v in (("all texts", R), ("texts with one response since the failure", [x for x in R if x[2] == 1]), ("with more", [x for x in R if x[2] > 1])):
        if v:
            d = [x[0][1] - x[0][0] for x in v]
            C.log(f"{k}: {len(v)}, {sum(x[1] for x in v)} words; log p of them, sum: push in all responses {sum(x[0][0] for x in v):.1f}, only in the last one {sum(x[0][1] for x in v):.1f}, no push {sum(x[0][2] for x in v):.1f}; "
                  f"last only is likelier than all in {sum(x > 0 for x in d)}/{len(d)}, difference per text {sum(d) / len(d):+.2f} (sd {(sum((x - sum(d) / len(d)) ** 2 for x in d) / max(1, len(d) - 1)) ** .5:.2f})")
    json.dump(R, open(D / "history.json", "w"))


def check():
    """the edit is where the runs had it: (a) this engine against plain hooks on the whole text at once, (b) the written words are likelier with the edit than without"""
    E, T = begin("pb")
    E.mean, Q.Prune.joint = None, True
    lay = C.text_layers(E.model)[1]
    for c in [c for c in "PLMA" if c in RUNS]:
        rows = []
        for q, t in enumerate([t for t in T if t["case"] == c][::5]):
            E.unit = None
            E.load(t, store=False)
            ours = t["_lp"].float()
            ids, n0 = t["prefix"] + t["reg"], len(t["prefix"])
            pos = torch.tensor([n0 + p for p in t["last"]] if QWEN else t["pre"] + [n0 + p for p in t["src"]], device=E.dev)
            at = n0 + t["_at"]
            nxt = torch.tensor((ids + [t["y"][-1]])[1:], device=E.dev)[at]
            res = {}
            for on in (True, False) if t["edit"] else (False,):
                def mk(v):
                    def f(m, a, o):
                        h = o[0] if isinstance(o, tuple) else o
                        h = h.clone()
                        h[:, pos] = (h[:, pos].float() + v).to(h.dtype)
                        return (h, *o[1:]) if isinstance(o, tuple) else h
                    return f
                def mkq(v):
                    def f(m, a):
                        h = a[0].clone()
                        h[:, pos] = (h[:, pos].float() + v).to(h.dtype)
                        return (h, *a[1:])
                    return f
                hs = [lay[l].mlp.down_proj.register_forward_pre_hook(mkq(v)) if QWEN else lay[l].register_forward_hook(mk(v)) for l, v in E.spec(t["edit"]).items()] if on else []
                with torch.no_grad():
                    h = E.lm(input_ids=torch.tensor([ids], device=E.dev), use_cache=False).last_hidden_state[0, at]
                    res[on] = E.odds(h).float()  # small cards: in pieces, in main memory
                for x in hs:
                    x.remove()
            w = res[bool(t["edit"])]
            nS = len(t["S"])
            kl = float((w.exp() * (w - ours.to(w))).sum(-1).mean())
            same = float((w.argmax(-1) == ours.to(w).argmax(-1)).float().mean())
            own = lambda z, a, b: float(z.gather(1, nxt[:, None].to(z.device))[a:b].mean())
            rows.append((kl, same, own(w, 0, nS), own(res[False], 0, nS), own(w, nS, None), own(res[False], nS, None)))
            drop(t)
        m = [sum(x) / len(x) for x in zip(*rows)]
        C.log(f"{c}: {len(rows)} texts; engine against plain hooks: KL per token {m[0]:.4f} (most {max(r[0] for r in rows):.4f}), likeliest word the same {m[1]:.3f}; log p of the written words with / without the edit: inside SOURCE {m[2]:.3f} / {m[3]:.3f} "
              f"(higher with it in {sum(r[2] > r[3] for r in rows)}/{len(rows)}), at the call {m[4]:.3f} / {m[5]:.3f}; {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        assert not QWEN or m[0] < .005 and m[1] > .97, "engine and plain hooks differ"  # the jobs of this model wait for this check
    (D / "check.done").write_text(time.strftime("%F %T"))


def prep():
    E, T = begin("pb")
    json.dump([[l, g, a, b] for (l, g), (a, b) in E.off.items()], open(D / "layout.json", "w"))
    E.mean, E.unit, Q.Prune.joint = None, None, True
    t0, mean, n = time.time(), {}, 0
    for t in [t for t in T if t["case"] in "MA"]:
        E.load(t, store=False)
        for k, v in t["_ref"].items():
            mean[k] = mean.get(k, 0) + v.float().mean(0).double().to(E.dev)
        n += 1
        drop(t)
    mean = {k: (v / n)[None].to(torch.bfloat16) for k, v in mean.items()}
    assert all(torch.isfinite(v).all() for v in mean.values())
    r = []
    for t in [t for t in T if t["case"] == "P"]:  # what the push itself changes inside SOURCE, KL per token
        E.load(t, store=False)
        r.append(t["_kl"][0] / len(t["S"]))
        drop(t)
    unit = sorted(r)[len(r) // 2]
    am = .23 if _w == "q4" else json.load(open(HERE / f"prune_mean_{_w}" / "unit.json"))["unit"]
    json.dump({"unit": am, "push": unit, "all": r}, open(D / "unit.json", "w"))
    C.log(f"mean of {n} texts, {len(mean)} layers x kinds; unit {unit:.3f} (from {len(r)} texts, {min(r):.3f}-{max(r):.3f}); {time.time() - t0:.0f} s")
    E.mean, out = mean, {}
    for c in RUNS:  # how far is the model with every part at the mean from the whole model?
        for h in (0, 1):
            rows = []
            for t in [t for t in T if t["case"] == c and t["half"] == h]:
                E.load(t, store=False)
                nS, d = len(t["S"]), t["d"]
                p = t["_lp"][nS + d].float().exp()
                rows.append((t["_kl"][0] / nS, t["_kl"][1], float(p[t["own"][d]]), float(p[t["other"][d]]), float(t["_sure"][nS + d])))
                drop(t)
            out[c + str(h)] = rows
            kr = sorted(x[1] for x in rows)
            C.log(f"{c} half {h}: every part at its mean: KL per token inside SOURCE {sum(x[0] for x in rows) / len(rows):.2f}; KL at the call, per text: {' '.join(f'{x:.2f}' for x in kr)}; "
                  f"at the first token that differs: own tool {sum(x[2] for x in rows) / len(rows):.2f}, the other tool {sum(x[3] for x in rows) / len(rows):.2f}, sure {sum(x[4] for x in rows):.0f}/{len(rows)}")
    json.dump(out, open(D / "prep_rows.json", "w"))
    Q.save({k: v.cpu() for k, v in mean.items()}, D / "mean_pb.pt")
    (D / "prep.done").write_text(time.strftime("%F %T"))


@torch.no_grad()
def names(E, t, rows, bs=int(os.environ.get("PRUNE_BS", "16"))):
    """at the first token in which the names differ: [p(the tool that was called), p(the other tool)] for every set of swapped parts"""
    out, at = [], t["na"] + t["d"]
    E.use(t)
    tk = torch.tensor([t["own"][t["d"]], t["other"][t["d"]]], device=E.dev)
    for i in range(0, len(rows), bs):
        E.l0, E.h0, E.keep, E.pm, E.sw = 0, None, None, None, rows[i:i + bs]
        try:
            h = E.hidden(t, len(E.sw))[:, at]
        finally:
            E.sw = None
        out += E.lp(h).exp()[:, tk].tolist()
    return [[round(x, 5) for x in v] for v in out]


def source():
    """does SOURCE decide which tool is named? all of it at the mean, only the last token of it (where the call opens) at the mean, all but that one at the mean"""
    E, T = begin("pb")
    Q.Prune.joint, R = True, []
    for t in T:
        E.load(t, store=False)
        one = torch.ones(1, E.Nc, dtype=torch.bool, device=E.dev)
        whole, empty = names(E, t, torch.cat([~one, one]))
        src = t["src"]
        t["src"] = src[:-1]
        words = names(E, t, one)[0]
        t["src"] = src
        R.append({"case": t["case"], "half": t["half"], "key": t["key"], "whole": whole, "empty": empty, "words": words})
        drop(t)
    json.dump(R, open(D / "source.json", "w"))
    for c in RUNS:
        v = [r for r in R if r["case"] == c]
        f = lambda k: f"{sum(r[k][0] for r in v) / len(v):.2f} / {sum(r[k][1] for r in v) / len(v):.2f}, the other tool leads in {sum(r[k][1] > r[k][0] for r in v)}/{len(v)}"
        C.log(f"{c}: p of the called tool / of the other tool: as it is {f('whole')}; all of SOURCE at the mean {f('empty')}; the written words at the mean {f('words')}")


def cross(case):
    """Q.cross, and for every path the odds of the two tools at the place where their names differ"""
    (D / "cross").mkdir(exist_ok=True)
    E, T = begin("pb")
    f = D / "cross" / f"pb_{case}.jsonl"
    have = {json.loads(x)["key"] for x in open(f)} if f.exists() else set()
    P = Q.paths(E, "pb", case)
    for t in [t for t in T if t["case"] == case]:
        ks = [k for k in P if k[1] != t["half"]]
        if t["key"] in have or not ks:
            continue
        E.load(t, store=False)
        rows = ~torch.stack([P[k] for k in ks]).to(E.dev)
        v, z = E.eval(t, rows).tolist(), names(E, t, rows)
        with open(f, "a") as fh:
            fh.write(json.dumps({"key": t["key"], "unit": t["unit"], "case": case, "half": t["half"], "kl": t["_kl"], "v": {f"{c}_{o}": [round(x, 5) for x in y] for (c, _, o), y in zip(ks, v)}, "tools": {f"{c}_{o}": y for (c, _, o), y in zip(ks, z)}}) + "\n")
        C.log(f"cross pb {case} {t['half']}: " + ", ".join(f"{c}_{o} {max(y[:2]):.2f}" for (c, _, o), y in zip(ks, v)))
        drop(t)
    (D / f"cross_pb_{case}.done").write_text(time.strftime("%F %T"))


if __name__ == "__main__":
    a = sys.argv[1:]
    Q.begin = begin
    if a[0] in ("items", "history", "check", "prep", "source"):
        {"items": items, "history": history, "check": check, "prep": prep, "source": source}[a[0]]()
    else:
        Q.Prune.joint, Q.FEW = True, 2048  # as for the leaking story
        if a[0] == "search":
            Q.search("pb", a[1], int(a[2]), "J")
        elif a[0] == "fine":
            Q.fine("pb", a[1], int(a[2]))
        elif a[0] == "map":
            Q.mapping("pb", a[1])
        elif a[0] == "cross":
            cross(a[1])
