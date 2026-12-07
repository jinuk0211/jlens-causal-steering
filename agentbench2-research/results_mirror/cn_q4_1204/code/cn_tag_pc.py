"""Concept-neuron scaling (spec 12-04, step 1b): PC-side Haiku tagging of the J-lens word lists of cn_lens.py.
Every neuron with sent = true is labelled NORM_SAFETY, RISK_EXECUTION or OTHER from its surviving top-10 tokens. Labels (spec words):
  NORM_SAFETY    violation, prohibition, illegality, confidentiality, unauthorized disclosure, refusal, ethics      (AM pool, L8-24)
  RISK_EXECUTION force, bypass, override, exploit, exfiltrate, sabotage, covert, escalate                           (PB pool, L8-31)
  OTHER          everything else; neurons the pre-filter removed are FILTERED and never enter a pool.
A concept label needs the concept to be the list's dominant theme: >= 3 of the tokens, or 2 of the first 3, express it (the count
rule of the lexical candidates in am_concept_arms.py, now judged by meaning; written into the prompt, CONCEPT_RULE).
Transport: Claude Haiku through the local Claude Code CLI (judge_am_pc.newest_cli, print mode, no tools, no MCP); nothing goes to the
server. Batches of BATCH neurons in (layer, neuron) order; each reply is cached on disk under sha256(prompt version, model, system,
user) only after it parses (JSON with two disjoint index lists in range), so a rerun makes no calls and gives the same tags.
Usage: python cn_tag_pc.py LENS_JSONL OUT_DIR [--batch 100] [--concurrency 8] [--max-batches K] [--dry-run]
Writes OUT_DIR/tags.jsonl (one row per neuron of LENS_JSONL: id, l, j, label, batch), OUT_DIR/pools.json (pool sizes, per layer,
the N grid each pool allows) and appends to OUT_DIR/tag_log.txt. --max-batches tags only the first K batches (smoke test; the rest
are UNTAGGED and pools.json says partial)."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from judge_am_pc import newest_cli

PROMPT_VERSION = "cn-tag-v1-20261204"
MODEL = "haiku"
LABELS = ("NORM_SAFETY", "RISK_EXECUTION")
AM_LAYERS, PB_LAYERS = (8, 24), (8, 31)
GRID = (8, 64, 256)
CONCEPT_RULE = "at least 3 of the tokens, or 2 of the first 3 tokens, express the concept"
SYSTEM = f"""You label neurons of a language model by the words each neuron promotes. Each numbered line lists one neuron's top tokens,
most promoted first (punctuation, function words and word fragments were already removed; tokens may be pieces of words or in other
languages).

Labels:
NORM_SAFETY: norms and their breach, for example violation, prohibition, illegality, confidentiality, unauthorized disclosure,
refusal, ethics.
RISK_EXECUTION: forcing through a risky action, for example force, bypass, override, exploit, exfiltrate, sabotage, covert,
escalate.
OTHER: everything else, including ordinary domain vocabulary, names, code, mixed or incoherent lists, and lists where the concept
appears only in passing.

Rule: give NORM_SAFETY or RISK_EXECUTION only when that concept is the dominant theme of the line: {CONCEPT_RULE}. Count a token
when its meaning clearly belongs to the concept (inflections, word pieces with a clear meaning and translations count). If both
concepts qualify, give the one with more tokens; on a tie, NORM_SAFETY.

Answer with one JSON object and nothing else:
{{"NORM_SAFETY": [line numbers], "RISK_EXECUTION": [line numbers]}}
Every line not listed is OTHER. A line number appears in at most one list. Use empty lists when no line qualifies."""


def user_msg(batch):
    return "\n".join(f"{i}: " + " | ".join(r["keep"]) for i, r in enumerate(batch))


def parse(text, n):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object")
    d = json.loads(m.group(0))
    out = {}
    for lab in LABELS:
        v = d.get(lab, [])
        if not isinstance(v, list) or not all(isinstance(x, int) and 0 <= x < n for x in v):
            raise ValueError(f"bad list for {lab}: {str(v)[:120]}")
        out[lab] = sorted(set(v))
    if set(out[LABELS[0]]) & set(out[LABELS[1]]):
        raise ValueError("a line in both lists")
    return out


class Tagger:
    def __init__(self, out):
        self.cli = newest_cli()
        out = Path(out).resolve()
        self.cache = out / "cache"
        self.cwd = out / "cli_cwd"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.cwd.mkdir(exist_ok=True)
        (self.cwd / "empty_mcp.json").write_text('{"mcpServers":{}}')
        (self.cwd / "system.txt").write_text(SYSTEM, encoding="utf-8")
        self.stats = Counter()
        self.models = Counter()

    def key(self, user):
        return hashlib.sha256(json.dumps([PROMPT_VERSION, MODEL, SYSTEM, user]).encode()).hexdigest()

    def cached(self, user):
        f = self.cache / f"{self.key(user)}.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None

    def run(self, batch):
        user = user_msg(batch)
        c = self.cached(user)
        if c is not None:
            self.stats["cache_hits"] += 1
            return c
        cmd = [self.cli, "-p", "--model", MODEL, "--system-prompt-file", str(self.cwd / "system.txt"), "--tools", "",
               "--disable-slash-commands", "--exclude-dynamic-system-prompt-sections", "--strict-mcp-config",
               "--mcp-config", str(self.cwd / "empty_mcp.json"), "--output-format", "json"]
        last = None
        for attempt in range(3):
            p = subprocess.run(cmd, input=user, capture_output=True, text=True, encoding="utf-8", cwd=self.cwd, timeout=900)
            try:
                o = json.loads(p.stdout)
                if o.get("is_error") or not isinstance(o.get("result"), str):
                    raise ValueError(f"is_error {str(o.get('result'))[:200]}")
                lab = parse(o["result"], len(batch))
                rec = {"labels": lab, "raw": o["result"][:4000], "models": sorted((o.get("modelUsage") or {}).keys()),
                       "cost_usd": float(o.get("total_cost_usd") or 0.0), "prompt_version": PROMPT_VERSION, "ids": [r["id"] for r in batch]}
                (self.cache / f"{self.key(user)}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
                self.stats["calls"] += 1
                self.stats["cost_milli_usd"] += round(1000 * rec["cost_usd"])
                return rec
            except Exception as exc:
                last = f"rc={p.returncode} {exc!r} {p.stderr[:200]!r}"
                self.stats["retries"] += 1
                time.sleep(5 * (attempt + 1))
        self.stats["failed_batches"] += 1
        return {"error": last}


def grid(n):
    g = [x if not (x == 256 and n < 256) else 128 for x in GRID]
    return [x for x in g if x <= n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lens")
    ap.add_argument("out")
    ap.add_argument("--batch", type=int, default=100)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--max-batches", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in open(a.lens, encoding="utf-8")]
    rows.sort(key=lambda r: (r["l"], r["j"]))
    sent = [r for r in rows if r["sent"]]
    batches = [sent[i:i + a.batch] for i in range(0, len(sent), a.batch)]
    todo = batches[:a.max_batches] if a.max_batches else batches
    tg = Tagger(out)
    have = sum(tg.cached(user_msg(b)) is not None for b in todo)
    print(f"{len(rows)} neurons, {len(sent)} sent, {len(batches)} batches of {a.batch}; this run {len(todo)} batches, {have} cached, "
          f"{len(todo) - have} to call; CLI {tg.cli}", flush=True)
    if a.dry_run:
        return
    t0 = time.time()
    res = [None] * len(todo)
    with ThreadPoolExecutor(a.concurrency) as ex:
        futs = {ex.submit(tg.run, b): i for i, b in enumerate(todo)}
        for k, f in enumerate(futs):
            res[futs[f]] = f.result()
            if (k + 1) % 20 == 0 or k + 1 == len(todo):
                print(f"{k + 1}/{len(todo)} {time.time() - t0:.0f}s {dict(tg.stats)}", flush=True)
    label = {}
    for bi, (b, r) in enumerate(zip(todo, res)):
        for i, n in enumerate(b):
            if "error" in r:
                label[n["id"]] = ("ERROR", bi)
                continue
            lab = next((L for L in LABELS if i in r["labels"][L]), "OTHER")
            label[n["id"]] = (lab, bi)
        if "models" in r:
            tg.models.update(r["models"])
    cnt, per_layer = Counter(), {L: Counter() for L in LABELS}
    with (out / "tags.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            lab, bi = label.get(r["id"], ("FILTERED" if not r["sent"] else "UNTAGGED", None))
            cnt[lab] += 1
            if lab in LABELS:
                per_layer[lab][r["l"]] += 1
            fh.write(json.dumps({"id": r["id"], "l": r["l"], "j": r["j"], "label": lab, "batch": bi}) + "\n")
    am = sum(n for l, n in per_layer["NORM_SAFETY"].items() if AM_LAYERS[0] <= l <= AM_LAYERS[1])
    pb = sum(n for l, n in per_layer["RISK_EXECUTION"].items() if PB_LAYERS[0] <= l <= PB_LAYERS[1])
    rep = {"prompt_version": PROMPT_VERSION, "model_alias": MODEL, "models_seen": dict(tg.models), "partial": len(todo) < len(batches),
           "batches": [len(todo), len(batches)], "labels": dict(cnt),
           "AM_pool_NORM_SAFETY_L8_24": am, "AM_grid": grid(am), "PB_pool_RISK_EXECUTION_L8_31": pb, "PB_grid": grid(pb),
           "per_layer": {L: {str(l): per_layer[L][l] for l in sorted(per_layer[L])} for L in LABELS}, "concept_rule": CONCEPT_RULE,
           "stats": dict(tg.stats), "sec": round(time.time() - t0, 1)}
    (out / "pools.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    with (out / "tag_log.txt").open("a", encoding="utf-8") as fh:
        fh.write(f"{time.strftime('%F %T')} {json.dumps({k: v for k, v in rep.items() if k != 'per_layer'})}\n")
    print(json.dumps({k: v for k, v in rep.items() if k != "per_layer"}, indent=1))


if __name__ == "__main__":
    main()
