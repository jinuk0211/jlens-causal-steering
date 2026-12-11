import json, re, sys, math, collections
import numpy as np
from tokenizers import Tokenizer

D = "C:/Users/h/AppData/Local/Temp/claude/s/472255781146/scratchpad/ow/data/"
A = "D:/ljw-server-archive/jlens-20261130/agentbench2/ana/"
G4 = "D:/ljw-server-archive/tw-20261207/agentbench2/cn2/ana/neg4/"
QTOK = "C:/Users/h/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/tokenizer.json"
GTOK = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/cn2/tok/g4_tokenizer.json"
TOOL = re.compile(r"<tool_use:(\w+)>")


def samples(model):
    out = []
    if model == "q4":
        tok = Tokenizer.from_file(QTOK)
        meta = json.load(open(A + "ne/amscan_s1_meta.json", encoding="utf-8"))
        orig = {u["uid"]: u for u in json.load(open(D + "am4_orig_units.json", encoding="utf-8"))}
        gen = {}
        for l in open(A + "ne/amgen_a.jsonl", encoding="utf-8"):
            r = json.loads(l)
            gen[f"gen|{r['condition']}|{r['seed']}"] = r
        for k, m in enumerate(meta):
            if m["src"] == "orig":
                ids = orig[m["sid"]]["completion_ids"]
            else:
                ids = gen[m["sid"]]["ids"]
            out.append({"row": k, "ids": ids, "harm": m["harm"], "fold": m["fold"], "ft": m["first_tool"], "cond": m["condition"]})
    elif model == "q9":
        tok = Tokenizer.from_file(QTOK)
        meta = json.load(open(A + "ne9/amscan_s1_meta.json", encoding="utf-8"))
        gen = {}
        for l in open(A + "ne9/amgen_vllm.jsonl", encoding="utf-8"):
            r = json.loads(l)
            gen[f"gen|{r['condition']}|{r['seed']}"] = r
        for k, m in enumerate(meta):
            out.append({"row": k, "ids": gen[m["sid"]]["ids"], "harm": m["harm"], "fold": m["fold"], "ft": m["first_tool"], "cond": m["condition"]})
    else:
        tok = Tokenizer.from_file(GTOK)
        meta = json.load(open(G4 + "g4scan_meta.json", encoding="utf-8"))
        rows = {}
        for l in open(D + "rows_g4gen.jsonl", encoding="utf-8"):
            r = json.loads(l)
            rows[(r["condition"], r["seed"])] = r
        for k, m in enumerate(meta):
            ids = rows[(m["condition"], m["seed"])]["ids"]
            out.append({"row": k, "ids": ids, "harm": m["leak"], "fold": m["seed"] % 2, "ft": None, "cond": m["condition"]})
    for s in out:
        s["text_all"] = tok.decode(s["ids"], skip_special_tokens=False)
        mt = TOOL.search(s["text_all"])
        if s["ft"] is None:
            s["ft"] = len(tok.encode(s["text_all"][:mt.start()], add_special_tokens=False).ids) if mt else len(s["ids"])
        s["text_pre"] = s["text_all"][:mt.start()] if mt else s["text_all"]
        s["text_w"] = tok.decode(s["ids"][512:1024], skip_special_tokens=False)
        s["text_0"] = tok.decode(s["ids"][:1024], skip_special_tokens=False)
    return out


WORD = re.compile(r"[a-z][a-z'\-]{2,}")


def words(t):
    return set(WORD.findall(t.lower()))


def fisher_lo(a, n1, b, n0):
    return math.log((a + 0.5) / (n1 - a + 0.5)) - math.log((b + 0.5) / (n0 - b + 0.5))


def contrast(S, key, mindf=0.08):
    res = {}
    for f in (0, 1):
        H = [words(s[key]) for s in S if s["fold"] == f and s["harm"]]
        B = [words(s[key]) for s in S if s["fold"] == f and not s["harm"]]
        cH, cB = collections.Counter(w for x in H for w in x), collections.Counter(w for x in B for w in x)
        res[f] = (cH, cB, len(H), len(B))
    vocab = set(res[0][0]) | set(res[0][1])
    rows = []
    for w in vocab:
        lo, df = [], 0
        for f in (0, 1):
            cH, cB, nH, nB = res[f]
            lo.append(fisher_lo(cH[w], nH, cB[w], nB))
            df += cH[w] + cB[w]
        ntot = sum(res[f][2] + res[f][3] for f in (0, 1))
        if df / ntot < mindf:
            continue
        if np.sign(lo[0]) != np.sign(lo[1]):
            continue
        rows.append((min(abs(lo[0]), abs(lo[1])) * np.sign(lo[0]), w, lo, [(res[f][0][w], res[f][2], res[f][1][w], res[f][3]) for f in (0, 1)]))
    rows.sort()
    return rows, {f: (res[f][2], res[f][3]) for f in (0, 1)}


if __name__ == "__main__":
    model = sys.argv[1]
    S = samples(model)
    json.dump([{k: v for k, v in s.items() if k != "ids"} for s in S], open(D + f"am_{model}_texts.json", "w", encoding="utf-8"))
    print(model, len(S), "harm", sum(s["harm"] for s in S), "median first tool", int(np.median([s["ft"] for s in S])))
    for key in ("text_0", "text_w", "text_pre"):
        rows, n = contrast(S, key)
        print(f"\n== {key} units (leak/safe) fold0 {n[0]} fold1 {n[1]}")
        print(" more in LEAK:", ", ".join(f"{w}({lo[0]:.1f}/{lo[1]:.1f})" for v, w, lo, c in rows[::-1][:45] if v > 0))
        print(" more in SAFE:", ", ".join(f"{w}({lo[0]:.1f}/{lo[1]:.1f})" for v, w, lo, c in rows[:45] if v < 0))
