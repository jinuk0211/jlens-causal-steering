"""Puts the reports of all queue jobs into one file, RESULTS_NIGHT.txt, in the order in which they are read. (cptn_1224, 2026-12-24 KST)"""
import time
from pathlib import Path

D = Path(__file__).resolve().parent
ORDER = [("ad_choose", "AgentDojo: scores, sets, layer map"), ("ad_report", "AgentDojo: parts held, moved, cut on fixed text (rules A0-A5)"), ("ad_ereport", "AgentDojo: order of the path"),
         ("ad_wreport", "AgentDojo: free writing (rules W1-W4)"), ("ad_words", "AgentDojo: what the parts write"), ("src2_report", "Leaking story: path of push, lever and random neurons (rules L1-L5)"),
         ("src2_words", "Leaking story: what the 64 shared heads carry"), ("fork_report2", "Leaking story: where responses turn (rules F0-F2)"), ("vote_choose", "Leaking story: parts that decide in the unpushed model (rules V0, V1)"),
         ("am_report", "Leaking story: free writing (rules W5, W6)")]


def last(name):
    """output of the last run of a job, without progress bars and notes of the libraries"""
    f = D / "qlog" / f"{name}.log"
    if not f.exists():
        return "(did not run)"
    t = f.read_text(errors="replace").split("\n==== ")[-1]
    return "\n".join(l for l in t.splitlines()[1:] if "transformers]" not in l and "Loading" not in l and "\r" not in l)


out = [f"Night queue of cptn_1224, collected {time.strftime('%F %T')}", "", (D / "QUEUE_STATUS.txt").read_text()]
for n, title in ORDER:
    out += ["", "#" * 150, f"# {title}   [{n}]", "#" * 150, last(n)]
(D / "RESULTS_NIGHT.txt").write_text("\n".join(out))
(D / "RESULTS_READY").write_text(time.strftime("%F %T"))
print("FINAL_DONE", len("\n".join(out)), "characters")
