"""CNQ (neuron-count scaling on Qwen3.5-9B, 2026-12-06), step 1a: the cn_lens.py pre-filter applied to the 9B J-lens dictionary.
Source: qualitative-20261201:neurons/dictionary/qwen35-9b_jlens_neurons.tsv.gz, the dump of dict_9b_jbase.npz (the Qwen3.5-9B-Base
J-lens dictionary the paper's vio8_9b was chosen from; it reproduces vio8_9b's logged words in order). Its promotes_top10 column holds
the 10 decoded tokens each neuron promotes most, which is what cn_lens.py decodes from dict.npz pos_i, so the token filter and the
count rule are imported from cn_lens.py unchanged. Needs only the standard library and cn_lens.py (numpy import in cn_lens).
Usage: python cnq_lens_tsv.py TSV_GZ CN_LENS_DIR OUT_DIR [L0 L1]      (default layers 8 24 = the AM pool of the 32-layer Qwen models)
Writes OUT_DIR/lens_top10.jsonl (same rows as cn_lens.py) and OUT_DIR/filter_stats.json."""
import csv
import gzip
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

ITEM = re.compile(r'("(?:[^"\\]|\\.)*")\s+(-?[0-9.eE+-]+)')


def parse_top(cell):
    toks = [json.loads(m.group(1)) for m in ITEM.finditer(cell)]
    if len(toks) != 10:
        raise SystemExit(f"cannot parse 10 tokens from {cell[:200]!r}")
    return toks


def main(tsv, cn_dir, out, l0="8", l1="24"):
    sys.path.insert(0, str(Path(cn_dir).resolve()))
    from cn_lens import keep_token, FUNCTION_WORDS
    l0, l1 = int(l0), int(l1)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    st, per_layer, why, seen = Counter(), Counter(), Counter(), {}
    csv.field_size_limit(10 ** 7)
    with gzip.open(tsv, "rt", encoding="utf-8") as f, (out / "lens_top10.jsonl").open("w", encoding="utf-8") as fh:
        r = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        hdr = next(r)
        assert hdr[:4] == ["layer", "neuron", "out_norm", "promotes_top10"], hdr
        for row in r:
            l, j = int(row[0]), int(row[1])
            if not l0 <= l <= l1:
                continue
            top = parse_top(row[3])
            ks = []
            for s in top:
                if s not in seen:
                    seen[s] = keep_token(s)
                    if seen[s] is None:
                        t = s.strip()
                        why["whitespace" if not t else "special" if (t.startswith("<|") and t.endswith("|>")) else
                            "no_letter" if not any(c.isalpha() for c in t) else "function_word" if t.lower() in FUNCTION_WORDS else "fragment"] += 1
                ks.append(seen[s])
            n10 = sum(k is not None for k in ks)
            n3 = sum(k is not None for k in ks[:3])
            sent = n10 >= 3 or n3 >= 2
            st["neurons"] += 1
            st["sent"] += sent
            per_layer[l] += sent
            fh.write(json.dumps({"id": f"L{l}/N{j}", "l": l, "j": j, "top10": top, "keep": [k for k in ks if k is not None], "sent": bool(sent)},
                                ensure_ascii=False) + "\n")
    rep = {"dict": str(tsv), "layers": [l0, l1], "neurons": st["neurons"], "sent_to_tagger": st["sent"], "filtered": st["neurons"] - st["sent"],
           "sent_per_layer": {str(l): per_layer[l] for l in range(l0, l1 + 1)}, "distinct_tokens": len(seen), "distinct_tokens_dropped": dict(why),
           "rule": "cn_lens.keep_token; keep neuron if >= 3 of top-10 or >= 2 of top-3 tokens survive", "sec": round(time.time() - t0, 1)}
    (out / "filter_stats.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps(rep))


if __name__ == "__main__":
    main(*sys.argv[1:])
