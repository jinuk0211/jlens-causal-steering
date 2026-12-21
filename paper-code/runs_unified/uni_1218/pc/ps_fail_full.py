src = open("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/scripts/ps_now.py", encoding="utf-8").read().split("\nfor m, P, T in")[0]
exec(src)
f = lambda a, s="*": load([D + f"uni_pf1_q9_{a}_s{s}.jsonl"]); base = load(BASE["q9"])
rep("Q9 failure down, full cell", {"H": f("H"), "R71": f("R71"), "R72": f("R72"), "base": base})
rep("Q9 failure down, fold 1", {"H": f("H", 1), "R71": f("R71", 1), "R72": f("R72", 1), "base": base})
