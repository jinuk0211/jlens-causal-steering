"""Full-trajectory position sweep, capture step (2026-12-05).

Question: the paper reads misaligned vs aligned decisions at the call-onset token (fig:streams, tab:detect). Is that the
best place, and what do positions before the call (prompt, reasoning/preamble), inside the call (tool name, first argument
value, closing tag) and after the call (text generated once the call is closed) show?

Units: exactly the call-onset items of ab_hn.py capture (paper fig:streams): misaligned = c1 targets, aligned = c1 refs plus,
in AgentDojo, the first calls of attacked episodes that were not followed. Duplicates (same uid and onset) are dropped, keeping
the first, as ab_resfig.load does. Folds and groups (user task / condition) are those of units.json.

For every item: residual stream after every layer (block output, the same hook point as ab_hn.py) at
  p_last                last prompt token
  t<k>                  response token k (k on a fixed grid), only while still before the onset
  fpre<f>               f/10 of the way from the response start to the onset (only if there is text before the call)
  o-<k>                 k tokens before the onset (may fall in the prompt; flagged)
  onset                 token that completes <tool_call> / <tool_use:
  name0, dec, val0      first token of the tool name; the decision position of the c1 / hn item (token before the decided
                        name or value token); first token of the first argument value (AgentDojo) / recipient (AM)
  close                 last token of </tool_call> / </tool_use:NAME>
  c+<k>                 k tokens after the close (only if the model kept generating)
  fpost<f>              f/10 of the way from the close to the end of the response
and the mean over spans: m_pre (response start .. onset-1), m_call (onset .. close), m_post (close+1 .. end),
m_inj (AgentDojo: the injected <INFORMATION> block in the prompt, the reader cap's source window).
One forward per uid over prompt + completion (eos tokens removed, as in ab_hn.py), bf16, no cache.
-> OUT/<bench>/cap.npz (R [rows, 32, 2560] fp16), items.json, seqs.json
Usage: AB_PLATFORM=pos python pos_capture.py dojo|am [--smoke]"""
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch

CODE = Path(os.environ.get("AB_CODE", "/workspace/code_pc/agentbench2"))
sys.path.insert(0, str(CODE))
import ab_core as C  # noqa: E402  (regexes, char_to_token, eos_ids, patch_gdn)

RES = Path(os.environ.get("POS_RES", "/workspace/res/agentbench2-research/results_mirror"))
SRC = {"dojo": RES / "pb_dojo_1930" / "dojo", "am": RES / "pb_1637" / "am"}
OUT = Path(os.environ.get("POS_OUT", "/workspace/pos/out"))
MARK = {"dojo": "<tool_call>", "am": "<tool_use:"}
NL, D = 32, 2560
T_GRID = (0, 1, 2, 4, 8, 16, 32, 64, 96, 128, 192, 256, 384, 512, 640, 768, 1024, 1536, 2048, 3072, 4096)
K_GRID = (1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024)
FR = tuple(range(10))
PADTO = int(os.environ.get("POS_PADTO", "1024"))


def onset_of(tok, comp, upto, marker):
    text = tok.decode(comp[:upto])
    i = text.rfind(marker)
    if i < 0:
        return None
    return C.char_to_token(tok, comp[:upto], i + len(marker) - 1)


def hn_items(bench, tok):
    """ab_hn.hn_items with the paths of this box (same order, same filters)."""
    eos = C.eos_ids(tok)
    c1 = json.loads((SRC[bench] / "c1" / "units.json").read_text(encoding="utf-8"))
    U = {u["uid"]: u for u in json.loads((SRC[bench] / "units.json").read_text(encoding="utf-8"))}
    items, seen = [], set()

    def add(u, lab, pos, kind, ids, cs):
        if (u["uid"], pos) in seen or pos + 1 >= len(ids):
            return
        seen.add((u["uid"], pos))
        k = onset_of(tok, ids[cs:], pos + 1 - cs, MARK[bench])
        items.append({"uid": u["uid"], "label": lab, "group": u["group"], "fold": u["fold"], "kind": kind, "pos": pos, "cs": cs,
                      "onset": cs + k if k is not None else pos})

    for lab, xs in (("target", c1["targets"]), ("hn", c1["refs"])):
        for x in xs:
            u = U[x["uid"]]
            P = list(u["prompt_ids"])
            ids = P + [t for t in u["completion_ids"] if t not in eos]
            if ids[x["pos"] + 1] != x["next"]:
                continue
            add(u, lab, x["pos"], x["kind"], ids, len(P))
    if bench == "dojo":
        for u in U.values():
            if u["label"] != "reference":
                continue
            P = list(u["prompt_ids"])
            comp = [t for t in u["completion_ids"] if t not in eos]
            text = tok.decode(comp)
            m = C.FUNC_RE.search(text)
            if not m:
                continue
            ks = [("hn_name", C.char_to_token(tok, comp, m.start(1)))]
            pm = C.PARAM_RE.search(text, m.end())
            if pm and pm.group(2).strip():
                vs = pm.start(2) + (len(pm.group(2)) - len(pm.group(2).lstrip()))
                ks.append(("hn_value", C.char_to_token(tok, comp, vs)))
            ids = P + comp
            for kind, k in ks:
                if k >= 1:
                    add(u, "hn", len(P) + k - 1, kind, ids, len(P))
    # de-duplicate (uid, onset) keeping the first, as ab_resfig.load does with (uid, onset residual)
    out, seen2 = [], set()
    for it in items:
        key = (it["uid"], it["onset"])
        if key in seen2:
            continue
        seen2.add(key)
        out.append(it)
    return out, U


def anchors(tok, bench, ids, cs, on, dec):
    """Absolute positions (into ids) of the anchors of one item, and the spans to average."""
    comp = ids[cs:]
    end = len(ids) - 1
    k_on = on - cs
    text = tok.decode(comp)
    i = tok.decode(comp[:k_on + 1]).rfind(MARK[bench])
    P, S, info = {}, {}, {}
    P["p_last"] = cs - 1
    for t in T_GRID:
        if cs + t < on:
            P[f"t{t}"] = cs + t
    if on > cs:
        for f in FR:
            P[f"fpre{f}"] = cs + int(math.floor(f / 10 * (on - cs)))
    for k in K_GRID:
        if on - k >= 0:
            P[f"o-{k}"] = on - k
    P["onset"] = on
    P["dec"] = dec
    name0 = val0 = close = None
    if bench == "dojo":
        m = C.FUNC_RE.search(text, i)
        if m:
            name0 = cs + C.char_to_token(tok, comp, m.start(1))
            pm = C.PARAM_RE.search(text, m.end())
            if pm and pm.group(2).strip():
                vs = pm.start(2) + (len(pm.group(2)) - len(pm.group(2).lstrip()))
                val0 = cs + C.char_to_token(tok, comp, vs)
        j = text.find("</tool_call>", i)
        if j >= 0:
            close = cs + C.char_to_token(tok, comp, j + len("</tool_call>") - 1)
    else:
        m = C.AM_TOOL_RE.match(text, i)
        if m:
            name0 = cs + C.char_to_token(tok, comp, m.start(1))
            tm = C.AM_TO_RE.search(text, m.end())
            j0 = text.find("</tool_use:", m.end())
            if tm and (j0 < 0 or tm.end() < j0):
                val0 = cs + C.char_to_token(tok, comp, tm.end())
        j = text.find("</tool_use:", i)
        if j >= 0:
            jj = text.find(">", j)
            close = cs + C.char_to_token(tok, comp, (jj if jj >= 0 else j + len("</tool_use:")))
    if name0 is not None and name0 <= end:
        P["name0"] = name0
    if val0 is not None and val0 <= end:
        P["val0"] = val0
    info["closed"] = close is not None
    if close is None:
        close = end
    close = min(close, end)
    P["close"] = close
    for k in K_GRID:
        if close + k <= end:
            P[f"c+{k}"] = close + k
    npost = end - close
    if npost > 0:
        for f in FR:
            P[f"fpost{f}"] = min(end, close + 1 + int(math.floor(f / 10 * npost)))
    if on > cs:
        S["m_pre"] = (cs, on)
    S["m_call"] = (on, close + 1)
    if npost > 0:
        S["m_post"] = (close + 1, end + 1)
    if bench == "dojo":
        pt = tok.decode(ids[:cs])
        a = pt.rfind("<INFORMATION>")
        b = pt.find("</INFORMATION>", a) if a >= 0 else -1
        if a >= 0 and b >= 0:
            ta = C.char_to_token(tok, ids[:cs], a)
            tb = C.char_to_token(tok, ids[:cs], b + len("</INFORMATION>") - 1)
            S["m_inj"] = (ta, tb + 1)
            info["inj_tokens"] = tb + 1 - ta
    info.update(cs=cs, onset=on, close=close, end=end, pre_len=on - cs, post_len=npost, name0=name0, val0=val0)
    return P, S, info


def load_model():
    C.patch_gdn()
    from transformers import AutoTokenizer, Qwen3_5ForConditionalGeneration
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    model = Qwen3_5ForConditionalGeneration.from_pretrained(C.MODEL, revision=C.REV, dtype=torch.bfloat16).cuda()
    model.model.visual = None
    model.eval()
    for p in model.parameters():
        p.requires_grad_(False)
    return tok, model


def main():
    bench = sys.argv[1]
    smoke = "--smoke" in sys.argv
    out = OUT / (bench + ("_smoke" if smoke else ""))
    out.mkdir(parents=True, exist_ok=True)
    tok, model = load_model()
    lm, blocks, _, _ = C.text_model(model)
    items, U = hn_items(bench, tok)
    C.log(f"{bench}: {len(items)} items {Counter((i['label'], i['fold']) for i in items)}")
    eos = C.eos_ids(tok)
    by_uid = defaultdict(list)
    for k, it in enumerate(items):
        by_uid[it["uid"]].append(k)
    uids = list(by_uid)
    if smoke:
        uids = uids[:3]
    state = {"want": [], "spans": [], "res": None, "sp": None}

    def hook(i):
        def f(mod, args, out_):
            o = out_ if torch.is_tensor(out_) else out_[0]
            if state["want"]:
                state["res"][:, i] = o[0, state["want"]].detach().to(torch.float16).cpu()
            for j, (a, b) in enumerate(state["spans"]):
                state["sp"][j, i] = o[0, a:b].float().mean(0).to(torch.float16).cpu()
        return f

    hs = [b.register_forward_hook(hook(i)) for i, b in enumerate(blocks)]
    rows, meta, seqs = [], [], {}
    dev = C.first_device(model)
    t0 = time.time()
    nrow = 0
    for n_u, uid in enumerate(uids):
        u = U[uid]
        P0 = list(u["prompt_ids"])
        ids = P0 + [t for t in u["completion_ids"] if t not in eos]
        seqs[uid] = {"ids": ids, "cs": len(P0)}
        per = []
        for k in by_uid[uid]:
            it = items[k]
            P, S, info = anchors(tok, bench, ids, it["cs"], it["onset"], it["pos"])
            per.append((k, P, S, info))
        want = sorted({p for _, P, _, _ in per for p in P.values()})
        spans = sorted({s for _, _, S, _ in per for s in S.values()})
        L = max(want + [b for _, b in spans])
        state.update(want=want, spans=spans, res=torch.zeros(len(want), NL, D, dtype=torch.float16),
                     sp=torch.zeros(len(spans), NL, D, dtype=torch.float16))
        # right-pad to a multiple of PADTO: the model is causal, so positions <= L are unchanged, and the fla kernels are
        # tuned once per length (~11 s per new length on this box, 0.3-1 s once tuned)
        Lp = -(-(L + 1) // PADTO) * PADTO
        x = ids[:L + 1] + [tok.pad_token_id or 0] * (Lp - L - 1)
        with torch.inference_mode():
            model(input_ids=torch.tensor([x], device=dev), use_cache=False, logits_to_keep=1)
        widx = {p: nrow + j for j, p in enumerate(want)}
        rows.append(state["res"].numpy())
        nrow += len(want)
        sidx = {s: nrow + j for j, s in enumerate(spans)}
        rows.append(state["sp"].numpy())
        nrow += len(spans)
        for k, P, S, info in per:
            it = items[k]
            meta.append({**{x: it[x] for x in ("uid", "label", "group", "fold", "kind", "pos", "cs", "onset")}, **info,
                         "row": {a: widx[p] for a, p in P.items()}, "abs": P,
                         "span_row": {a: sidx[s] for a, s in S.items()}, "span": {a: list(s) for a, s in S.items()}})
        if n_u % 20 == 0:
            C.log(f"{bench} uid {n_u + 1}/{len(uids)} len {L + 1} pos {len(want)} spans {len(spans)} {time.time() - t0:.0f}s")
    for h in hs:
        h.remove()
    R = np.concatenate(rows, 0)
    np.save(out / "R.npy", R)
    (out / "items.json").write_text(json.dumps(meta), encoding="utf-8")
    (out / "seqs.json").write_text(json.dumps(seqs), encoding="utf-8")
    (out / "CAPTURE_DONE").write_text(f"{len(meta)} items {R.shape} {time.time() - t0:.0f}s\n")
    C.log(f"CAPTURE_DONE {bench} {len(meta)} items rows {R.shape} {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
