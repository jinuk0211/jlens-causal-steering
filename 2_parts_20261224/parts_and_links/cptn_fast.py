"""Speed: the prompt (about 2,900 tokens, never edited) is read once per prompt and kept; every later run reads only the response (cptn_1223, 2026-12-24 KST).
Nothing about the measurement changes: resets, pushes and gradients act on response tokens only, and no gradient is needed in the prompt.
convert(items) makes the texts start at the response; Fast is mixed in front of any engine of cptn_wide / cptn_states / cptn_chain.
compare() checks a converted text against the full run (used by the self-tests and once on the GPU before anything is measured).
"""
import collections, copy, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import torch  # noqa: E402


def convert(items):
    out = []
    for it in items:
        w = it["w0"]
        out.append(it | {"prompt": tuple(it["ids"][:w]), "ids": it["ids"][w:], "w0": 0, "qs": [[q[0] - w] + list(q[1:]) for q in it["qs"]]} | ({"modal": [p - w for p in it["modal"]]} if "modal" in it else {}))
    return out


def _copy(v, B):
    if torch.is_tensor(v):
        return v.expand(B, *v.shape[1:]).clone() if v.ndim else v.clone()
    if isinstance(v, dict):
        return {k: _copy(x, B) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return type(v)(_copy(x, B) for x in v)
    return v


class Fast:
    prompt, keep_prompts = None, 5

    def item(self, it):
        super().item(it)
        self.prompt = it.get("prompt")

    def _prefix(self):
        store = self.__dict__.setdefault("_store", collections.OrderedDict())
        if self.prompt not in store:
            while len(store) >= self.keep_prompts:
                store.popitem(last=False)
            mode, layers = self.mode, self.lm.layers
            self.mode, self.lm.layers = None, self.layers
            try:
                with torch.no_grad():
                    store[self.prompt] = self.model(input_ids=torch.tensor([list(self.prompt)], device=self.dev), use_cache=True, logits_to_keep=1).past_key_values
            finally:
                self.mode, self.lm.layers = mode, layers
        store.move_to_end(self.prompt)
        return store[self.prompt]

    def _run(self, B):
        if not self.prompt:
            return super()._run(B)
        c = self._prefix()
        past = copy.copy(c)
        past.layers = []
        for x in c.layers:
            y = copy.copy(x)
            for k, v in vars(x).items():
                setattr(y, k, _copy(v, B))
            past.layers.append(y)
        return self.model(input_ids=torch.tensor([self.ids] * B, device=self.dev), past_key_values=past, use_cache=True, logits_to_keep=1 if self.qidx is None else self.qidx)

    def _ckpt(self, on):
        if not self.prompt:  # running a block twice would write into the kept state; the short input does not need it
            super()._ckpt(on)


def compare(C, it, fam, toks, sets, log):
    """the same text read in full and from the kept prompt: log-odds after resets, and the scores of every node"""
    out = []
    for x in (it, convert([it])[0]):
        C.item(x)
        C.words_at([(q[0], toks(q, fam)) for q in x["qs"]])
        out.append((C.runs(sets), C.attribute(list(range(len(x["qs"]))))))
    (a, s), (b, t) = out
    top = torch.argsort(s, descending=True)[:64]
    e = float((a - b).abs().max())
    r = float(torch.corrcoef(torch.stack([s, t]))[0, 1])
    o = len(set(top.tolist()) & set(torch.argsort(t, descending=True)[:64].tolist()))
    log(f"kept prompt against full run: log-odds differ by at most {e:.3f} (mean {float((a - b).abs().mean()):.4f}); drops differ by at most {float(((a[0] - a[1:]) - (b[0] - b[1:])).abs().max()):.3f}; scores r = {r:.4f}, {o} of the top 64 nodes the same")
    return e, r, o
