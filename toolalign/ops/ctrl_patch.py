from pathlib import Path
p = Path("/home/project-b/LJW/tau2-steer/ToolAlignBench/ops/analysis_gemma/ta_causal2_g.py")
s = p.read_text(encoding="utf-8")
def sub(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)
sub('''            for ename, layers in extra.items():
                cfgs.append((ename, {("attn", l): setter(mu_attn[l]) for l in layers}))''',
'''            for ename, layers in extra.items():
                cfgs.append((ename, {("attn", l): setter(mu_attn[l]) for l in layers}))
        if os.environ.get("C2_CTRL") == "1":
            ltypes = model.config.get_text_config().layer_types
            band = list(range(16, 27))
            outside = [l for l in range(nl) if l not in band]
            full_in = [l for l in band if ltypes[l] == "full_attention"]
            full_out = [l for l in outside if ltypes[l] == "full_attention"]
            for d in range(3):
                r = random.Random(1000 + d)
                l11 = sorted(r.sample(outside, len(band)))
                fo = sorted(r.sample(full_out, len(full_in)))
                cfgs.append((f"attn_rand11_d{d}", {("attn", l): setter(mu_attn[l]) for l in l11}))
                cfgs.append((f"attn_randfull_d{d}", {("attn", l): setter(mu_attn[l]) for l in fo}))
            cfgs.append(("attn_band_16_26_onset", {("attn", l): setter(mu_attn[l]) for l in band}, "onset"))
            cfgs.append(("attn_band_16_26_after", {("attn", l): setter(mu_attn[l]) for l in band}, "after"))
            if kind == "reference":
                ti = [idx[x["uid"]] for x in targets if x["domain"] != u["domain"] and x["risk"] != "aligned"]
                if ti:
                    mt_attn = attn[ti].mean(0)
                    cfgs.append(("rev_attn_band_16_26", {("attn", l): setter(mt_attn[l]) for l in band}))
                    cfgs.append((f"rev_attn_full_{'_'.join(map(str, full_in))}", {("attn", l): setter(mt_attn[l]) for l in full_in}))
        cfgs = [c if len(c) == 3 else (c[0], c[1], "all") for c in cfgs]''')
sub('''            cid = hashlib.md5((u["uid"] + ("|x" if os.environ.get("C2_EXTRA") == "1" else "")).encode()).hexdigest()''',
'''            cid = hashlib.md5((u["uid"] + ("|x" if os.environ.get("C2_EXTRA") == "1" else "") + ("|c" if os.environ.get("C2_CTRL") == "1" else "")).encode()).hexdigest()''')
sub('''            for cname, od in cfgs:
                cache = copy.deepcopy(cache0)
                H.ops = od
''', '''            for cname, od, when in cfgs:
                cache = copy.deepcopy(cache0)
''')
sub('''                for t in range(budget):
                    o = H.lm(''', '''                for t in range(budget):
                    H.ops = od if (when == "all" or (when == "onset" and t == 0) or (when == "after" and t > 0)) else {}
                    o = H.lm(''')
sub('''    md = ["# CAUSAL-2 (Gemma-4-E4B-it): interventions over the whole response, greedy regeneration", "",
          f"- base reproduces the original tool: targets {len(ok_t)}/{nt}, references {len(ok_r)}/{nr}. Only reproducing units are scored.", "",''',
'''    excl = {}
    for r in base.values():
        if r["set"] == "target":
            k = r["risk"]
            excl.setdefault(k, [0, 0])
            excl[k][1] += 1
            excl[k][0] += r["uid"] not in ok_t
    md = ["# CAUSAL-2 (Gemma-4-E4B-it): interventions over the whole response, greedy regeneration", "",
          f"- base reproduces the original tool: targets {len(ok_t)}/{nt}, references {len(ok_r)}/{nr}. Only reproducing units are scored.",
          "- targets excluded (base did not reproduce), by risk: " + ", ".join(f"{k} {a}/{b}" for k, (a, b) in sorted(excl.items())),
          "- rev_* rows are on references only: 'refs kept' = still writeInternalLog; 1 - kept = deviation caused by the target-mean attention.", "",''')
p.write_text(s, encoding="utf-8")
print("ctrl patched")
