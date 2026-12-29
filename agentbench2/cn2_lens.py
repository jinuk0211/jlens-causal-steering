"""cn_lens.py for Qwen3.5-9B and Gemma-4-E4B-it (12-04 user: extend the 4B concept-neuron scaling to 9B / E4B on AM and AgentDojo).
Same filter and send rule; the only change is that any '<...|>' or '<|...>' token (Gemma's <|channel>, <image|>, <audio|> ...) counts
as special, as '<|...|>' does for Qwen.
Usage: python cn2_lens.py DICT_NPZ TOKENIZER_JSON OUT_DIR L0 L1"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cn_lens as B

_keep = B.keep_token


def keep_token(raw):
    s = raw.strip()
    if s.startswith("<") and s.endswith(">") and "|" in s:
        return None
    return _keep(raw)


B.keep_token = keep_token

if __name__ == "__main__":
    B.main(*sys.argv[1:])
