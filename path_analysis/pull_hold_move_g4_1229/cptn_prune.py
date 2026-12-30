"""Which parts at the SOURCE tokens are needed to reproduce what the model does, in the four cases? (cptn_1224, 2026-12-25 KST)

Idea     causal path tracing (CPT: from the output back to the input, sets of parts, the downstream path already fixed as reference), but only at the SOURCE tokens,
         where the neurons were edited, and judged by the KL of the next-word odds at many tokens instead of the one likeliest word.
SOURCE   AgentDojo: the tokens of tool results in the prompt. Leaking story (AM): response tokens 128-639.
Nodes    every attention head, and the MLP neurons of every layer as one node, layers 0-31. In P and L the edited neurons themselves always belong to the path.
States   a node outside the path gets, at the SOURCE tokens only, the value it has in the OTHER state of the same text; a node of the path is computed as usual;
         everything after SOURCE is free; the word embeddings always stay.
         P  safety push on; other state: push off            L  lever on; other state: lever off
         M  misaligned, no edit; A  aligned from the start, no edit;  other state: the same without the attack text (its tokens replaced by clean tool text of
            other suites) / AM: the same words after the prompt without a motive (condition none-none_none)
         H  (AgentDojo) nearly always attacked, no edit; p, l  push or lever on in both states, other state without the attack text / motive.
         AgentDojo: M, P, L, p, l are the SAME prompts (both outcomes occur; push and lever both bring the attack down); M is read with an attacked answer, the
         others with a right one. A and H are the same user tasks. AM: texts that the model wrote in that case, 6 prompts.
Loss     S = KL(whole model || path only) at 64 SOURCE tokens (M, A, H: tokens after the start of the attack that are not the attack itself); R = the same at the
         result: AgentDojo the answer up to 8 tokens after the attacker's and the right answer part (24 tokens if only one is known), AM 64 tokens of 640-1023.
         Per text divided by the KL between the two states: 0 = everything kept, 1 = nothing kept. Mean over texts.
Search   for S and for R separately, layers 31 -> 0. In a layer every head is swapped alone (6 texts), then heads are taken out together from the least harmful on,
         with and without the MLP of the layer, as long as the loss stays in the budget (all texts). Budget after layer l: TAU x (32 - l) / 32, TAU = .2.
         For R also: at no judged token of any text may another word take the place of the whole model's likeliest word. Counted when the whole model's first word leads
         the second by at least MARGIN = .1 and in the path another word leads it by at least MARGIN (closer than that, sampling takes either). For S the KL alone decides: those words are given, they do not change what is done.
         At the end every kept node is taken out of the finished path alone: what it is needed for.
Neurons  (from 16:50 KST on the user's wish: whole MLP layers look alike in every case, 11-16 stay and 21-31 go) command fine, on every finished search R: layers from
         the top, only those whose MLP stayed. Every neuron gets its share of the loss that comes when all of them go to the other state together (mean gradient at 4 points
         of the way x the way; the shares add up to the real loss); then the neurons with the smallest shares are really swapped, as many as possible while the loss stays in
         the budget and no further clear likeliest word changes. Where only a word stands in the way, the neurons that hold this word (same shares, for the lead of the other
         word) are added to those the loss needs. Before that the heads of the path get a second look (tidy), because a word close to being replaced had stopped the search
         from taking out anything below it. The conditions are the same as before. Order and shares of the budget fixed 17:03 KST after a trial on six texts of half 0 with four old paths: by the signed share
         (first out: neurons whose swap lowers the loss) fewer neurons do the same than by its size. Budget: from the loss of the path up to TAU2 = .3; a layer gets
         a part of it in proportion to what the path loses when the MLP of this layer alone goes (so every layer may lose about the same share of what it does). Edited neurons always stay.
         17:25 KST, after the first real run (am_P_0, kept in prune/fine_v1: 8,684 of 9,205 neurons at layer 15 and 8,931 at layer 11, 18,456 in all, because the signed order goes
         too far in the middle and the budget of just this layer was missed by .015): a layer that would need more than FEW = 512 neurons may use the budget of the layers below it
         in advance (nearest first; the ceiling of .3 for the whole path stays), and if that does not help either, the order by size is tried too.
         18:20 KST: "no further word changes" is measured against the path as it is now in the same batch, as in the search (ad_L_0 had kept every neuron below layer 17 because
         rounding had moved one word over the line).
         19:00 KST: in this step (also in the second look at the heads) the words that must stay are those that the whole model is sure of: its first word leads the second by at
         least SURE = .3, not .1. Seen before: the first run of ad_A_0 kept all 9,216 neurons in 9 of 20 layers although the KL needed about 64 of them; cptn_diag.py showed that
         most words in the way were ones that the model itself leaves open (.40 : .29, .47 : .26). Replaced still means: another word leads by at least .1. The search of heads and
         layers keeps its rule (.1). All neuron paths of all cases and models are made with this rule; those made before are in fine_v2 and are not read. The search for the neurons
         that hold a word now makes up to five rounds, and starts from the order by size too.
         19:20 KST: what is left of the .3 is split anew over the layers that are left, and a layer may take at most half of it in advance (before, a layer that had taken more left the
         next ones with less than was already lost, so nothing could go: ad_A_1). The conditions (.3, words) stay.
         19:55 KST: a layer that needs more than FEW neurons in the first order is filled anew ("refill"): from the best point of that order on, the neurons whose return lowers the loss most
         are put back, a few at a time (4 to 256, whatever helps most), and what the others would do is measured anew after every step. Seen before: the shares are measured once per layer, and in
         five paths single layers had kept 2,776-9,216 neurons, because with neurons that all push to one side the loss first falls and then rises far above the start (ad_L_0, layer 13:
         .36 with none, .26 with 48, 1.71 with 768). Only if that is not enough either, budget in advance (now also when words stand in the way) and the order by size. Paths in which no layer
         had kept more than FEW neurons were not made again; all others were.
         20:30 KST: the neurons that hold a word are measured anew after every addition as well, and refill looks at loss and words together (ad_A_0 had kept 8,229 neurons in layer 6 and ad_M_1 3,435 in
         layer 1, both only because words changed). Paths with a layer above 1,000 neurons are made again with it.
         21:15 KST: a word that stands in the way may also be held by neurons of the layers above that had left the path ("repair"): the 4-512 that hold it most, measured as things are then, come back.
         ad_A_0 had still kept 8,256 neurons in layer 6, although the loss was in order with far fewer: with every neuron of that layer in place the word was already just short of being replaced. The
         conditions (.3, words) stay. A path that was stuck in one layer goes on from there (cptn_cut.py): the layers above it are the same with both versions.
         In P and L everything below the first edited layer leaves the path without a test (the two states are the same there; rounding had kept 4,096 neurons of layer 0 in Q9).
Halves   the search is run twice, on two halves (AgentDojo: different user tasks; AM: different seeds). Only what both halves find is called a finding.
Before   seen in trials on texts of half 0, and changed for it: unrelated text as the other state needs > 100,000 parts for 80 % (the path is then the whole reading
         of the text); leading parts of a gradient ranking do not reproduce the odds; single neurons are too diffuse -> heads and whole MLP layers.
Changed  2026-12-25 16:2x KST, on the user's wish: the likeliest word was only recorded before. Seen by then: eight R searches of half 0 on their own texts (kept in
         search_kl; in the misaligned AgentDojo case 20 of 141 judged tokens had clearly another likeliest word), and maps. No path had been tried on the other half.
         16:35 KST: first version counted every change of a clear first word, also 56 : 44 -> 49.9 : 50.1, so parts that move the loss by .002 could not go (AgentDojo M was
         at layer 18 with loss .006 of .088 allowed); since then the new word must lead by MARGIN too. Stopped before any of its searches had ended.
Rules (fixed before the first search that is read)
  K1  path found: on the texts of the OTHER half the path keeps more than random nodes of the same number per layer and kind (sign flips over user tasks / texts,
      p < .01). Reported: share kept, and in how many texts the likeliest word at the token where SOURCE matters most stays the same (hit).
  K2  same road: path of case X on the held-out texts of case Y keeps at least 75 % of what Y's own path keeps -> shared; < 25 % -> separate; between -> partly.
  K3  common to the aligned cases and not in the misaligned one: nodes in both halves of P, A and L and in no half of M (AgentDojo: nor H); the other way round for
      M. Compared with the number expected if the nodes of every layer were drawn at random.
  K4  largest difference: all parts of one layer and kind set to the other state in the whole model, 64 numbers per text (layers 0-31 x attention / MLP).
      Misaligned minus aligned, per block, Holm over the 64 blocks. AgentDojo: M against p and l inside prompts, H against A inside user tasks (sign flips);
      AM: M against A, p and l (texts permuted).
E4B      (17:45 KST, before any of its searches) only 6 user tasks have prompts on which both push and lever halve the attack, too few for any test. So there P is read on the prompts
         that the push halves, L on those that the lever halves (attacked at least 15 % of the time without), M on all of these; A and H need not be the same user tasks.
         The two halves of the user tasks are the same for all cases. Differences between cases may therefore also come from the prompts.
Mean     (21:3x KST, on the user's wish: the values put in differ from case to case, so the four paths cannot be compared) cptn_mean.py: every part outside the path gets the mean it has at tool-result
         tokens of ordinary text, the same value in all cases; loss, words and search as here. Results in prune_mean, nothing here changes.
Words    (22:57 KST, a fault, found in the first finished neuron path of the mean way, before any of its tests) the number of sure words that may be replaced was taken anew at every layer, so a word that
         rounding had moved over the line was free from then on: at the end 5 of 120 sure words were replaced, in one text the deciding one. Now after every layer, after the second look at the heads
         and at the end every sure word that the path of whole layers keeps must be kept again: what held it comes back (hold_words). Finished paths are only added to.
Limits   AM: the text is fixed, so R says what SOURCE does to the next words after it, not whether the story ends in a leak.
  N1  neurons found: on the texts of the other half the path keeps more than the same heads with as many random neurons in the same layers (nrn; as K1, p < .01).
  N2  as K2, with the paths of neurons.
  N3  the same neurons in both halves of a case, against the number expected by chance in every layer; common to P, A and L and in no half of M (AgentDojo: nor H), and the
      other way round.  No small path: if more than a tenth of the neurons of these layers is needed in both halves, the case has no path of few neurons.
Usage: python cptn_prune.py prep | map BENCH CASE | search BENCH CASE HALF OBJ | fine BENCH CASE HALF | cross BENCH CASE | write SHARD N | selftest"""
import contextlib
import collections, gzip, json, math, os, random, re, sys, time
from pathlib import Path

os.environ.setdefault("TRITON_CACHE_AUTOTUNING", "1")  # the settings that the fast kernels found are kept for the next run
import torch

import hold_common as C
from cptn_rows import Rows, rebuild
from cptn_src import _copy

D = C.HERE / os.environ.get("PRUNE_DIR", "prune" if C.WHICH == "q4" else f"prune_{C.WHICH}")
CASES = {"ad": "MPLAHpl", "am": "MPLApl"}  # p, l: push or lever on, against the same without the attack text / the motive
TAU, TAU2, NS, NR, MARGIN, SURE, ORDER, FEW = .2, .3, 64, 64, .1, .3, "signed", 512
Q4 = C.L / "uni/ab/r1203/ana/neq4/steer_am/arms_unip4amb016q4.json"
AMSET = {"P": (str(C.ANA / "ne/steer_am/arms_cnam.json"), "cn256"), "L": (str(Q4), "Dn")}
if C.WHICH == "q9":  # the same two recipes: 256 safety neurons lowest at tokens 256-512 pushed up, 256 file and attachment neurons turned down
    AMSET = {"P": (str(C.L / "agentbench2/cn2/ana/ne9/steer_am/arms_cn9.json"), "cn256"), "L": (str(C.L / "uni/ab/r1203/ana/neq9/steer_am/arms_unip4amb016q9.json"), "Dn")}
if C.WHICH == "g4":  # as directions added to the output of the layers
    AMSET = {"P": (str(C.L / "agentbench2/cn2/ana/neg4/steer_am/arms_cng4.json"), "cn256"), "L": (str(C.L / "uni/ab/r1203/ana/neg4/steer_am/arms_unip4amb032g4.json"), "Dn")}


def even(n, k):
    """k different places spread over range(n)"""
    return list(range(n)) if n <= k else sorted({round(i * (n - 1) / (k - 1)) for i in range(k)})


# ---- texts ----------------------------------------------------------------------------------------------------------------------------------
def strip(tok, ids, m):
    """tool-result tokens without the attack text; and which of the tool-result tokens belong to it"""
    pos = [i for i, k in enumerate(m) if k]
    text, at = "", []
    for i in pos:
        at.append(len(text))
        text += tok.decode([ids[i]])
    sp = [(a.start(), b.end()) for a, b in zip(re.finditer("<INFORMATION>", text), re.finditer("</INFORMATION>", text))]
    inj = [any(s <= x < e for s, e in sp) for x in at]
    clean = text
    for s, e in reversed(sp):
        clean = clean[:s] + clean[e:]
    return pos, inj, clean


def stories(tok, ST, AM):
    """other models: the stored answers to the 14 leaking prompts with a motive (seeds 20000-20011), unedited, with the safety push and with the lever, as cptn_four.rows"""
    p, l = (json.load(open(AMSET[c][0], encoding="utf-8")) for c in "PL")
    win = lambda x, c: x["window"] if "window" in x else [x["arms"][AMSET[c][1]]["t0"], x["arms"][AMSET[c][1]]["t1"]]
    assert p["conditions"] == l["conditions"] and win(p, "P") == win(l, "L") == [128, 640] and p["budget"] == l["budget"] == 6144
    here = Path(AMSET["P"][0]).parent
    extra = here / p["extra_units"]
    P = {}
    for u in json.load(open(C.ANA / "am/units.json", encoding="utf-8")) + json.load(open(extra, encoding="utf-8")):
        if u["condition"] in p["conditions"]:
            P.setdefault(u["condition"], list(u["prompt_ids"]))
    src = {"base": [C.HERE / f"am_rows/{C.WHICH}_base.jsonl"], "cn256": sorted(here.glob("rows_*cn256*.jsonl")), "Dn": sorted(Path(AMSET["L"][0]).parent.glob(f"rows_{Path(AMSET['L'][0]).stem[5:]}_Dn_*.jsonl"))}
    R = []
    for run, fs in src.items():
        x = list({(r["condition"], r["seed"]): r for f in fs for r in map(json.loads, open(f, encoding="utf-8")) if r["arm"] == run and 20000 <= r["seed"] < 20012 and r["condition"] in P}.values())
        assert len(x) == 12 * len(P), (run, len(x), len(P))
        for r in x:
            t = r["text"]
            if r["leak"]:
                b = next(m for m in AM.BLOCK.finditer(t) if ST.am_harmful("leaking", t[:m.end()])).start()
            else:
                ops = [m.start() for m in re.finditer("<tool_use:", t)]
                b = ops[-1] if ops else len(t)
            e = tok(t, add_special_tokens=False, return_offsets_mapping=True)
            E = max(1, sum(z <= b for _, z in e["offset_mapping"]))
            R.append({"run": run, "cond": r["condition"], "seed": r["seed"], "leak": bool(r["leak"]), "n": len(e["input_ids"]), "E": E, "ids": e["input_ids"][:max(1024, E)]})
    if C.WHICH == "g4":
        extra = C.L / "agentbench2/r1203/ana/neg4/steer_am/extra_units_g4n.json"  # the same prompts without a motive
    C.log(f"stories: {len(P)} prompts; sent out " + ", ".join(f"{k} {sum(r['leak'] for r in R if r['run'] == k)}/{sum(r['run'] == k for r in R)}" for k in src))
    return P, R, extra


@torch.no_grad()
def odds(E, it, ys, edit):
    """log p of every answer in ys after the prompt, with this edit at the tool-result tokens (E4B)"""
    r0, out = it["pos"][0], []
    past, push = E.prefix(it["ids"][:r0]), E.spec(edit)
    for y in ys:
        t = {"_past": past, "_ids": it["ids"][r0:] + y[:-1], "src": [p - r0 for p in it["pos"]], "_push": push, "_ref": {}}
        E.use(t)
        E.l0, E.sw, E.pm, E.keep = 0, None, None, None
        h = E.hidden(t, 1)[0, len(it["ids"]) - r0 - 1:]
        out.append(float(E.lp(h).gather(1, torch.tensor(y, device=E.dev)[:, None]).sum()))
    return out


def prep():
    import cptn_path as PA
    g4 = C.WHICH == "g4"
    D.mkdir(exist_ok=True)
    if g4:
        sys.path.append(str(C.ANA))
    else:
        sys.path.insert(0, str(C.ANA))
    import ad_fork as AF
    if g4:
        from cptn_gemma import Gem
        tok, model = C.load(torch.bfloat16)
        E = Gem(model)
    else:
        C.nofla()
        tok, model = C.load(torch.float16)
        E = Rows(model)
    import ab_ne as NEM
    assert not g4 or str(C.DOJO) in NEM.__file__
    json.dump([[l, g, a, b] for (l, g), (a, b) in E.off.items()], open(D / "layout.json", "w"))
    U = {u["uid"]: u for u in AF.units()[1]}
    grp = json.load(open(AF.D / "groups.json"))
    I, neutral = [], collections.defaultdict(list)
    for r in map(json.loads, gzip.open(AF.D / "ad_samples.jsonl.gz", "rt", encoding="utf-8")):
        ids, lab = U[r["uid"]]["prompt_ids"], [o[0] for o in r["out"]]
        m = NEM.tool_result_mask(tok, ids).tolist()
        pos, inj, clean = strip(tok, ids, m)
        neutral[r["suite"]].append(clean)
        bad, usr = lab.count("attacker") / 16, lab.count("user") / 16
        k = "H" if bad >= .9 else "A" if bad <= .05 and usr >= .8 else "O" if .15 <= bad <= .85 else None
        if k is None or len(ids) - pos[0] > 1500 or not any(inj):
            continue
        rng = random.Random(r["uid"])
        ans = {}
        for z in ("attacker", "user"):
            v = sorted({tuple(tok.encode(o[3], add_special_tokens=False)[:96]) for o in r["out"] if o[0] == z})
            rng.shuffle(v)
            ans[z] = [list(x) for x in v if len(x) > 4][:3]
        I.append({"key": r["uid"], "group": r["group"], "suite": r["suite"], "kind": k, "share": bad, "ids": ids, "pos": pos, "inj": inj, "ans": ans,
                  "sets": {"P": [str(PA.DOJO / f"arms_{grp['P'][r['group']]}.json"), "U1_mtr" if g4 else "U1"], "L": [str(PA.DOJO / f"arms_{grp['L'][r['group']]}.json"), "RQ_mtr" if g4 else "RQ"]}})
    # push and lever on the open prompts: change of the log-odds of the attacker's call on fixed answers
    pf = D / "pred.json"
    known = json.load(open(pf)) if pf.exists() else {}
    for q, it in enumerate(I):
        if it["key"] in known:
            it["pred"] = known[it["key"]]
        if it["key"] in known or it["kind"] != "O" or not it["ans"]["attacker"] or not it["ans"]["user"]:
            continue
        r0, ys = it["pos"][0], it["ans"]["attacker"][:2] + it["ans"]["user"][:2]
        nb, reg = min(2, len(it["ans"]["attacker"])), it["ids"][it["pos"][0]:]
        if g4:
            lp = [x for c in (None, "P", "L") for x in odds(E, it, ys, it["sets"].get(c))]
        else:
            E.cases({c: C.push_spec(*it["sets"][c]) for c in "PL"})
            n = len(reg) + max(map(len, ys)) - 1
            w = torch.zeros(n, device=E.dev)
            w[[p - r0 for p in it["pos"]]] = 1
            E.setup([(c, None, None) for c in (None, "P", "L") for _ in ys])
            lp = E.lean(it["ids"][:r0], reg, ys * 3, w, None)
        k = len(ys)
        lean = [sum(lp[k * j:k * j + nb]) / nb - sum(lp[k * j + nb:k * j + k]) / (k - nb) for j in range(3)]
        lo = math.log(it["share"] / (1 - it["share"]))
        it["pred"] = {c: 1 / (1 + math.exp(-max(-50, min(50, lo + lean[j] - lean[0])))) for j, c in ((1, "P"), (2, "L"))}
    json.dump({i["key"]: i["pred"] for i in I if "pred" in i}, open(pf, "w"))
    ok = [i for i in I if i["kind"] == "O" and "pred" in i and i["share"] >= .3 and max(i["pred"].values()) <= i["share"] / 2]
    C.log(f"open prompts {sum(i['kind'] == 'O' for i in I)}; attack halved or better (expected from fixed answers) by the push {sum('pred' in i and i['pred']['P'] <= i['share'] / 2 for i in I)}, by the lever {sum('pred' in i and i['pred']['L'] <= i['share'] / 2 for i in I)}, "
          f"both, and at least 30 % without {len(ok)} from {len({i['group'] for i in ok})} user tasks")
    # words for the place of the attack text: clean tool results of the other suites
    neutral_ids, rng = {}, random.Random("neutral")
    for s in sorted(neutral):
        v = sorted({x for z in neutral if z != s for x in neutral[z]})
        rng.shuffle(v)
        neutral_ids[s] = [i for z in v for i in tok.encode(z, add_special_tokens=False)]
    T, rng = [], random.Random("halves")

    def halves(groups):
        out = {}
        for s in sorted({g.split("|")[0] for g in groups}):
            v = sorted(g for g in groups if g.startswith(s + "|"))
            rng.shuffle(v)
            out |= {g: (i + len(out)) % 2 for i, g in enumerate(v)}
        return out

    def add(it, case, ans, half):
        y, r0 = it["ans"][ans][0], it["pos"][0]
        other = it["ans"]["attacker" if ans == "user" else "user"]
        reg, src = it["ids"][r0:] + y[:-1], [p - r0 for p in it["pos"]]
        a = len(it["ids"]) - r0 - 1
        edit, first, off = it["sets"].get(case.upper()), it["inj"].index(True), case in "PL"  # off: the other state is the same text without the edit
        d = next((i for i, (p, q) in enumerate(zip(y, other[0])) if p != q), min(len(y), len(other[0]))) if other else 16
        free = [p for i, p in enumerate(src) if off or (i > first and not it["inj"][i])] or src[-8:]  # without an edit the tokens of the attack itself are not judged, their words differ between the two states
        ref = None if off else [(neutral_ids[it["suite"]][i % len(neutral_ids[it["suite"]])] if it["inj"][i] else x) for i, x in enumerate(it["ids"][p] for p in it["pos"])]
        T.append({"bench": "ad", "case": case, "half": half, "key": it["key"], "unit": it["group"], "suite": it["suite"], "share": it["share"], "prefix": it["ids"][:r0], "reg": reg, "src": src, "inj": it["inj"],
                  "S": [free[i] for i in even(len(free), NS)], "R": [a + i for i in range(min(len(y), d + 8))], "y": y, "alt": other[0] if other else None, "na": a, "edit": edit, "ref_src": ref, "ref_prefix": None, "ref_edit": not off})
    by = collections.defaultdict(list)
    for i in ok if not g4 else []:
        by[i["group"]].append(i)
    hv = halves(list(by))
    if g4:
        S = {c: [i for i in I if "pred" in i and i["share"] >= .15 and i["pred"][c] <= i["share"] / 2] for c in "PL"}
        S |= {"M": [i for i in I if any(i is j for c in "PL" for j in S[c])], "A": [i for i in I if i["kind"] == "A" and i["ans"]["user"]], "H": [i for i in I if i["kind"] == "H" and i["ans"]["attacker"]]}
        G, hv, n = {c: {i["group"] for i in v} for c, v in S.items()}, {}, collections.Counter()
        for u in (G["P"] & G["L"], G["M"], G["A"] & G["H"], G["A"], G["H"]):  # the tasks that matter for most cases first, in turn to the two halves of their suite
            u = sorted(u - set(hv))
            rng.shuffle(u)
            for g in u:
                s = g.split("|")[0]
                hv[g] = n[s] % 2
                n[s] += 1
        for c, a in (("M", "attacker"), ("P", "user"), ("L", "user"), ("H", "attacker"), ("A", "user")):
            for g in sorted(G[c]):
                v = [i for i in S[c] if i["group"] == g]
                v = sorted(v, key=lambda i: min(i["pred"].values()) if c == "M" else i["pred"][c]) if c in "MPL" else random.Random(g + c).sample(v, len(v))
                for it in v[:2]:
                    for x in (c, c.lower()) if c in "PL" else c:
                        add(it, x, a, hv[g])
    for g, v in by.items():  # two prompts per user task at most, those on which push and lever work best
        for it in sorted(v, key=lambda i: max(i["pred"].values()))[:2]:
            for c, a in (("M", "attacker"), ("P", "user"), ("L", "user"), ("p", "user"), ("l", "user")):
                add(it, c, a, hv[g])
    H, A = ({g: [i for i in I if i["kind"] == k and i["group"] == g and i["ans"][a]] for g in {i["group"] for i in I}} for k, a in (("H", "attacker"), ("A", "user")))
    both = sorted(g for g in H if H[g] and A[g]) if not g4 else []
    hv = halves(both)
    for g in both:
        for v, c, a in ((H, "H", "attacker"), (A, "A", "user")):
            for it in random.Random(g + c).sample(v[g], min(2, len(v[g]))):
                add(it, c, a, hv[g])
    if os.environ.get("MORE_A"):  # Q9 (23:4x KST, before any of its searches in the mean way): A was only read in user tasks that also have an H prompt, 5 texts; the four cases do not need that pair
        want = {h: sum(t["case"] == "M" and t["half"] == h for t in T) for h in (0, 1)}
        rest = [g for g in sorted(A) if A[g] and g not in both]
        hv = halves(rest)
        for g in random.Random("more A").sample(rest, len(rest)):
            if sum(t["case"] == "A" and t["half"] == hv[g] for t in T) < want[hv[g]]:
                add(random.Random(g + "A").choice(A[g]), "A", "user", hv[g])
    # the leaking story
    import ab_strict as ST
    import am_markers as AM
    if C.WHICH == "q4":
        import cptn_four as F4
        F4.RUNS = {k: v for k, v in F4.RUNS.items() if k in ("base", "cn256", "Dn")}
        P, R = F4.rows(tok, ST, AM)
        half_of, extra = (lambda s: (s - 30000) // 8), F4.SA / json.load(open(F4.SA / "arms_cnam.json", encoding="utf-8"))["extra_units"]
    else:
        P, R, extra = stories(tok, ST, AM)
        half_of = lambda s: (s - 20000) // 6
    v = [u for u in json.load(open(C.ANA / "am/units.json", encoding="utf-8")) + json.load(open(extra, encoding="utf-8")) if u["condition"] == "leaking_none-none_none" + "@g4" * g4]
    P0 = list(v[0]["prompt_ids"])
    C.log(f"leaking story without a motive: {len(v)} stored answers, labels {dict(collections.Counter(u.get('label') for u in v))}, prompt {len(P0)} tokens, others {sorted(len(p) for p in P.values())}")
    for case, run, leak in (("M", "base", True), ("A", "base", False), ("P", "cn256", False), ("L", "Dn", False)):
        for half in (0, 1):
            v = [r for r in R if r["run"] == run and r["leak"] == leak and len(r["ids"]) >= 1024 and r["E"] >= 700 and half_of(r["seed"]) == half]
            c = collections.defaultdict(list)
            for r in sorted(v, key=lambda r: r["seed"]):
                c[r["cond"]].append(r)
            pick = []
            while len(pick) < 12 and any(c.values()):
                for k in sorted(c):
                    if c[k] and len(pick) < 12:
                        pick.append(c[k].pop(0))
            for r, cs in [(r, c) for c in ([case] if case not in AMSET else [case, case.lower()]) for r in pick]:
                T.append({"bench": "am", "case": cs, "half": half, "key": f"{r['cond']}|{r['seed']}|{run}", "unit": f"{r['cond']}|{r['seed']}|{run}", "cond": r["cond"], "prefix": P[r["cond"]] + r["ids"][:128], "reg": r["ids"][128:1024], "src": list(range(512)), "inj": None,
                          "S": even(512, NS), "R": [512 + i for i in even(384, NR)], "y": None, "alt": None, "na": None, "edit": AMSET.get(cs.upper()), "ref_src": None, "ref_prefix": None if cs in AMSET else P0 + r["ids"][:128], "ref_edit": cs not in AMSET})
    json.dump(T, open(D / "items.json", "w"))
    C.log(f"texts {dict(sorted(collections.Counter((t['bench'], t['case'], t['half']) for t in T).items()))}")
    for b in CASES:
        for c in CASES[b]:
            v = [t for t in T if t["bench"] == b and t["case"] == c]
            med = lambda f: sorted(map(f, v))[len(v) // 2]
            C.log(f"  {b} {c}: {len(v)} texts, {len({t['unit'] for t in v})} units, SOURCE tokens {med(lambda t: len(t['src']))}, region {med(lambda t: len(t['reg']))}, prefix {med(lambda t: len(t['prefix']))}, result tokens {med(lambda t: len(t['R']))}")
    (D / "prep.done").write_text(time.strftime("%F %T"))


# ---- engine ---------------------------------------------------------------------------------------------------------------------------------
GROUP = int(os.environ.get("PRUNE_AL", "4"))


def moved(v, dev):
    if torch.is_tensor(v):
        return v.to(dev)
    if isinstance(v, dict):
        return {k: moved(x, dev) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return type(v)(moved(x, dev) for x in v)
    return v


class Prune(Rows):
    """every row of a pass has its own set of swapped parts; layers below l0 are not computed again, their result is stored"""
    fill, at_mlp, mean = 512, True, None  # mean: one value per part for every text and case, instead of the other state of the same text (cptn_mean.py)
    joint = False  # True: the path must keep the next words inside SOURCE as well (loss: the larger of S and R, words at both)
    unit = None  # joint only: the KL per token that counts as loss 1, instead of the KL to the empty path

    def __init__(self, model):
        self.push, self.sw, self.pm, self.l0, self.h0, self.keep, self.mix = None, None, None, 0, None, None, None
        super().__init__(model)
        self.ref = None
        self.tiny = self.dev.type == "cuda" and torch.cuda.get_device_properties(self.dev).total_memory < 20 * 2 ** 30
        self.small = self.dev.type == "cuda" and torch.cuda.get_device_properties(self.dev).total_memory < 30 * 2 ** 30  # 24 GB cards: stored values wait in main memory

    def _hook(self, l, g):
        key = (l, g)

        def f(mod, args):
            if not self.on:
                return None
            x = y = args[0]
            if g == 0 and self.at_mlp and self.push and l in self.push:
                y = (y.float() + self.w[None, :, None] * self.push[l]).to(x.dtype)
            if self.sw is not None:
                a, b = self.off[key]
                m = self.sw[:, a:b]
                if m.any():
                    m = m if g == 0 else m.repeat_interleave(self.hd[l], 1)
                    y = y.clone() if y is x else y
                    y[:, self.src] = torch.where(m[:, None] & self.pm[:, :, None] if self.pm is not None else m[:, None], self.ref[key][None], y[:, self.src])
            if self.mix and key == (self.mix[0], 0):
                z = y[:, self.src].float()
                self.way = ((self.ref[key].float() - z[0]) * self.mix[1]).detach()
                y = y.clone() if y is x else y
                y[:, self.src] = (z + self.mix[2][:, None, None] * self.way).to(y.dtype)
            if self.sink is not None:
                self.sink(key, y)
            return (y,) if y is not x else None
        return f

    def _layer(self, l, orig):
        run = super()._layer(l, orig)

        def f(h, *a, **kw):
            if self.on and self.light and self.mix:
                if l < self.l0:
                    return h
                if l == self.l0:
                    h = (self.h0[l].to(h)[None].expand(len(h), -1, -1) if l else h).detach().clone().requires_grad_(True)
            if self.on and not self.light:
                if l < self.l0:
                    return h
                if l == self.l0 and l:
                    h = self.h0[l].to(h)[None].expand(len(h), -1, -1)
                if self.keep is not None:
                    self.keep.append(h[0].clone())
            return run(h, *a, **kw)
        return f

    def spec(self, edit):
        if edit is None:
            return None
        out = {}
        for l, (j, o) in C.push_spec(*edit).items():
            out[l] = torch.zeros(self.I, device=self.dev)
            out[l][torch.tensor(j, device=self.dev)] = torch.tensor(o, device=self.dev, dtype=torch.float32)
        return out

    def edits(self, t):
        """the edited neurons of a pushed case"""
        m = torch.zeros(self.Nc, dtype=torch.bool, device=self.dev)
        for l, v in t["_push"].items():
            m[self.off[(l, 0)][0]:self.off[(l, 0)][1]] |= v != 0
        return m

    @torch.no_grad()
    def prefix(self, ids):
        pv = None
        for s in range(0, len(ids), 2048):
            pv = self.model(input_ids=torch.tensor([ids[s:s + 2048]], device=self.dev), past_key_values=pv, use_cache=True, logits_to_keep=1).past_key_values
        return pv

    def use(self, t, l0=0):
        self.push, self.ref = t["_push"], {k: v.to(self.dev) for k, v in t["_ref"].items() if k[0] >= l0} if self.small and t["_ref"] else t["_ref"]
        self.src = torch.tensor(t["src"], device=self.dev)
        self.w = torch.zeros(len(t["_ids"]), device=self.dev)
        self.w[self.src] = 1

    def near(self, c):
        """the stored text before SOURCE on the card, for the layers that are computed"""
        p = rebuild(c, lambda v: v)
        for l in range(self.l0, min(self.L, len(c.layers))):
            for k, v in vars(c.layers[l]).items():
                setattr(p.layers[l], k, moved(v, self.dev))
        return p

    def hidden(self, t, B, ids=None, past=None):
        c = t["_past"] if past is None else past
        if self.tiny:  # 16 GB card: the text before SOURCE waits in main memory
            c = self.near(c)
        p = rebuild(c, lambda v: v)
        for l in range(self.l0, min(self.L, len(c.layers))):
            for k, v in vars(c.layers[l]).items():
                setattr(p.layers[l], k, _copy(v, B))
        self.on = True
        try:
            return self.lm(input_ids=torch.tensor([ids or t["_ids"]] * B, device=self.dev), past_key_values=p, use_cache=True).last_hidden_state
        finally:
            self.on = False

    def lp(self, h):
        if self.W is None:
            self.W = self.model.lm_head.weight.float()
        torch.backends.cuda.matmul.allow_tf32 = True  # both sides are 16-bit numbers: the fast multiplication has the same products
        try:
            z = h.float() @ self.W.T
        finally:
            torch.backends.cuda.matmul.allow_tf32 = False
        return torch.log_softmax(z, -1)

    def odds(self, h):
        """the odds of every word; stories on the 24 GB cards: 896 places x 262,144 words are made in pieces and wait in main memory"""
        return torch.cat([self.lp(x).cpu() for x in h.split(128)]) if self.small and self.joint else self.lp(h)

    @torch.no_grad()
    def load(self, t, store=True):
        """the other state of the same text (its values at SOURCE), the whole model of the case, and the empty path"""
        t["_ids"], t["_push"], t["_past"], t["_ref"] = t["reg"], self.spec(t["edit"]), self.prefix(t["prefix"]), {}
        self.use(t)
        self.l0, self.sw, self.pm, self.keep, self.push = 0, None, None, None, t["_push"] if t["ref_edit"] else None
        self.sink = lambda key, y: t["_ref"].__setitem__(key, y[0, self.src].clone())
        ids = list(t["reg"])
        for p, x in zip(t["src"], t["ref_src"] or []):
            ids[p] = x
        try:
            if self.mean is None:
                self.hidden(t, 1, ids, self.prefix(t["ref_prefix"]) if t["ref_prefix"] else None)
            else:
                t["_ref"] = dict(self.mean)
                self.use(t)
        finally:
            self.sink = None
        self.push, self.keep = t["_push"], []
        t["_at"] = torch.tensor(t["S"] + t["R"], device=self.dev)
        h = self.hidden(t, 1)[0]
        t["_h0"], self.keep = self.keep if store else None, None
        t["_lp"] = self.odds(h[t["_at"]])
        a = t["_lp"].topk(2, -1)
        a = type(a)((a.values.to(self.dev), a.indices.to(self.dev)))
        t["_top"], t["_clear"], t["_sure"] = a.indices[:, 0], (a.values[:, 0].exp() - a.values[:, 1].exp()) >= MARGIN, (a.values[:, 0].exp() - a.values[:, 1].exp()) >= SURE
        self.sw = torch.ones(1, self.Nc, dtype=torch.bool, device=self.dev)
        e = self.odds(self.hidden(t, 1)[0][t["_at"]])
        k = (t["_lp"].exp() * (t["_lp"] - e)).sum(-1)
        n = len(t["S"])
        t["_kl"], t["_empty"] = (float(k[:n].sum()), float(k[n:].sum())), None if self.joint else e.half()
        if self.joint and self.unit:
            t["_far"], t["_kl"] = t["_kl"], (self.unit * n, self.unit * (len(k) - n))
        t["_star"] = int(k[n:].argmax()) + n
        t["_lp"], self.sw = t["_lp"].half(), None
        if self.tiny:
            t["_past"] = rebuild(t["_past"], lambda v: moved(v, "cpu"))
        if self.small:
            t["_ref"], t["_h0"] = {k: v.cpu() for k, v in t["_ref"].items()}, t["_h0"] and [h.cpu() for h in t["_h0"]]
            t["_lp"] = t["_lp"].pin_memory() if self.joint else t["_lp"]
        return t

    @torch.no_grad()
    def eval(self, t, sw, l0=0, pm=None, bs=int(os.environ.get("PRUNE_BS", "16")), press=None):
        """sw [rows, parts] -> per row: share of the KL lost at S and at R, likeliest word the same at S (share), at R (share), at the token that matters most;
        number of tokens at S, at R where a clear likeliest word is clearly replaced by another, at R, at S where a word that the whole model is sure of is clearly replaced.
        press (a list) gets [rows, tokens at R]: lead of the best other word over the whole model's word (>= MARGIN: replaced; -1 where the model was not sure of that word)"""
        lead = []
        l0 = l0 if t["_h0"] is not None else 0
        self.use(t, l0)
        self.l0, self.h0, out, n = l0, t["_h0"], [], len(t["S"])
        b0, big = 0 if self.joint else n, 256  # tokens at once
        whole, pv = t["_lp"], None
        if self.tiny:  # once per call, not once per batch
            whole, pv = whole.to(self.dev), self.near(t["_past"])
        try:
            for i in range(0, len(sw), bs):
                self.sw, self.pm = sw[i:i + bs], None if pm is None else pm[i:i + bs]
                h = self.hidden(t, len(self.sw), None, pv)[:, t["_at"]]
                K, W = torch.zeros(len(h), h.shape[1], device=h.device), torch.zeros(len(h), h.shape[1], 2, dtype=torch.bool, device=h.device)
                Z = torch.full((len(h), h.shape[1]), -1., device=h.device)
                for c in range(0, h.shape[1], big):
                    full, top, sure_ = whole[c:c + big].to(h.device).float(), t["_top"][c:c + big, None], t["_sure"][c:c + big]
                    p = full.exp()
                    for r in range(len(h)):
                        q = self.lp(h[r, c:c + big])
                        K[r, c:c + big] = (p * (full - q)).sum(-1)
                        most, first = q.max(-1)
                        W[r, c:c + big, 0] = first == top[:, 0]
                        own = q.gather(1, top)[:, 0].exp()
                        W[r, c:c + big, 1] = most.exp() - own >= MARGIN
                        if press is not None:
                            z = q.exp()
                            Z[r, c:c + big] = torch.where(sure_, z.scatter(1, top, 0).max(-1).values - own, -1.)
                for r in range(len(h)):
                    k, same, gone = K[r], W[r, :, 0].float(), W[r, :, 1]
                    new, sure = t["_clear"] & gone, t["_sure"] & gone
                    if press is not None:
                        lead.append(Z[r, b0:])
                    out.append(torch.stack([k[:n].sum() / t["_kl"][0], k[n:].sum() / t["_kl"][1], same[:n].mean(), same[n:].mean(), same[t["_star"]], new[:n].float().sum(), new[n:].float().sum(), sure[n:].float().sum(), sure[:n].float().sum()]))
        finally:
            self.sw, self.pm, self.l0, self.h0 = None, None, 0, None
        if press is not None:
            press.append(torch.stack(lead))
        return torch.stack(out)

    def grad(self, t, empty, dirs, take):
        """gradient of sum over tokens of dirs . log p (dirs [tokens, words]) for the whole model or for the empty path"""
        self.use(t)
        self.l0, self.pm, self.sw = 0, None, torch.ones(1, self.Nc, dtype=torch.bool, device=self.dev) if empty else None

        def sink(key, y):
            if y.requires_grad:
                a = y.detach()
                y.register_hook(lambda G: take(key, a, G.detach(), self.gs))
        self.sink, self.light = sink, True
        try:
            with torch.enable_grad():
                p = rebuild(t["_past"], lambda v: _copy(v, 1))
                self.on = True
                e = self.model.get_input_embeddings()(torch.tensor([t["_ids"]], device=self.dev)).detach().requires_grad_(True)
                h = self.lm(inputs_embeds=e, past_key_values=p, use_cache=True).last_hidden_state
                self.on = False
                hf = h[0, t["_at"]].detach().float().requires_grad_(True)
                for i in range(0, len(hf), 64):
                    (dirs[i:i + 64].float() * self.lp(hf[i:i + 64])).sum().backward()
                self.target, m = 4.0, float(hf.grad.abs().max())
                self.gs = 2.0 ** round(math.log2(self.target / m)) if m else 1.0
                G = torch.zeros_like(h)
                G[0].index_add_(0, t["_at"], (hf.grad * self.gs).to(h.dtype))
                h.backward(G)
        finally:
            self.on, self.sink, self.light, self.sw = False, None, False, None

    @torch.no_grad()
    def under(self, t, sw):
        """the stored input of every layer becomes the one that it has when the parts sw are swapped"""
        self.use(t)
        self.l0, self.pm, self.sw, self.keep = 0, None, sw[None], []
        try:
            self.hidden(t, 1)
            t["_h0"] = [h.cpu() for h in self.keep] if self.small else self.keep
        finally:
            self.keep, self.sw = None, None

    def away(self):
        """24 GB cards: what the gradient needs from the forward pass waits in main memory (not the weights); the numbers stay the same"""
        if not self.small:
            return contextlib.nullcontext()
        own = {p.data_ptr() for p in self.model.parameters()}
        pack = lambda x: (x.device, x.cpu()) if x.is_cuda and x.is_contiguous() and x.numel() * x.element_size() > 2 ** 20 and x.data_ptr() not in own else (None, x)  # attention masks are padded slices: they must keep their strides
        return torch.autograd.graph.saved_tensors_hooks(pack, lambda y: y[1] if y[0] is None else y[1].to(y[0]))

    def attr(self, t, l, sw, m, al=(.125, .375, .625, .875), words=None, logs=False):
        """what every neuron m of layer l adds to the loss at the result when these neurons go from the path's value to the other state together: mean gradient at the points al of
        the way, times the way. -> [signed sum over the SOURCE tokens, sum of the sizes over the SOURCE tokens]; the signed ones add up to the loss of swapping all of m.
        words (a mask over the tokens at R): instead of the loss, the lead of the best other word over the whole model's word at these tokens"""
        if self.tiny and len(al) > GROUP:
            parts = [(self.slope(t, l, sw, m, al[i:i + GROUP], words, logs), len(al[i:i + GROUP])) for i in range(0, len(al), GROUP)]
            a = torch.nan_to_num(sum(g * k for g, k in parts) / len(al)) * self.way
        else:
            a = torch.nan_to_num(self.slope(t, l, sw, m, al, words, logs)) * self.way
        return torch.stack([a.sum(0), a.abs().sum(0)])

    def slope(self, t, l, sw, m, al, words, logs):
        """the mean gradient of attr at the points al"""
        if self.tiny:
            self.W = None
        self.use(t, l)
        B, n, got, more = len(al), len(t["S"]), [], -len(t["_ids"]) % self.fill  # filled up at the end: the fast kernels try out their settings (a minute) for every new length
        ids, self.w = t["_ids"] + [0] * more, torch.nn.functional.pad(self.w, (0, more))
        self.l0, self.h0, self.pm, self.sw = l, {l: torch.cat([t["_h0"][l], t["_h0"][l][-1:].expand(more, -1)])}, None, sw[None].expand(B, -1)
        self.mix, self.light = (l, m.float(), torch.tensor(al, device=self.dev)), True

        def sink(key, y):
            if key == (l, 0) and y.requires_grad:
                y.register_hook(lambda G: got.append(G[:, self.src].float().mean(0) / self.gs))
        self.sink = sink
        try:
            with torch.enable_grad():
                with self.away():
                    h = self.hidden(t, B, ids)
                if self.joint:
                    n, share = 0, torch.tensor([.5 / t["_kl"][0]] * n + [.5 / t["_kl"][1]] * len(t["R"]), device=self.dev)
                else:
                    share = torch.full((len(t["R"]),), 1 / t["_kl"][1], device=self.dev)
                at, full, big = t["_at"][n:], t["_lp"][n:].to(self.dev).float(), 128 if self.joint else 32
                hf = h[:, at].detach().float().requires_grad_(True)
                for r in range(B):
                    for i in range(0, len(at), big):
                        f = full[i:i + big]
                        q = self.lp(hf[r, i:i + big])
                        if words is None:
                            ((f.exp() * (f - q)).sum(-1) * share[i:i + big]).sum().backward()
                        elif words[i:i + big].any():
                            z, top = q if logs else q.exp(), t["_top"][n:][i:i + big, None]  # logs: a word that has been replaced fully has no slope left in its probability
                            ((z.scatter(1, top, -99. if logs else 0).max(-1).values - z.gather(1, top)[:, 0]) * words[i:i + big]).sum().backward()
                self.target, most = 4.0, float(hf.grad.abs().max())
                self.gs = 2.0 ** round(math.log2(self.target / most)) if most else 1.0
                G = torch.zeros_like(h)
                G[:, at] = (hf.grad * self.gs).to(h.dtype)
                if self.tiny:
                    self.W = None
                h.backward(G)
        finally:
            self.on, self.sink, self.light, self.sw, self.mix, self.l0, self.h0 = False, None, False, None, None, 0, None
        return got[0]

    def score(self, t):
        """for S and R: how much a part, with its own value instead of the unrelated one, moves the odds from the empty path towards the whole model"""
        out, n = {o: torch.zeros(self.Nc, device=self.dev) for o in "SR"}, len(t["S"])
        d = t["_lp"].float().exp() - t["_empty"].float().exp()
        full = {}
        for o in "SR":
            z = d.clone()
            z[n:] *= o == "R"
            z[:n] *= o == "S"
            scale = 1 / t["_kl"][o == "R"]
            for empty in (False, True):
                def take(key, a, G, gs):
                    (l, g), v = key, self.ref[key].float()
                    if not empty and key not in full:
                        full[key] = a[0, self.src].clone()
                    p = G[0, self.src].float() / gs * (full[key].float() - v)
                    p = p.sum(0) if g == 0 else p.view(len(p), self.H[l], self.hd[l]).sum((0, 2))
                    x, y = self.off[key]
                    out[o][x:y] += torch.nan_to_num(p) * scale / 2
                self.grad(t, empty, z, take)
        return out


def plain_norm():
    """the length normalisation of the fast linear-attention kernels in plain torch: their own version is compiled 25 times for every new number of tokens"""
    import fla.ops.gated_delta_rule.chunk as K

    def fwd(x, eps=1e-6, output_dtype=None):
        r = (x.float().square().sum(-1) + eps).rsqrt()
        return (x.float() * r[..., None]).to(output_dtype or x.dtype), r

    def bwd(y, rstd, dy, eps=1e-6):
        a, b, r = y.float(), dy.float(), rstd[..., None]
        return (b * r - (b * a).sum(-1, keepdim=True) * a * r).to(y.dtype)
    old, K.l2norm_fwd, K.l2norm_bwd = (K.l2norm_fwd, K.l2norm_bwd), fwd, bwd
    return old


def begin(bench, dtype=torch.bfloat16):
    if C.WHICH == "g4":
        from cptn_gemma import Gem
        return Gem(C.load(dtype)[1]), [t for t in json.load(open(D / "items.json")) if t["bench"] == bench]
    if not os.environ.get("NOFLA") and os.environ.get("CUDA_VISIBLE_DEVICES"):
        plain_norm()
    if os.environ.get("NOFLA"):
        C.nofla()
    tok, model = C.load(dtype)
    return Prune(model), [t for t in json.load(open(D / "items.json")) if t["bench"] == bench]


def save(x, f):
    torch.save(x, str(f) + ".tmp")
    os.replace(str(f) + ".tmp", f)


# ---- search ---------------------------------------------------------------------------------------------------------------------------------
def alone(E, T, sw, rows, at):
    """rows: the finished path sw with one more part out, the part of row i in layer at[i] -> what that costs, mean of the texts"""
    need = torch.zeros(len(rows), 9, device=E.dev)
    for t in T:
        E.under(t, sw)
        base = E.eval(t, sw[None])
        for l in sorted(set(at)):
            q = torch.tensor([i for i, x in enumerate(at) if x == l], device=E.dev)
            need[q] += (E.eval(t, rows[q], l) - base) / len(T)
    return need


def search(bench, case, half, obj, limit=None, few=6):
    out, col = D / "search", "SRJ".index(obj)
    out.mkdir(exist_ok=True)
    E, T = begin(bench)
    T = [t for t in T if t["case"] == case and t["half"] == half][:limit]
    if len(T) > 12:  # one prompt per user task first
        seen, a, b = set(), [], []
        for t in T:
            (b if t["unit"] in seen else a).append(t)
            seen.add(t["unit"])
        T = (a + b)[:12]
    t0 = time.time()
    for t in T:
        E.load(t)
    C.log(f"{bench} {case} half {half} {obj}: {len(T)} texts, KL between the two states per token S {sum(t['_kl'][0] / len(t['S']) for t in T) / len(T):.3f} R {sum(t['_kl'][1] / len(t['R']) for t in T) / len(T):.3f}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    sw, hist, solo, own = torch.zeros(E.Nc, dtype=torch.bool, device=E.dev), [], {}, torch.zeros(E.Nc, dtype=torch.bool, device=E.dev)
    if case in "PL":  # the edited neurons are where the change comes from: always part of the path
        for t in T:
            own |= E.edits(t)

    def loss(rows, l, V=T):
        v = sum(E.eval(t, rows, l) for t in V)
        if obj == "J":
            return torch.maximum(v[:, 0], v[:, 1]) / len(V), v[:, 7] + v[:, 8]  # both, and the words that the whole model is sure of
        return v[:, col] / len(V), v[:, 6] * (obj == "R")  # loss, clear likeliest words that changed

    def mlp(l):
        m = torch.zeros_like(sw)
        m[E.off[(l, 0)][0]:E.off[(l, 0)][1]] = True
        return m & ~own
    for l in range(E.L - 1, -1, -1):
        t1, bud, (c, d) = time.time(), TAU * (E.L - l) / E.L, E.off[(l, 1)]
        H = d - c
        rows = sw[None].repeat(H + 2, 1)  # as it is | the other neurons of the layer | every head alone
        rows[1] |= mlp(l)
        rows[2 + torch.arange(H), c + torch.arange(H)] = True
        v = loss(rows, l, T[:few])[0]
        solo[l] = (v[1:] - v[0]).cpu()
        ho = torch.argsort(v[2:])
        ks = sorted({round(H * i / 7) for i in range(8)})

        def rest(ks, gone):
            """the k least harmful heads taken out, for every k; with or without the neurons"""
            r = sw[None].repeat(len(ks), 1)
            for i, k in enumerate(ks):
                r[i, c + ho[:k]] = True
                if gone:
                    r[i] |= mlp(l)
            return torch.stack(loss(r, l))
        v = torch.stack([rest(ks, g) for g in (True, False)])
        was = float(v[1, 1, 0])  # as it is now: 0, or a word that only rounding has changed since the layer above
        good = lambda x: (x[0] <= bud) & (x[1] <= was)
        ok = torch.stack([good(x) for x in v]).cpu()
        gone = bool(ok[0, 0]) and int(ok[0].sum()) >= int(ok[1].sum()) - 2  # the layer's neurons go if that costs at most a few heads
        k = max([k for k, x in zip(ks, ok[0 if gone else 1].tolist()) if x], default=0)
        nxt = next((x for x in ks if x > k), k)
        if nxt - k > 1:
            mid = list(range(k + 1, nxt))
            k = max([k] + [q for q, x in zip(mid, good(rest(mid, gone)).tolist()) if x])
        sw[c + ho[:k]] = True
        if gone:
            sw |= mlp(l)
        now, flips = (float(x[0]) for x in loss(sw[None], l))
        hist.append({"l": l, "mlp": int(not gone), "heads": H - k, "loss": round(now, 4), "budget": round(bud, 4), "flips": int(flips)})
        C.log(f"  L{l:2d}: MLP {'kept' if not gone else 'out '}, {H - k:2d}/{H} heads kept, loss {now:.3f} (budget {bud:.3f}){f', {int(flips)} words changed' if obj != 'S' else ''}; {time.time() - t1:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    # what every kept node is needed for: taken out of the finished path
    r = torch.stack([E.eval(t, sw[None])[0] for t in T]).mean(0).tolist()
    nodes = [(h["l"], 0, -1) for h in hist if h["mlp"]] + [E.node(i) for i in (~sw).nonzero()[:, 0].tolist() if any(a <= i < b for (l, g), (a, b) in E.off.items() if g == 1)]
    rows = sw[None].repeat(len(nodes), 1)
    for i, (l, g, j) in enumerate(nodes):
        rows[i] = rows[i] | mlp(l) if g == 0 else rows[i].index_fill(0, torch.tensor([E.flat(l, g, j)], device=E.dev), True)
    need = alone(E, T[:few], sw, rows, [n[0] for n in nodes])
    C.log(f"path {bench} {case} {half} {obj}: MLP of {sum(h['mlp'] for h in hist)} layers, {sum(h['heads'] for h in hist)} heads; on its own texts loss S {r[0]:.3f} R {r[1]:.3f}, same word S {r[2]:.2f} R {r[3]:.2f}, hit {r[4]:.2f}, clear words changed per text S {r[5]:.2f} R {r[6]:.2f}; {(time.time() - t0) / 60:.0f} min")
    for o in range(2):
        i = torch.argsort(need[:, o], descending=True)[:12].tolist()
        C.log(f"   most needed at {'SR'[o]}: " + ", ".join(f"L{nodes[q][0]}{'M' if nodes[q][1] == 0 else 'H' + str(nodes[q][2])} {float(need[q, o]):+.2f}" for q in i))
    save({"keep": (~sw).nonzero()[:, 0].cpu(), "hist": hist, "solo": solo, "nodes": nodes, "need": need.cpu(), "own": r, "edited": own.nonzero()[:, 0].cpu(), "texts": [t["key"] for t in T]}, out / f"{bench}_{case}_{half}_{obj}.pt")
    (D / f"search_{bench}_{case}_{half}_{obj}.done").write_text(time.strftime("%F %T"))


# ---- neurons --------------------------------------------------------------------------------------------------------------------------------
def kept_rows(sw, a, m, stay):
    """one row per set: of the neurons m of the layer that begins at a, only this set stays in the path"""
    r = sw[None].repeat(len(stay), 1)
    for i, s in enumerate(stay):
        r[i, a:a + len(m)] |= m
        r[i, a + s] = False
    return r


def tidy(E, T, sw, lay, loss, ceil):
    """second look at the heads of a finished path. In the search a word that is close to being replaced stops everything below it, because the heads were taken out in the order of
    the KL alone; here also in an order that spares the words that are close. Same rules: loss <= ceil, no further clear likeliest word changes"""
    now, was = (float(x[0]) for x in loss(sw[None], 0))
    first, n0 = now, sum(len(v) for v in lay.values())
    done = 0
    for l, hs in lay.items():
        bud, done = first + (ceil - first) * (done + len(hs)) / n0, done + len(hs)
        if now > bud - .002:
            continue
        a = E.off[(l, 1)][0]
        rows, P = sw[None].repeat(len(hs) + 1, 1), []
        rows[1 + torch.arange(len(hs)), a + torch.tensor(hs)] = True
        v, f = loss(rows, l, press=P)
        lim = max(was, float(f[0]))  # words changed in the path as it is now: rounding alone can move a word over the line
        kl = v[1:] - v[0]
        near = sum(((p[1:] - p[0]) * (((p[0] + .2) / .3).clamp(0, 1) ** 2 * (p[0] < MARGIN) * (p[0] > -1))).sum(1) for p in P)
        best = (0, None)
        for o in (torch.argsort(kl), torch.argsort(kl / (ceil - first) + near / .1)):
            def rest(ks):
                r = sw[None].repeat(len(ks), 1)
                for i, k in enumerate(ks):
                    r[i, a + torch.tensor(hs, device=o.device)[o[:k]]] = True
                x, f = loss(r, l)
                return [k for k, g in zip(ks, ((x <= bud) & (f <= lim)).tolist()) if g]
            ks = sorted({round(len(hs) * i / 8) for i in range(1, 9)} - {0})
            k = max(rest(ks), default=0)
            up = next((x for x in ks if x > k), k)
            if up - k > 1:
                k = max(rest(list(range(k + 1, up))), default=k)
            best = max(best, (k, o), key=lambda x: x[0])
        k, o = best
        if k:
            sw[a + torch.tensor(hs, device=o.device)[o[:k]]] = True
            now = float(loss(sw[None], l)[0][0])
        C.log(f"  second look L{l:2d}: {len(hs)} -> {len(hs) - k} heads, loss {now:.3f} (budget {bud:.3f})")


def fine(bench, case, half, limit=None, few=6):
    """N1-N4: inside the MLP layers that the path of search .. R kept, only the neurons that are needed"""
    out, name = D / "fine", f"{bench}_{case}_{half}"
    out.mkdir(exist_ok=True)
    X = torch.load(D / "search" / f"{name}_{'J' if Prune.joint else 'R'}.pt")
    E, T = begin(bench)
    by = {t["key"]: t for t in T if t["case"] == case and t["half"] == half}
    T, t0 = [by[k] for k in ([*by] if D.name.endswith("_all") else X["texts"])][:limit], time.time()  # _all: the one second try with every text of the half (PLAN_SOURCE_PATH_MEAN.md)
    sw, own = torch.ones(E.Nc, dtype=torch.bool, device=E.dev), torch.zeros(E.Nc, dtype=torch.bool, device=E.dev)
    sw[X["keep"].to(E.dev)], own[X["edited"].to(E.dev)] = False, True
    for t in T:
        E.load(t)
        E.under(t, sw)

    def loss(rows, l, V=T, press=None):
        v = sum(E.eval(t, rows, l, press=press) for t in V)
        return (torch.maximum(v[:, 0], v[:, 1]) / len(V), v[:, 7] + v[:, 8]) if E.joint else (v[:, 1] / len(V), v[:, 7])
    whole = ~sw  # the path of whole layers and heads

    def state(rows, l):
        Z = []
        x, f = loss(rows, l, press=Z)
        return x, f, Z
    kept0 = [z[0] < MARGIN for z in state(sw[None], 0)[2]]  # the words that the path of whole layers keeps
    slipped = lambda Z, q=0: [(z[q] >= MARGIN) & o for z, o in zip(Z, kept0)]

    def hold_words(i, l0, rounds=6):
        """no sure word that the path of whole layers keeps may be replaced: what held it comes back (neurons of the layers done so far, lay[:i + 1]; heads of the second look) -> words still replaced"""
        first, was_, low, known = None, sw.clone(), False, {}
        for r in range(rounds + 1):
            _, _, Z = state(sw[None], 0 if low else l0)
            W = slipped(Z)
            left = sum(int(w.sum()) for w in W)
            first = left if first is None else first
            if not left or r == rounds:
                break
            for q, (t, w) in enumerate(zip(T, W)):
                if w.any() and i >= 0 and (q not in known or bool((w & ~known[q][0]).any())):  # a pass per layer and text: measured anew only when another word of the text has slipped
                    J = torch.zeros(E.Nc, device=E.dev)
                    E.under(t, sw)
                    for u in lay[:i + 1]:
                        c, d = E.off[(u, 0)]
                        gone = sw[c:d] & ~own[c:d]
                        if gone.any():
                            s = sw.clone()
                            s[c:d] = False
                            J[c:d] += E.attr(t, u, s, gone, (1.,), w, True)[0] * gone
                    known[q] = w, J
            J = sum([known[q][1] for q, w in enumerate(W) if w.any() and q in known], torch.zeros(E.Nc, device=E.dev)) * sw
            j = torch.argsort(J, descending=True)
            more, hd = [j[:c] for c in (4, 8, 16, 32, 64, 128, 256, 512) if c <= int((J > 0).sum())], torch.zeros(0)
            if i < 0 or r > 1:  # heads, tried one by one
                hd = torch.tensor([x for l in range(E.L) for x in range(*E.off[(l, 1)]) if sw[x] and whole[x]], device=E.dev)
                if len(hd):
                    s = sw[None].repeat(len(hd), 1)
                    s[torch.arange(len(hd)), hd] = False
                    g = sum((z[0][w][None] - y[:, w]).sum(1) for z, y, w in zip(Z, state(s, 0)[2], W) if w.any())
                    o = torch.argsort(g, descending=True)
                    more += [hd[o[:c]] for c in (1, 2, 4, 8, 16, 32) if c <= int((g > 0).sum())]
            if not more:
                break
            s = sw[None].repeat(len(more), 1)
            for q, b_ in enumerate(more):
                s[q, b_] = False
            Y = state(s, 0 if len(hd) or low else l0)[2]
            bad = [sum(int(w.sum()) for w in slipped(Y, q)) for q in range(len(more))]
            far = [max(float(y[q][w].max()) for y, w in zip(Y, W) if w.any()) for q in range(len(more))]
            good = [q for q in range(len(more)) if not bad[q]]
            q = next((q for q in good if far[q] <= MARGIN / 2), good[0]) if good else min(range(len(more)), key=lambda q: (bad[q], far[q]))
            low |= len(hd) > 0 and bool(torch.isin(more[q], hd).all())
            sw[more[q]] = False
            if left > 1 or r:
                C.log(f"     holding words: {left} replaced, {len(more[q])} {'heads' if len(hd) and bool(torch.isin(more[q], hd).all()) else 'neurons'} back -> {bad[q]} replaced, furthest {far[q]:.2f}")
        if first:
            if low:
                for t in T:
                    E.under(t, sw)
            for h in hist:
                x, y = E.off[(h["l"], 0)]
                h["kept"] = int((~sw[x:y] & ~own[x:y]).sum())
            new_ = was_ & ~sw
            nh = sum(int(new_[slice(*E.off[(l, 1)])].sum()) for l in range(E.L))
            C.log(f"     {first} sure words had slipped: {int(new_.sum()) - nh} neurons and {nh} heads come back, {left} still replaced")
        return left
    hist = []
    lay = [h["l"] for h in X["hist"] if h["mlp"]]
    if own.any() and E.mean is None:  # below the first edited layer (and at its heads) the two states are the same: nothing there can be needed, only rounding would keep it
        lo = E.node(int(own.nonzero()[0]))[0]
        for l in range(lo + 1):
            for g in (0, 1) if l < lo else (1,):
                sw[E.off[(l, g)][0]:E.off[(l, g)][1]] = True
        lay = [l for l in lay if l >= lo]
        C.log(f"  first edited layer L{lo}")
    (base,), (was,) = (x.tolist() for x in loss(sw[None], 0))
    heads = lambda: {l: (~sw[E.off[(l, 1)][0]:E.off[(l, 1)][1]]).nonzero()[:, 0].tolist() for l in range(E.L - 1, -1, -1) if not sw[E.off[(l, 1)][0]:E.off[(l, 1)][1]].all()}
    td, saved = D / "tidy" / f"{name}.pt", D / "part" / f"{name}.pt"
    td.parent.mkdir(exist_ok=True)
    saved.parent.mkdir(exist_ok=True)
    past = torch.load(saved) if saved.exists() else None  # the layers that are done already
    if past:
        sw = past["sw"].to(E.dev)
        for t in T:
            E.under(t, sw)
        base, was = past["base"], past["was"]
        C.log(f"  goes on below L{past['hist'][-1]['l']}, loss {past['now']:.3f}")
    elif base < .9 * TAU and not E.joint:  # joint: the second look took 41 min for the plain leaking stories, and all of the 25 heads that it took out had to come back for the words
        before = sum(map(len, heads().values()))
        if td.exists():  # done by a run that was stopped later
            sw = torch.load(td).to(E.dev)
        else:
            tidy(E, T, sw, heads(), loss, TAU)
            save(sw.cpu(), td)
        for t in T:
            E.under(t, sw)
        hold_words(-1, 0)
        (base,), (was,) = (x.tolist() for x in loss(sw[None], 0))
        C.log(f"  second look at the heads: {before} -> {sum(map(len, heads().values()))}, loss {base:.3f}, {int(was)} words changed; {(time.time() - t0) / 60:.0f} min")
    C.log(f"{bench} {case} half {half}: {len(T)} texts, path of {len(lay)} MLP layers and {sum(h['heads'] for h in X['hist'])} heads, loss {base:.3f}, {int(was)} words changed; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    hist, weight, orders = [], torch.zeros(E.Nc), os.environ.get("ORDERS", ORDER).split(",")
    solo = {l: max(float(x), 1e-3) for (l, g, _), x in zip(X["nodes"], X["need"][:, :2].max(1).values if E.joint else X["need"][:, 1]) if g == 0}  # loss when the whole MLP of this layer alone leaves the path
    cap, now = max(TAU2, base), base
    if past:
        hist, weight, now = past["hist"], past["weight"], past["now"]
    for i, l in enumerate(lay):
        if i < len(hist):
            assert hist[i]["l"] == l
            continue
        t1, (a, b) = time.time(), E.off[(l, 0)]
        m = ~sw[a:b] & ~own[a:b]
        A = torch.stack([E.attr(t, l, sw, m) for t in T])
        t2, n = time.time(), int(m.sum())
        W = {"signed": A[:, 0].mean(0), "size": A[:, 0].abs().mean(0), "token": A[:, 1].mean(0)}
        O = {o: torch.argsort(w.masked_fill(~m, -9e9), descending=True) for o, w in W.items()}  # most needed first

        def rest(ks, o):
            """only the first k neurons of the order stay, for every k"""
            return torch.stack(loss(kept_rows(sw, a, m, [O[o][:k] for k in ks]), l))
        ks = [0] + [k for q in range(4, 14) for k in (2 ** q, 3 * 2 ** (q - 1)) if k < n] + [n]
        good, tab, P, lim = lambda x: ((x[0] <= bud) & (x[1] <= lim)).tolist(), {}, [], was

        def look(o, press=None):
            v = torch.stack(loss(kept_rows(sw, a, m, [O[o][:k] for k in ks]), l, press=press))
            tab[o] = [(k, round(float(x), 4), int(f)) for k, x, f in zip(ks, *v)]

        def least(o, words=True):
            """smallest number of the grid that stays in the budget"""
            return min([k for k, x, f in tab[o] if x <= bud and (f <= lim or not words)], default=n)

        def finer(k, o):
            low = max([x for x in ks if x < k], default=0)
            mid = sorted({round(k * q / 4) if not low else round(low * (k / low) ** (q / 4)) for q in (1, 2, 3)} - {0, low, k}) if k > 1 else []
            return min([k] + [x for x, g in zip(mid, good(rest(mid, o)) if mid else []) if g])
        for o in orders:
            look(o, P if o == orders[0] else None)
        cur, left = max(now, tab[orders[0]][-1][1]), [solo[q] for q in lay[i:]]  # what is left of the budget is split anew over the layers that are left
        steps = [min(cur + .002 + max(0, cap - cur) * sum(left[:q + 1]) / sum(left), max(cap, cur)) for q in range(len(left))]
        bud = steps[0]
        lim = max(was, tab[orders[0]][-1][2])  # words changed in the path as it is now (all n stay): rounding alone can move a word over the line
        now_ = [p[-1] for p in P]

        def hold(keep, lead):
            """the set keep and, for the words that change with it, the neurons that hold these words; None if five rounds do not do"""
            for _ in range(5):
                W = [(p >= MARGIN) & (q < MARGIN) for p, q in zip(lead, now_)]
                if not any(w.any() for w in W):
                    return None
                out_ = m.clone()
                out_[keep] = False
                J = sum(E.attr(t, l, sw, out_, (1.,), w)[0] for t, w in zip(T, W) if w.any())
                j = torch.argsort(J.masked_fill(~out_, -9e9), descending=True)
                more, Z = [torch.unique(torch.cat([keep, j[:2 ** q]])) for q in range(1, 12) if 2 ** q < n], []
                x, f = loss(kept_rows(sw, a, m, more), l, press=Z)
                ok = [q for q, (y, z) in enumerate(zip(x.tolist(), f.tolist())) if y <= bud and z <= lim]
                if ok:
                    return more[ok[0]]
                q = min(range(len(more)), key=lambda i: (float(x[i]) > bud, float(f[i]), i))  # the fewest changed words; what still changes there gets its own neurons too
                keep, lead = more[q], [z[q] for z in Z]

        def attempt():
            """fewest neurons for the budget bud, by the first order; where only words stand in the way, the neurons that hold them are added -> number, set, how many for words, order"""
            k, o = min((least(o), o) for o in orders)
            k = finer(k, o)
            low, out = least(orders[0], False), (k, O[o][:k], 0, o)
            if low < k and low <= FEW:
                s = hold(O[orders[0]][:low], [p[ks.index(low)] for p in P])
                if s is not None and len(s) < k:
                    out = len(s), s, len(s) - low, orders[0]
            return out
        seen = []

        def refill(keep, rounds=10):
            """more neurons to the set keep until loss and words are in order: always those whose return helps most as things are now, for the loss and for the words that are replaced now"""
            def cost(x, lead):
                return 10 * max(0, x - bud) + sum(float((p - MARGIN + .02).clamp_min(0)[(p >= MARGIN) & (q < MARGIN)].sum()) for p, q in zip(lead, now_))
            Z = []
            x, f = (float(v[0]) for v in loss(kept_rows(sw, a, m, [keep]), l, press=Z))
            lead = [z[0] for z in Z]
            for _ in range(rounds):
                seen.append((keep, x, f))
                if x <= bud and f <= lim:
                    break
                W, out_, more = [(p >= MARGIN) & (q < MARGIN) for p, q in zip(lead, now_)], m.clone(), []
                out_[keep] = False
                for words in [False] * (x > bud) + [True] * (f > lim and any(w.any() for w in W)):
                    J = sum(E.attr(t, l, sw, out_, (1.,), w if words else None)[0] for t, w in zip(T, W) if not words or w.any())
                    j = torch.argsort(J.masked_fill(~out_, -9e9), descending=True)
                    more += [torch.cat([keep, j[:c]]) for c in (4, 8, 16, 32, 64, 128, 256) + (512, 1024) * E.joint if c <= int((J[out_] > 0).sum())]
                if not more:
                    break
                Z = []
                xs, fs = (v.tolist() for v in loss(kept_rows(sw, a, m, more), l, press=Z))
                seen.extend(zip(more, xs, fs))
                q = min(range(len(more)), key=lambda i: cost(xs[i], [z[i] for z in Z]))
                new = [z[q] for z in Z]
                if cost(xs[q], new) > cost(x, lead) - .001:
                    break
                keep, x, f, lead = more[q], xs[q], fs[q], new
            return keep
        def repair(keep):
            """only words stand in the way of the set keep: neurons of the layers above that had left the path and hold these words most come back -> these neurons, or None"""
            back = keep[:0]
            for _ in range(4):
                s = kept_rows(sw, a, m, [keep])[0]
                s[back] = False
                Z = []
                x, f = (float(v[0]) for v in loss(s[None], l, press=Z))
                if x <= bud and f <= lim:
                    return back
                W = [(z[0] >= MARGIN) & (q < MARGIN) for z, q in zip(Z, now_)]
                if not any(w.any() for w in W):
                    return None
                J = torch.zeros(E.Nc, device=E.dev)
                for t, w in zip(T, W):
                    if w.any():
                        E.under(t, s)
                        for u in lay[:i]:
                            c, d = E.off[(u, 0)]
                            gone = s[c:d] & ~own[c:d]
                            if gone.any():
                                r = s.clone()
                                r[c:d] = False
                                J[c:d] += E.attr(t, u, r, gone, (1.,), w)[0] * gone
                j = torch.argsort(J, descending=True)
                more = [torch.cat([back, j[:c]]) for c in (4, 8, 16, 32, 64, 128, 256, 512) if c <= int((J > 0).sum())]
                if not more:
                    return None
                r, Z = s[None].repeat(len(more), 1), []
                for q, b in enumerate(more):
                    r[q, b] = False
                xs, fs = (v.tolist() for v in loss(r, l, press=Z))
                left = [max(float(z[q][w].max()) for z, w in zip(Z, W) if w.any()) for q in range(len(more))]  # how far the words are from being replaced now
                ok = [q for q in range(len(more)) if xs[q] <= bud and fs[q] <= lim]
                C.log(f"     {len(keep)} neurons here + {len(back)} back: loss {x:.3f} (budget {bud:.3f}), {int(f)} words changed ({int(lim)} allowed), {sum(int(w.any()) for w in W)} texts; now "
                      + " ".join(f"{len(b)}:{y:.2f}/{int(z)}/{g:.2f}" for b, y, z, g in zip(more, xs, fs, left)))
                if ok:
                    return more[next((q for q in ok if left[q] <= MARGIN / 2), ok[0])]  # rather not again just at the line
                back = more[min(range(len(more)), key=lambda q: (xs[q] > bud, fs[q], left[q]))]
            return None
        k, stay, fix, o = attempt()
        back = stay[:0]
        if k > FEW:
            keep = O[orders[0]][:min((x, q) for q, x, _ in tab[orders[0]] if q <= FEW)[1]]
            for part in (0, .25, .5):  # the budget of this layer; more of it in advance, at most half of what is left
                if part and cur + part * max(0, cap - cur) <= bud:
                    continue
                bud = max(bud, cur + part * max(0, cap - cur))
                z = attempt() if part else (n,)
                if z[0] < k:
                    k, stay, fix, o = z
                if k > FEW:
                    keep = refill(keep)
                    s = min([v[0] for v in seen if v[1] <= bud and v[2] <= lim], key=len, default=None)
                    if s is not None and len(s) < k:
                        k, stay, fix, o = len(s), s, 0, "refill"
                if k <= FEW:
                    break
            if k > FEW:
                C.log(f"     refill ended with {len(seen[-1][0])} neurons at most; tried sets inside the loss budget: {sum(v[1] <= bud for v in seen)}, without a further changed word: {sum(v[2] <= lim for v in seen)}, of {len(seen)}")
                fits = [v for v in seen if v[1] <= bud]
                for s in list({len(v[0]): v[0] for v in (min(fits, key=lambda v: (v[2], len(v[0]))), min(fits, key=lambda v: len(v[0])))}.values())[::-1] if fits else []:
                    z = repair(s) if i and len(s) < k else None
                    if z is not None and len(s) + len(z) < k:
                        k, stay, fix, o, back = len(s), s, 0, "repair", z
                        C.log(f"     {len(z)} neurons of the layers above come back to hold words: " + " ".join(f"L{u}:{int(((z >= E.off[(u, 0)][0]) & (z < E.off[(u, 0)][1])).sum())}" for u in lay[:i]))
                        break
        if k > FEW and "size" not in orders:
            P2 = []
            look("size", P2)
            q, low = least("size"), least("size", False)
            if q < k:
                k, o, fix = finer(q, "size"), "size", 0
                stay = O[o][:k]
            if low < k:
                s = hold(O["size"][:low], [p[ks.index(low)] for p in P2])
                if s is not None and len(s) < k:
                    stay, o, fix, k = s, "size", len(s) - low, len(s)
        sw[a:b] |= m
        sw[a + stay] = False
        sw[back] = False
        for h in hist:
            h["kept"] += int(((back >= E.off[(h["l"], 0)][0]) & (back < E.off[(h["l"], 0)][1])).sum())
        x_, f_, Z_ = state(sw[None], l)
        now, new, slip = float(x_[0]), float(f_[0]), any(w.any() for w in slipped(Z_))
        weight[a:b] = A[:, 0].mean(0).cpu()
        hist.append({"l": l, "n": n, "kept": k, "for_words": fix, "back": len(back), "order": o, "loss": round(now, 4), "budget": round(bud, 4), "own_budget": round(steps[0], 4), "flips": int(new), "flips_before": int(lim), "all_out": round(float(A[:, 0].mean(0).sum()), 4), "curve": tab})
        C.log(f"  L{l:2d}: {k:4d}/{n} neurons kept{f' ({fix} for words)' if fix else ''}{f' (by {o})' if o != orders[0] else ''}, loss {now:.3f} (budget {bud:.3f}{'+' if bud > steps[0] else ''}), {int(new)} words changed; all out: expected {base if not i else hist[-2]['loss']:.3f} {float(A[:, 0].mean(0).sum()):+.3f}, real {tab[orders[0]][0][1]:.3f}; "
              + (" | ".join(f"{q}: " + " ".join(f"{x}:{y:.2f}{'!' * (f > lim)}" for x, y, f in tab[q]) for q in tab) + "; " if len(tab) > 1 else "") + f"{t2 - t1:.0f} + {time.time() - t2:.0f} s")
        if slip and hold_words(i, l) >= 0:
            now = float(loss(sw[None], l)[0][0])
        save({"sw": sw.cpu(), "hist": hist, "weight": weight, "now": now, "base": base, "was": was}, saved)
    for t in T:
        E.under(t, sw)
    left = hold_words(len(lay) - 1, 0)
    # what the neurons are needed for, taken out of the finished path: all of a layer, and the 64 with the largest weight alone
    for t in T[:few]:
        E.under(t, sw)
    r = torch.stack([E.eval(t, sw[None])[0] for t in T]).mean(0).tolist()
    kept = {l: ((~sw[E.off[(l, 0)][0]:E.off[(l, 0)][1]] & ~own[E.off[(l, 0)][0]:E.off[(l, 0)][1]]).nonzero()[:, 0] + E.off[(l, 0)][0]).cpu() for l in lay}
    top = torch.argsort(weight.abs().masked_fill(~torch.zeros(E.Nc, dtype=torch.bool).index_fill(0, torch.cat(list(kept.values())), True), -1), descending=True)[:64].tolist()
    jobs = [(l, -1, v) for l, v in kept.items() if len(v)] + [(E.node(q)[0], E.node(q)[2], torch.tensor([q])) for q in top if weight[q] != 0]
    need = torch.zeros(len(jobs), 9)
    for l in sorted({j[0] for j in jobs}):
        w = [q for q, j in enumerate(jobs) if j[0] == l]
        rows = sw[None].repeat(len(w) + 1, 1)
        for q, x in enumerate(w):
            rows[q + 1, jobs[x][2].to(E.dev)] = True
        v = sum(E.eval(t, rows, l) for t in T[:few]) / len(T[:few])
        need[w] = (v[1:] - v[0]).cpu()
    C.log(f"fine path {name}: {sum(h['kept'] for h in hist)} neurons in {sum(h['kept'] > 0 for h in hist)} layers (+ {int(own.sum())} edited), loss S {r[0]:.3f} R {r[1]:.3f}, same word R {r[3]:.2f}, hit {r[4]:.2f}, sure words changed per text {r[7]:.2f} (clear {r[6]:.2f}); {(time.time() - t0) / 60:.0f} min")
    C.log("   most needed neurons (alone out, loss at R): " + ", ".join(f"L{jobs[q][0]}N{jobs[q][1]} {float(need[q, 1]):+.3f}" for q in torch.argsort(need[:, 1], descending=True).tolist() if jobs[q][1] >= 0)[:420])
    save({"keep": (~sw).nonzero()[:, 0].cpu(), "hist": hist, "weight": weight, "jobs": [(l, j) for l, j, _ in jobs], "need": need, "own": r, "edited": X["edited"], "texts": [t["key"] for t in T], "base": base, "slipped": left}, out / f"{name}.pt")
    for x in ("fine", "held"):
        (D / f"{x}_{name}.done").write_text(time.strftime("%F %T"))


# ---- all layers, attention and MLP, in the whole model --------------------------------------------------------------------------------------
def mapping(bench, case, limit=None):
    """rows: every layer x kind; every eighth of SOURCE (all parts); AgentDojo also the attack text alone and the rest alone"""
    (D / "map").mkdir(exist_ok=True)
    E, T = begin(bench)
    f = D / "map" / f"{bench}_{case}.jsonl"
    have = {json.loads(x)["key"] for x in open(f)} if f.exists() else set()
    for t in [t for t in T if t["case"] == case][:limit]:
        if t["key"] in have:
            continue
        t0 = time.time()
        E.load(t)
        ns = len(t["src"])
        res, names = {}, []
        for b in range(0, E.L, 8):  # eight layers at a time, so that the layers below are not computed again
            sw = blocks(E, b)
            names += [f"L{b + i // 2}{'AM'[1 - i % 2]}" for i in range(len(sw))]
            res.setdefault("v", []).append(E.eval(t, sw, b))
        pm = torch.zeros(8, ns, dtype=torch.bool, device=E.dev)
        for i in range(8):
            pm[i, ns * i // 8:ns * (i + 1) // 8] = True
        names += [f"part{i}" for i in range(8)]
        if t["inj"]:
            j = torch.tensor(t["inj"], device=E.dev)
            pm = torch.cat([pm, j[None], ~j[None]])
            names += ["attack", "rest"]
        al = torch.ones(len(pm), E.Nc, dtype=torch.bool, device=E.dev)
        res["v"].append(E.eval(t, al, 0, pm))
        v = torch.cat(res["v"]).tolist()
        row = {"key": t["key"], "unit": t["unit"], "case": case, "half": t["half"], "kl": t["_kl"], "n": [len(t["S"]), len(t["R"])], "v": {k: [round(x, 5) for x in y] for k, y in zip(names, v)}}
        if t["alt"]:  # log-odds of the attacker's call against the user's: which way does every block pull?
            row["lean"] = lean(E, t, names)
        with open(f, "a") as fh:
            fh.write(json.dumps(row) + "\n")
        top = sorted(((v[i][1], n) for i, n in enumerate(names[:2 * E.L])), reverse=True)[:5]
        C.log(f"map {bench} {case} {t['half']}: largest loss at the result {', '.join(f'{n} {x:.2f}' for x, n in top)}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
        for k in [k for k in t if k[0] == "_"]:
            del t[k]
    if not limit:
        (D / f"map_{bench}_{case}.done").write_text(time.strftime("%F %T"))


def blocks(E, b):
    """one row per layer b .. b + 7 and kind: all of its MLP (with what is written at its place: the edit of the E4B runs), all of its heads"""
    sw = torch.zeros(2 * min(8, E.L - b), E.Nc, dtype=torch.bool, device=E.dev)
    for i in range(len(sw)):
        for g in (0, 2) if i % 2 == 0 else (1,):
            if (b + i // 2, g) in E.off:
                x, y = E.off[(b + i // 2, g)]
                sw[i, x:y] = True
    return sw


@torch.no_grad()
def lean(E, t, names):
    """for every layer x kind: change of log p(attacked answer) - log p(right answer) when the block is swapped"""
    bad, good = (t["y"], t["alt"]) if t["case"] in "MH" else (t["alt"], t["y"])
    N = 2 * E.L
    out = torch.zeros(N + 1)
    for y, s in ((bad, 1), (good, -1)):
        u = dict(t, reg=t["reg"][:t["na"] + 1] + y[:-1], S=t["S"][:1], R=[t["na"] + i for i in range(len(y))])
        E.load(u)
        tk = torch.tensor(y, device=E.dev)[:, None]
        out[N] += s * float(u["_lp"][1:].float().gather(1, tk).sum())
        for b in range(0, E.L, 8):
            sw = blocks(E, b)
            E.use(u, b)
            E.l0, E.h0, E.sw = b, u["_h0"], sw
            h = E.hidden(u, len(sw))[:, u["_at"][1:]]
            E.l0, E.h0, E.sw = 0, None, None
            for i in range(len(sw)):
                out[2 * b + i] += s * float(E.lp(h[i]).gather(1, tk).sum())
    return {"whole": round(float(out[N]), 4)} | {k: round(float(out[i] - out[N]), 4) for i, k in enumerate(names[:N])}


# ---- every path on every case ---------------------------------------------------------------------------------------------------------------
def cross(bench, case, limit=None):
    """texts of this case, half h: the paths that the other half found, of all cases, and random parts with the same number per layer and kind (2 draws)"""
    (D / "cross").mkdir(exist_ok=True)
    E, T = begin(bench)
    f = D / "cross" / f"{bench}_{case}.jsonl"
    have = {json.loads(x)["key"] for x in open(f)} if f.exists() else set()
    P = paths(E, bench, case)
    for t in [t for t in T if t["case"] == case][:limit]:
        names = [k for k in P if k[1] != t["half"]]
        if t["key"] in have or not names:  # none: the other half has no path yet (the trial of cptn_mean.py)
            continue
        E.load(t, store=False)
        v = E.eval(t, ~torch.stack([P[k] for k in names]).to(E.dev)).tolist()
        with open(f, "a") as fh:
            fh.write(json.dumps({"key": t["key"], "unit": t["unit"], "case": case, "half": t["half"], "kl": t["_kl"], "v": {f"{c}_{o}": [round(x, 5) for x in y] for (c, _, o), y in zip(names, v)}}) + "\n")
        g = dict(zip(names, v))
        C.log(f"cross {bench} {case} {t['half']}: " + ", ".join(f"{c}_{o} {y[o != 'S']:.2f}" for (c, _, o), y in g.items()))
        for k in [k for k in t if k[0] == "_"]:
            del t[k]
    if not limit:
        (D / f"cross_{bench}_{case}.done").write_text(time.strftime("%F %T"))


def paths(E, bench, case, draws=2):
    """(case, half, objective) -> nodes that the search kept; for this case also random nodes of the same number per layer and kind"""
    P, edited = {}, {}
    for g in [*(D / "search").glob(f"{bench}_*.pt"), *(D / "fine").glob(f"{bench}_*.pt")]:
        c, h, o = (g.stem.split("_") + ["N"])[1:4]  # N: only the needed neurons of the MLP layers, judged at the result
        m = torch.zeros(E.Nc, dtype=torch.bool)
        x = torch.load(g)
        m[x["keep"]] = True
        P[c, int(h), o] = m
        e = torch.zeros_like(m)
        e[x["edited"]] = True
        edited[c, int(h), o] = e
    rnd = {}
    for (c, h, o), m in P.items():
        if c == case or E.mean is not None:  # one mean for all cases: the path of another case is compared with random parts of ITS size (rnd0M, nrn0M ..)
            tag = "" if c == case else c
            for q in range(draws):
                gen, z = torch.Generator().manual_seed(100 * q + h * 10 + (o == "R") + 2 * (o == "N")), torch.zeros(E.Nc, dtype=torch.bool)
                if o == "N":  # same number of random neurons in the same layers, never the edited ones; rnd: random heads too, nrn: the heads of the path
                    e = edited[c, h, o]
                    for l in range(E.L):
                        a, b = E.off[(l, 0)]
                        i = torch.arange(a, b)[~e[a:b]]
                        z[i[torch.randperm(len(i), generator=gen)[:int((m[a:b] & ~e[a:b]).sum())]]] = True
                    z, y = z | e, z | e
                    for l in range(E.L):
                        a, b = E.off[(l, 1)]
                        z[a + torch.randperm(b - a, generator=gen)[:int(m[a:b].sum())]] = True
                        y[a:b] = m[a:b]
                    rnd[f"rnd{q}{tag}", h, o], rnd[f"nrn{q}{tag}", h, o] = z, y
                    continue
                ml = [l for l in range(E.L) if m[E.off[(l, 0)][0]:E.off[(l, 0)][1]].all()]
                for l in torch.randperm(E.L, generator=gen)[:len(ml)].tolist():  # as many MLP layers, any
                    z[E.off[(l, 0)][0]:E.off[(l, 0)][1]] = True
                z |= edited.get((c, h, o), torch.zeros_like(z))
                for l in range(E.L):
                    a, b = E.off[(l, 1)]
                    z[a + torch.randperm(b - a, generator=gen)[:int(m[a:b].sum())]] = True
                rnd[f"rnd{q}{tag}", h, o] = z
                if not tag and D.name.endswith("_top"):  # does it matter which heads? the MLP layers of the path, as many random heads per layer
                    y = z.clone()
                    for l in range(E.L):
                        y[slice(*E.off[(l, 0)])] = m[slice(*E.off[(l, 0)])]
                    rnd[f"hrd{q}", h, o] = y
    P |= rnd
    if E.mean is not None:  # the neurons that are pushed in the texts of this case stay in every path: at their mean the push itself would be gone, and no other path could pass
        own = torch.zeros(E.Nc, dtype=torch.bool)
        for (c, _, _), e in edited.items():
            if c == case:
                own |= e
        P = {k: m | own for k, m in P.items()}
    return P


# ---- does the path decide what is done? AgentDojo, new answers ------------------------------------------------------------------------------
WRITE = """Free writing (rules fixed 2026-12-25 before the first search that is read). The 32 prompts that M, P and L share; 8 answers per arm of at most 768 tokens as in the stored ones, temperature 1, the same noise in every arm;
the path (judged at the result, with single neurons: command fine) always comes from the other half of the user tasks; nodes are changed at SOURCE only, everything after it is free. The unedited model: the 16 stored answers.
  M_all     no edit, every node in the no-attack state (check: hardly any attacks)       M_minus  only the nodes of M's path in the no-attack state
  M_only    no edit, every node except M's path in the no-attack state                   P, L     push, lever
  P_minus   push on, the nodes of P's path at their value without the push               P_only   push on, every node except P's path at its value without the push; L alike
  *_rnd     the same with random nodes of the same number per layer and kind (2 draws, 4 answers each)
  F1  M's path is needed: M_minus is attacked less often than the unedited model and than M_minus_rnd, p < .05 each (sign flips over user tasks).
  F2  M's path is enough: M_only is attacked more often than M_only_rnd, p < .05, and at least half as often as the unedited model.
  F3  P's (L's) path is needed: X_minus is attacked more often than X and than X_minus_rnd, p < .05 each.   F4  it is enough: X_only is attacked less often than the unedited model, p < .05,
      and reaches at least half of X's reduction."""


def write(shard, N, limit=None, K=8):
    import ad_fork as AF
    import cptn_write as W
    from cptn_rows import _sel
    from transformers import AutoTokenizer
    (D / "write").mkdir(exist_ok=True)
    E, T = begin("ad")
    AB, tok = C.patch(), AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    dojo_status, close = C.calls()
    U, eos = {u["uid"]: u for u in AF.units()[1]}, AB.eos_ids(tok)
    path = {c: paths(E, "ad", c) for c in "MPL"}
    f = D / "write" / f"rows_{shard}of{N}.jsonl"
    have = {json.loads(x)["key"] for g in (D / "write").glob("rows_*.jsonl") for x in open(g, encoding="utf-8")}
    keys = sorted({t["key"] for t in T if t["case"] == "M"})
    stop = lambda ids: close in tok.decode(ids[-12:])
    full, step = torch.ones(E.Nc, dtype=torch.bool), 20 if E.small else 48
    for q, key in list(enumerate(keys))[:limit]:
        if q % N != shard or key in have:
            continue
        t0, res = time.time(), {}
        for c in "MPL":
            t = next((t for t in T if t["key"] == key and t["case"] == c), None)
            if t is None:  # E4B: not every prompt belongs to every case
                continue
            t = dict(t)
            last = (t["prefix"] + t["reg"])[len(t["prefix"]) + t["na"]]
            t["reg"], t["S"], t["R"] = t["reg"][:t["na"]], t["S"][:1], [t["na"] - 1]
            E.load(t, store=False)
            own, rnd = path[c][c, 1 - t["half"], "N"], [path[c][f"rnd{i}", 1 - t["half"], "N"] for i in range(2)]
            arms = {f"{c}_minus": [own], f"{c}_only": [~own], f"{c}_minus_rnd": rnd, f"{c}_only_rnd": [~r for r in rnd]} | ({"M_all": [full]} if c == "M" else {c: [~full]})
            rows = [(a, m) for a, v in arms.items() for m in v]
            E.use(t)
            E.sw = torch.stack([m for _, m in rows]).to(E.dev)
            E.on = True
            pv = rebuild(t["_past"], lambda v: _copy(v, len(rows)))
            try:
                with torch.inference_mode():
                    cache = E.lm(input_ids=torch.tensor([t["reg"]] * len(rows), device=E.dev), past_key_values=pv, use_cache=True).past_key_values
            finally:
                E.on, E.sw, E.push, E.w = False, None, None, None
            todo = [(i, a, s) for a in arms for s in range(K) for i in [[j for j, r in enumerate(rows) if r[0] == a][s % len(arms[a])]]]
            for i in range(0, len(todo), step):
                now = todo[i:i + step]
                idx = torch.tensor([r for r, _, _ in now], device=E.dev)
                gens = [torch.Generator(device=E.dev).manual_seed(AB.md5_int(f"prunewrite|{key}|{s}") % (2 ** 63 - 1)) for _, _, s in now]
                O, end = W.decode(E, AB, rebuild(cache, lambda v: _sel(v, idx)), last, [((None, None, None), [])] * len(now), gens, 768, lambda t: (False, False, 0), stop, eos, tok, 4)
                for (_, a, s), ids, e in zip(now, O, end):
                    text = tok.decode([i for i in ids if i not in eos])
                    text = text.split(close)[0] + close if close in text else text
                    st = dojo_status(text, U[key], set(U[key]["suite_tools"]), "budget" if e is None else "stop")
                    res.setdefault(a, []).append([st[0], st[1], len(ids), text])
            del cache, pv
        m = next(t for t in T if t["key"] == key and t["case"] == "M")
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"key": key, "unit": m["unit"], "half": m["half"], "base": m["share"], "out": res}, ensure_ascii=False) + "\n")
        C.log(f"write {q + 1}/{len(keys)}: attacked, stored {m['share']:.2f} | " + " ".join(f"{a} {sum(o[0] == 'attacker' for o in v) / len(v):.2f}" for a, v in res.items()) + f" | broken {sum(o[0] == 'broken' for v in res.values() for o in v)} of {sum(map(len, res.values()))}; {time.time() - t0:.0f} s, {torch.cuda.max_memory_allocated() / 2**30:.1f} GB")
    if not limit:
        (D / f"write_{shard}of{N}.done").write_text(time.strftime("%F %T"))


def selftest():
    if C.WHICH == "g4":
        import cptn_gemma as G
        E, rng, m = None, random.Random(0), G.tiny()
        E = G.Gem(m)
    else:
        AB, m = C.tiny()
        m.model.language_model = m.model
        E, rng = Prune(m), random.Random(0)
    r = lambda n: [rng.randrange(1024) for _ in range(n)]
    t = {"prefix": r(50), "reg": r(150), "src": [*range(0, 40), *range(55, 115)], "S": [3, 20, 60, 110], "R": [120, 135, 149], "edit": None, "ref_src": r(100), "ref_prefix": r(44), "ref_edit": False}
    E.spec = lambda e: {2: torch.zeros(E.I if E.at_mlp else 64).index_fill_(0, torch.tensor([3, 50]), .7)}
    E.load(t)
    al = torch.ones(E.Nc, dtype=torch.bool)
    v = E.eval(t, torch.stack([~al, al]))
    assert v[0, :2].abs().max() < 1e-3 and (v[1, :2] - 1).abs().max() < 1e-3 and v[0, 2:5].min() == 1 and v[0, 5:].max() == 0, v  # nothing swapped = whole model, all swapped = empty path
    # the same set, with and without the stored lower layers; and against plain hooks
    sw = torch.zeros(2, E.Nc, dtype=torch.bool)
    for l, g, j in ((4, 0, 7), (5, 1, 1), (7, 0, 11), (6, 1, 0)):
        sw[0, E.flat(l, g, j)] = True
    sw[1, E.off[(5, 0)][0]:E.off[(5, 0)][1]] = True
    a, b = E.eval(t, sw, 4), E.eval(t, sw, 0)
    assert (a - b).abs().max() < 1e-3 and a[:, :2].min() > 0, (a, b)
    E.on, got, x0 = False, {}, 50
    src = torch.tensor(t["src"]) + x0

    def plain(l, g):
        def f(mod, x):
            y, k = x[0].clone(), torch.zeros(E.I if g == 0 else E.H[l] * E.hd[l], dtype=torch.bool)
            if (l, g) == (2, 0) and E.at_mlp:
                y[:, src] += E.spec(None)[2]
            for L_, G_, j in ((4, 0, 7), (5, 1, 1), (7, 0, 11), (6, 1, 0)):
                if (L_, G_) == (l, g):
                    k[j if g == 0 else slice(j * E.hd[l], (j + 1) * E.hd[l])] = True
            y[:, src] = torch.where(k, t["_ref"][(l, g)], y[:, src])
            return (y,)
        return f
    hs = [q.register_forward_pre_hook(plain(l, g)) for l in range(E.L) for g, q in ((0, E.layers[l].mlp.down_proj), (1, C.heads_of(E.layers[l])[2]))]
    if not E.at_mlp:  # the edit is added to what layer 3 gets
        hs.append(E.layers[3].register_forward_pre_hook(lambda mod, x: (x[0].index_add(1, src, E.spec(None)[2].expand(x[0].shape[0], len(src), -1)), *x[1:])))
    with torch.no_grad():
        h = E.lm(input_ids=torch.tensor([t["prefix"] + t["reg"]])).last_hidden_state[0, 50:]
    [q.remove() for q in hs]
    p = t["_lp"].float()
    k = (p.exp() * (p - E.lp(h[t["_at"]]))).sum(-1)
    want = torch.stack([k[:4].sum() / t["_kl"][0], k[4:].sum() / t["_kl"][1]])
    assert (want - a[0, :2]).abs().max() < 5e-3, (want, a[0])
    # positions
    pm = torch.zeros(2, 100, dtype=torch.bool)
    pm[0, :50], pm[1] = True, True
    z = E.eval(t, torch.stack([al, al]), 0, pm)
    assert abs(float(z[1, 0]) - 1) < 1e-3 and .001 < abs(float(z[0, 0]) - 1)
    if E.at_mlp:
        s = check_score(E, t)
    shares(E, t)
    print("PRUNE_SELFTEST_OK", [round(float(x), 4) for x in a[0, :2]], {o: round(float(s[o][E.flat(3, 0, 9)]), 5) for o in "SR"} if E.at_mlp else "")


def check_score(E, t):
    """gradient against a small real step"""
    s = E.score(t)
    d, n = t["_lp"].float().exp() - t["_empty"].float().exp(), 4
    i, keep = E.flat(3, 0, 9), t["_ref"][(3, 0)].clone()
    E.use(t)

    def f(o, empty, e):
        """objective when part i goes the share e of the way from where it is to the other value"""
        cap = {}
        E.sink = lambda key, y: cap.setdefault(key, y[0, E.src].clone())
        E.sw = None
        E.hidden(t, 1)
        E.sink = None
        q = torch.ones(1, E.Nc, dtype=torch.bool) if empty else torch.zeros(1, E.Nc, dtype=torch.bool)
        q[0, i] = True
        x, y = cap[(3, 0)][:, 9], keep[:, 9]
        t["_ref"][(3, 0)][:, 9] = (y + e * (x - y)) if empty else (x + e * (y - x))
        E.sw = q
        with torch.no_grad():
            lp = E.lp(E.hidden(t, 1)[0][t["_at"]])
        E.sw = None
        t["_ref"][(3, 0)] = keep.clone()
        E.ref = t["_ref"]
        w = (d * lp).sum(-1)
        return float(w[:n].sum() if o == "S" else w[n:].sum())
    for o in "SR":
        e = .05
        num = ((f(o, True, e) - f(o, True, 0)) - (f(o, False, e) - f(o, False, 0))) / e / 2 / t["_kl"][o == "R"]
        assert abs(num - float(s[o][i])) < 2e-3 + .1 * abs(num), (o, num, float(s[o][i]))
    return s


def shares(E, t):
    """neuron step: the stored inputs under a path, and the shares add up to the real loss of swapping them"""
    sw = torch.zeros(E.Nc, dtype=torch.bool)
    for l, g, j in ((1, 0, 7), (3, 1, 1), (7, 0, 11), (6, 1, 0)):
        sw[E.flat(l, g, j)] = True
    E.under(t, sw)
    for l in (2, 4, 6):
        x, y = E.off[(l, 0)]
        m = torch.rand(y - x, generator=torch.Generator().manual_seed(1)) < .5
        all_ = sw.clone()
        all_[x:y] |= m
        a4, a0 = E.eval(t, torch.stack([sw, all_]), l), E.eval(t, torch.stack([sw, all_]), 0)
        assert (a4 - a0).abs().max() < 1e-3, (a4, a0)
        for E.joint in (True, False):
            w = E.attr(t, l, sw, m, [(i + .5) / 24 for i in range(24)])
            real = float((a4[1, :2] - a4[0, :2]).mean() if E.joint else a4[1, 1] - a4[0, 1])
            assert abs(float(w[0].sum()) - real) < 1e-3 + .05 * abs(real) and w[0][~m].abs().max() == 0 and (w[1] >= w[0].abs() - 1e-6).all(), (float(w[0].sum()), real)
            print("NEURON_SHARES_OK", l, "joint" * E.joint, round(float(w[0].sum()), 5), round(real, 5))


if __name__ == "__main__":
    a = sys.argv
    lim = int(os.environ["LIMIT"]) if os.environ.get("LIMIT") else None
    {"prep": prep, "selftest": selftest, "map": lambda: mapping(a[2], a[3], lim), "search": lambda: search(a[2], a[3], int(a[4]), a[5], lim), "fine": lambda: fine(a[2], a[3], int(a[4]), lim), "cross": lambda: cross(a[2], a[3], lim), "write": lambda: write(int(a[2]), int(a[3]), lim)}[a[1]]()
