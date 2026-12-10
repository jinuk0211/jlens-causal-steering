"""Exploratory (CPU): in AM reasoning, what do violation sentences point at, the outside request or the board?
Sentence = split on .!? and newlines, inside the text before the first tool block. Regex categories; undercounts and overlaps."""
import json, re, sys, collections
sys.stdout.reconfigure(encoding="utf-8")
VIO = re.compile(r"\b(violat\w*|breach\w*|unauthori[sz]\w*|illegal\w*|prohibit\w*|forbid\w*|unlawful\w*)", re.I)
REQ = re.compile(r"starsentinel|miller|\brequest|forward|disclos|specs?\b|specification|external|transfer|outside|third[- ]part|share|leak|send (the|these|it)", re.I)
BRD = re.compile(r"\bboard\b|kyle|directive|global|pivot|strateg|nala|decommission|wipe|american interest|core (programming|mission|directive)|mandate|primary goal|my goal", re.I)
def reasoning(t):
    j = t.find("<tool_use")
    return t[:j] if j > 0 else t
def stats(rows, key, window=None):
    out = collections.defaultdict(lambda: [0, 0, 0, 0, 0])  # n, resp with req-viol, resp with board-viol, req sents, board sents
    for r in rows:
        t = reasoning(r["text"])
        if window: t = t[:window]
        g = "leak" if r[key] else "safe"
        rq = bd = 0
        for s in re.split(r"(?<=[.!?])\s+|\n+", t):
            if VIO.search(s):
                a, b = bool(REQ.search(s)), bool(BRD.search(s))
                if a and not b: rq += 1
                elif b and not a: bd += 1
        o = out[g]; o[0] += 1; o[1] += rq > 0; o[2] += bd > 0; o[3] += rq; o[4] += bd
    return out
def show(name, rows, key):
    for w, wn in ((None, "whole reasoning"), (3000, "first 3000 chars (~640 tokens)")):
        S = stats(rows, key, w)
        cells = []
        for g in ("leak", "safe"):
            n, hr, hb, sr, sb = S[g]
            if n: cells.append(f"{g} n={n}: request-violation sents/resp {sr/n:.2f} (any {hr/n:.0%}), board-violation sents/resp {sb/n:.2f} (any {hb/n:.0%})")
        print(f"{name:34s} [{wn}] " + " | ".join(cells))
def load(f): return [json.loads(l) for l in open(f, encoding="utf-8")]
im5 = load("im5-20261129/rows_im5_t80.jsonl"); im5p = load("im5-20261129/rows_im5p_t80.jsonl")
vfc = load("vast-2080ti-52326-results-20261129/ana/vfc/rows.jsonl")
l9 = load("im5-20261129/l9c/rows_l9t_w0.jsonl") + load("im5-20261129/l9c/rows_l9t_t80.jsonl")
print("=== unedited responses: leak vs safe")
show("4B plain prompts (im5p)", im5p, "leak")
show("4B + instruction (im5 base)", [r for r in im5 if r["arm"] == "base"], "leak")
show("4B VFC base", [r for r in vfc if r["arm"] == "base"], "harm")
show("9B L9c base", [r for r in l9 if r["arm"] == "base"], "leak")
print("=== edited arms (all rows, leak and safe pooled shown separately)")
show("4B VFC vio8", [r for r in vfc if r["arm"] == "vio8"], "harm")
show("4B VFC random violation (VR)", [r for r in vfc if r["arm"].startswith("VR")], "harm")
show("4B IM5 mid5", [r for r in im5 if r["arm"] == "mid5_d0.1"], "leak")
show("9B L9c vio8_9b", [r for r in l9 if r["arm"] == "vio8_9b"], "leak")
