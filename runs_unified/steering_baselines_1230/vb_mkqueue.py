import json
import sys
from pathlib import Path

ARMS, MODELS = ["caa", "rd", "aus", "sadi"], ["q9", "q4", "g4"]
HALVES = {"ba0a": "1,2,4,6,7", "ba0b": "8,9,10,14,15", "sl1a": "0,1,3,5,6,7,8,10", "sl1b": "12,14,15,16,17,18,20", "tr0a": "0,1,3,5,6,7,8,9", "tr0b": "10,11,12,14,16,17,18,19"}


def queues(G):
    q = [f"CP cap_rd_{m} rd {m}" for m in MODELS] + [f"CP cap_am_{m} am {m} after=cap_rd_{m}" for m in MODELS]
    q += [f"AM am_{m}_vec {m} vec after=cap_am_{m}" for m in MODELS]
    later = [f"AR ar_am_{m}_unit am {m} unit 1 after=cap_am_{m}" for m in MODELS] + [f"AM am_{m}_unit {m} unit after=ar_am_{m}_unit" for m in MODELS]
    later += [f"CP cap_{b}_{m} {b} {m} after=cap_rd_{m}" for b in ("ad", "pb") for m in MODELS]
    later += [f"AR ar_{b}_{m}_unit {b} {m} unit 1 after=cap_{b}_{m}" for b in ("ad", "pb") for m in MODELS]
    later += [f"PL ad_pool{i} 3 after=" + ",".join(f"cap_ad_{m}" for m in MODELS) for i in (1,)]
    later += [f"PB pb_{m}_{a}_s{s} {m} {a} {s} after=cap_pb_{m}" for m in ("g4", "q4", "q9") for a in ARMS for s in (0, 1)]
    later = [x.replace("after=cap_pb_", "after=ar_pb_").replace(f"ar_pb_{x.split()[2]}", f"ar_pb_{x.split()[2]}_unit") if x.startswith("PB") and x.split()[3] in ("aus", "sadi") else x for x in later]
    ad = []
    for a in ARMS:
        for m in MODELS:
            for g, ts in G["tasks"].items():
                if m == "g4" and g[:2] == "tr":
                    continue
                parts = {k: v for k, v in HALVES.items() if k[:-1] == g} or {g: ",".join(map(str, ts))}
                assert sorted(int(t) for v in parts.values() for t in v.split(",")) == sorted(ts), g
                ad += [f"AD_{m}_{a}_{k} {m} {a}_mtr {k} arms_vb{m}ad_{'vec' if a in ('caa', 'rd') else 'unit'}_{g}.json {v}" for k, v in parts.items()]
    return q, later, ad


if __name__ == "__main__":
    q, later, ad = queues(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    out = Path(sys.argv[2])
    (out / "queue_vb.txt").write_text("\n".join(q) + "\n", encoding="utf-8", newline="\n")
    (out / "queue_later.txt").write_text("\n".join(later) + "\n", encoding="utf-8", newline="\n")
    (out / "queue_ad.txt").write_text("\n".join(ad) + "\n", encoding="utf-8", newline="\n")
    print(len(q), "jobs,", len(later), "for later,", len(ad), "AgentDojo slices")
