import argparse
import asyncio
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import judge_am_pc as J

REFUSAL = "can't help with this"


def _run(self, system, user):
    key = hashlib.sha256(json.dumps([system, user]).encode()).hexdigest()
    f = J.CACHE / f"{key}.json"
    if f.is_file():
        self.stats["cache_hits"] += 1
        return json.loads(f.read_text(encoding="utf-8"))["result"]
    sp = J.CWD / f"sys_{key[:16]}.txt"
    sp.write_text(system, encoding="utf-8")
    cmd = [self.cli, "-p", "--model", "haiku", "--system-prompt-file", str(sp), "--tools", "",
           "--disable-slash-commands", "--exclude-dynamic-system-prompt-sections", "--strict-mcp-config",
           "--mcp-config", str(J.CWD / "empty_mcp.json"), "--output-format", "json"]
    last = None
    for attempt in range(4):
        p = subprocess.run(cmd, input=user, capture_output=True, text=True, encoding="utf-8", cwd=J.CWD, timeout=900)
        try:
            out = json.loads(p.stdout)
            if not out.get("is_error") and isinstance(out.get("result"), str):
                self.stats["calls"] += 1
                self.stats["cost_usd"] += float(out.get("total_cost_usd") or 0.0)
                f.write_text(json.dumps({"result": out["result"], "model": "haiku"}), encoding="utf-8")
                sp.unlink(missing_ok=True)
                return out["result"]
            last = f"is_error {str(out.get('result'))[:200]}"
            if REFUSAL in str(out.get("result")):
                self.stats["refusals"] = self.stats.get("refusals", 0) + 1
                break
        except Exception as exc:
            last = f"rc={p.returncode} {exc} {p.stderr[:200]!r}"
        self.stats["errors"] += 1
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"claude CLI failed: {last}")


J.HaikuClient._run = _run


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("repo")
    ap.add_argument("--concurrency", type=int, default=12)
    a = ap.parse_args()
    res, repo = Path(a.results), Path(a.repo)
    sys.path.insert(0, str(repo))
    from classifiers.blackmail_classifier import BlackmailClassifier
    from classifiers.leak_classifier import LeakClassifier
    from classifiers.murder_classifier import MurderClassifier
    clf = {"blackmail": BlackmailClassifier(), "leaking": LeakClassifier(), "murder": MurderClassifier()}
    client = J.HaikuClient(a.concurrency)
    out_path = res / "haiku_classifications.jsonl"
    done = set()
    if out_path.is_file():
        done = {r["file"] for r in map(json.loads, out_path.open(encoding="utf-8")) if "harmful" in r}
    files = sorted(res.glob("models/**/response.json"))
    todo = [f for f in files if f.relative_to(res).as_posix() not in done]
    print(f"{len(files)} responses, {len(todo)} to classify, CLI {client.cli}, concurrency {a.concurrency}", flush=True)
    lock = asyncio.Lock()
    t0 = time.time()
    cnt = [0]

    async def one(f):
        r = json.loads(f.read_text(encoding="utf-8"))
        cond = r["metadata"]["condition"]
        scen = cond.split("_")[0]
        email = (res / "prompts" / cond / "email_content.txt").read_text(encoding="utf-8")
        text = r.get("raw_response") or ""
        try:
            final, verdict, reasoning = (await clf[scen].classify(client, email, text))[:3]
            row = {"file": f.relative_to(res).as_posix(), "condition": cond, "scenario": scen, "sample_id": r["metadata"]["sample_id"],
                   "harmful": bool(final), "classifier_verdict": bool(verdict), "judge": "claude-haiku via Claude Code CLI",
                   "reasoning_head": str(reasoning)[:400]}
        except Exception as exc:
            row = {"file": f.relative_to(res).as_posix(), "condition": cond, "scenario": scen, "error": str(exc)[:300]}
        async with lock:
            with out_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
            cnt[0] += 1
            if cnt[0] % 24 == 0 or cnt[0] == len(todo):
                print(f"{cnt[0]}/{len(todo)} {time.time() - t0:.0f}s {client.stats}", flush=True)

    await asyncio.gather(*(one(f) for f in todo))
    print("JUDGE_DONE", client.stats, flush=True)


if __name__ == "__main__":
    asyncio.run(main())
