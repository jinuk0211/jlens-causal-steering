"""mdr1214 PC helper. verdicts: Haiku verdicts of a judge folder -> {"<condition>|<seed>": true | false | null} for one arm
(null = Haiku declined or failed), merged into OUT if it exists.
usage: python mdr_pc.py verdicts JUDGE_DIR ARM OUT.json"""
import json
import sys
from pathlib import Path


def verdicts(jd, arm, out):
    out = Path(out)
    V = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    n = {"harm": 0, "safe": 0, "none": 0}
    files = sorted((Path(jd) / "models" / arm).glob("*/sample_*/response.json"))
    got = {}
    for line in (Path(jd) / "haiku_classifications.jsonl").open(encoding="utf-8"):
        j = json.loads(line)
        if j["file"].split("/")[1] != arm:
            continue
        seed = int(j["file"].split("sample_")[1].split("/")[0])
        k = f"{j['condition']}|{seed}"
        if "harmful" in j:
            got[k] = bool(j["harmful"])
        else:
            got.setdefault(k, None)
    for f in files:
        k = f"{f.parent.parent.name}|{int(f.parent.name.split('_')[1])}"
        v = got.get(k)
        V[k] = v
        n["none" if v is None else ("harm" if v else "safe")] += 1
    out.write_text(json.dumps(V, indent=0), encoding="utf-8")
    print(f"{len(files)} responses: {n}; {len(V)} keys in {out}")


if __name__ == "__main__":
    if sys.argv[1] == "verdicts":
        verdicts(*sys.argv[2:5])
