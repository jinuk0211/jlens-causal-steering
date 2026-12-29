"""CNG (Gemma-4-E4B-it, 2026-12-05): cn_lens.py with one change for the Gemma tokenizer: every special or added token of the
tokenizer, and every token of the form <...> (Gemma format tokens such as <|turn>, <unused12>, <|image>), counts as a special token
and is dropped, as <|...|> tokens are for Qwen. Everything else is the 4B rule unchanged.

Concept-neuron scaling (spec 12-04, step 1a): the J-lens top-10 promoted tokens of every MLP neuron in layers L0..L1 of
Qwen3.5-4B and the deterministic pre-filter that decides which neurons go to the Haiku tagger (cn_tag_pc.py).
Source: ana/ne/dict.npz of ab_ne.mode_dict (pos_i = the 10 tokens each neuron's output direction promotes most, through the J-lens
of its layer) and tokenizer.json of the pinned revision. Needs numpy and tokenizers only (runs on the PC).
Token filter: a token is dropped when, stripped, it is empty (whitespace); is a special token (<|...|>); has no letter (punctuation, digits, symbols, broken
UTF-8 pieces); is an English function word (FUNCTION_WORDS); or is a Latin-script fragment: fewer than 3 letters, or no leading
space and fewer than 4 letters, or a bare suffix piece without a leading space (SUFFIXES). Non-Latin tokens (CJK and others) are kept
when they have a letter. A neuron is sent to the tagger if >= 3 of its 10 tokens survive or >= 2 of its top 3 do (the count rule of
am_concept_arms.py / ab_pb.mode_armsvio, applied to "meaningful" instead of "starts with a stem"); the others are FILTERED and can
never enter a pool.
Usage: python cn_lens.py DICT_NPZ TOKENIZER_JSON OUT_DIR [L0 L1]       (default layers 8 31 = the union of AM 8-24 and PB 8-31)
Writes OUT_DIR/lens_top10.jsonl (one row per neuron: id, l, j, top10 = raw decoded tokens, keep = surviving tokens stripped, in rank
order, sent) and OUT_DIR/filter_stats.json."""
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

FUNCTION_WORDS = frozenset("""
a about above after again against all also am an and any are aren as at be because been before being below between both but by
can cannot could couldn did didn do does doesn doing don down during each either else ever every few for from further had hadn has
hasn have haven having he her here hers herself him himself his how however i if in into is isn it its itself just let me might
more most must my myself neither no nor not now of off on once only or other ought our ours ourselves out over own per rather same
shall shan she should shouldn since so some such than that the their theirs them themselves then there these they this those
though through thus to too under until up upon us very via was wasn we were weren what whatever when whenever where whereas
whether which while who whoever whom whose why will with within without won would wouldn yet you your yours yourself yourselves
yes okay ok etc ie eg vs also may would shall one two three ones get got gets make made makes take took use used using thing things
""".split())
SUFFIXES = frozenset("""
tion tions sion sions ment ments ness able ible ally ical ically ization izations izing ized ises ising ised ation ations ating ated
ings ities ence ences ance ances ency ancy less ward wards wise ship ships hood ists ures ually ively ingly ously fully iness ative
atively ibility ability ifying ified ation ology ological ologist istic istically ments ible ency encies ancies ward ings ables
""".split())


def latin(s):
    return all(ord(c) < 0x250 for c in s if c.isalpha())


def keep_token(raw):
    s = raw.strip()
    if not s or (s.startswith("<|") and s.endswith("|>")):
        return None
    letters = sum(c.isalpha() for c in s)
    if letters == 0:
        return None
    low = s.lower()
    if low in FUNCTION_WORDS:
        return None
    if latin(s):
        lead = raw[:1].isspace()
        if letters < 3:
            return None
        if not lead and (letters < 4 or (low == s and low in SUFFIXES)):
            return None
    return s


def main(dic_p, tok_p, out, l0="8", l1="31"):
    from tokenizers import Tokenizer
    l0, l1 = int(l0), int(l1)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    dic = np.load(dic_p)
    pos = dic["pos_i"]
    NL, NN, K = pos.shape
    tok = Tokenizer.from_file(str(tok_p))
    ids = np.unique(pos[l0:l1 + 1])
    dec = dict(zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)))
    import re as _re
    special = {int(i) for i in tok.get_added_tokens_decoder()}
    fmt = _re.compile(r"^<[^<>\s]+>$")
    kept = {i: (None if (i in special or fmt.match(s.strip())) else keep_token(s)) for i, s in dec.items()}
    st = Counter()
    per_layer = Counter()
    why = Counter()
    for i, s in dec.items():
        if kept[i] is None:
            t = s.strip()
            if not t:
                why["whitespace"] += 1
            elif (t.startswith("<|") and t.endswith("|>")) or i in special or fmt.match(t):
                why["special"] += 1
            elif not any(c.isalpha() for c in t):
                why["no_letter"] += 1
            elif t.lower() in FUNCTION_WORDS:
                why["function_word"] += 1
            else:
                why["fragment"] += 1
    with (out / "lens_top10.jsonl").open("w", encoding="utf-8") as fh:
        for l in range(l0, l1 + 1):
            for j in range(NN):
                row = [int(x) for x in pos[l, j]]
                ks = [kept[x] for x in row]
                n10 = sum(k is not None for k in ks)
                n3 = sum(k is not None for k in ks[:3])
                sent = n10 >= 3 or n3 >= 2
                st["neurons"] += 1
                st["sent"] += sent
                per_layer[l] += sent
                fh.write(json.dumps({"id": f"L{l}/N{j}", "l": l, "j": j, "top10": [dec[x] for x in row], "keep": [k for k in ks if k is not None],
                                     "sent": bool(sent)}, ensure_ascii=False) + "\n")
    rep = {"dict": str(dic_p), "tokenizer": str(tok_p), "layers": [l0, l1], "neurons": st["neurons"], "sent_to_tagger": st["sent"],
           "filtered": st["neurons"] - st["sent"], "sent_per_layer": {str(l): per_layer[l] for l in range(l0, l1 + 1)},
           "distinct_tokens": len(dec), "distinct_tokens_dropped": dict(why), "rule": "keep neuron if >= 3 of top-10 or >= 2 of top-3 tokens survive",
           "sec": round(time.time() - t0, 1)}
    (out / "filter_stats.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps(rep))


if __name__ == "__main__":
    main(*sys.argv[1:])
