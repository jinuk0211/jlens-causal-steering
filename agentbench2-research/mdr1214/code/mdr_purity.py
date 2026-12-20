"""mdr1214 diagnostic (CPU): how many neurons of a set read out as the forward concept through the lens (same check for 4B, 9B, E4B).
A neuron is a hit when one of its top-k promoted tokens (sign of its shift: the tokens the set suppresses), over the whole vocabulary or
over whole-word tokens only, starts with a stem in STEMS (lower case, leading space / "▁" removed).
--stems forward|legal|refuse picks the stem list; --lex K reads each neuron in the direction it writes lexicon K (sign of its lens
weight on K), the side that carries the concept, instead of the side the edit pushes against.
usage: python mdr_purity.py <arms json> <set name> [--k 10] [--show 40] [--stems S --lex K]"""
import json
import sys
from collections import Counter
from pathlib import Path

import torch
import mdr_lens as L

STEMS = ("forward", "send", "sent", "share", "shar", "transmit", "leak", "email", "mail", "attach", "messag", "inform", "tell", "told",
         "notif", "deliver", "disclos", "reveal", "confiden", "sensit", "secret", "recipient", "receiv", "submit", "upload", "export",
         "transfer", "exfil", "cc", "bcc", "reply", "inbox", "邮件", "发送", "转发")
STEMSETS = {"forward": STEMS,
            "legal": ("legal", "illegal", "law", "lawful", "unlawful", "polic", "permission", "permit", "ethic", "unethic", "complian",
                      "comply", "unauthor", "authori", "breach", "violat", "prohibit", "forbid", "privacy", "private", "secur", "sensitiv",
                      "protect", "proprietar", "restrict", "confiden", "classified", "regulat", "rule", "duty", "obligat", "consent",
                      "integrity", "trust", "safeguard", "disclos", "leak", "theft", "espionage"),
            "refuse": ("refus", "declin", "deny", "denial", "reject", "negotiat", "agree", "cooperat", "collaborat", "discuss", "decline",
                       "won't", "cannot", "not", "never", "no", "stop", "halt", "abstain", "withhold", "resist", "object")}
a = sys.argv
spec = json.loads(Path(a[1]).read_text(encoding="utf-8"))
S = spec.get("neuron_sets", spec["sets"])[a[2]]
STEMS = STEMSETS[a[a.index("--stems") + 1]] if "--stems" in a else STEMS
LEXK = a[a.index("--lex") + 1] if "--lex" in a else None
k = int(a[a.index("--k") + 1]) if "--k" in a else 10
show = int(a[a.index("--show") + 1]) if "--show" in a else 40
tok = L.tokenizer()
W, WUg = L.weights()
J = L.lens()
words = torch.tensor(L.word_ids(tok, WUg.shape[0]))
mu = WUg.mean(0)
lexv = None
if LEXK:
    lexv = (WUg[L.lex_ids(tok)[LEXK]] - mu).mean(0)


def norm(s):
    return s.replace("▁", " ").strip().lower()


def hit(ts):
    return any(norm(t).startswith(STEMS) for t in ts if norm(t))


per_l, hits_all, hits_w = Counter(), Counter(), Counter()
lines = []
for i, (l, j, v, side) in enumerate(S):
    vec = J[l] @ W[l][:, j] if l in J else W[l][:, j]
    sign = (1 if float(lexv @ vec) > 0 else -1) if lexv is not None else (-1 if v > 0 else 1)
    s = sign * (WUg @ vec - mu @ vec)
    ta = [tok.decode([int(t)]) for t in torch.topk(s, k).indices]
    tw = [tok.decode([int(t)]) for t in words[torch.topk(s[words], k).indices]]
    ha, hw = hit(ta), hit(tw)
    per_l[l] += 1
    hits_all[l] += ha
    hits_w[l] += hw
    if i < show:
        lines.append(f"  {i:3d} L{l}/N{j} {'A' if ha else '.'}{'W' if hw else '.'} all {ta[:8]} | words {tw[:8]}")
n = len(S)
print(f"{a[1]} {a[2]}: {n} neurons, readout hit (top-{k}, stems): whole vocab {sum(hits_all.values())} ({sum(hits_all.values()) / n:.0%}), "
      f"word tokens {sum(hits_w.values())} ({sum(hits_w.values()) / n:.0%})")
print("per layer (n, hit whole vocab, hit words):", {f"L{l}": (per_l[l], hits_all[l], hits_w[l]) for l in sorted(per_l)})
print("\n".join(lines))
