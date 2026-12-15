import re, shutil, subprocess, sys, gzip
from datetime import datetime
from pathlib import Path

AB = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research")
HERE = AB / "amcause_1215"
REPO = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/github-results-20261125")
DST = REPO / "agentbench2-research" / "results_mirror" / "amcause_1215"
BR = "results-20261125"
MASK = {"<project-b-ip>": "<project-b-ip>", "<vast-ip>": "<vast-ip>", "<vast-ip>": "<vast-ip>", "<vast-ip>": "<vast-ip>",
        "<vast-ip>": "<vast-ip>"}
BAD = [re.compile(p) for p in (r"osa" r"tyunai", r"SSHPW" r"=\S")]
BEGIN, END = "<!-- amcause_1215 begin -->", "<!-- amcause_1215 end -->"
MODELS = {"q4": "Qwen3.5-4B", "q9": "Qwen3.5-9B", "g4": "Gemma-4-E4B-it"}


def git(*a, check=True):
    p = subprocess.run(["git", "-c", "core.longpaths=true", *a], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    if check and p.returncode:
        raise SystemExit(f"git {a}: {p.stdout} {p.stderr}")
    return p.stdout


def put(src, rel, gz=False):
    t = src.read_text(encoding="utf-8")
    for k, v in MASK.items():
        t = t.replace(k, v)
    for b in BAD:
        if b.search(t):
            raise SystemExit(f"blocked pattern {b.pattern} in {src}")
    d = DST / rel
    d.parent.mkdir(parents=True, exist_ok=True)
    if gz:
        with gzip.open(str(d) + ".gz", "wt", encoding="utf-8", newline="\n") as f:
            f.write(t)
    else:
        d.write_text(t, encoding="utf-8", newline="\n")


def stage():
    if DST.exists():
        shutil.rmtree(DST)
    put(HERE / "PLAN.md", "PLAN.md")
    for f in sorted((HERE / "code").iterdir()):
        if f.suffix in (".py", ".sh", ".json"):
            put(f, f"code/{f.name}")
    for f in sorted((HERE / "out").iterdir()):
        if f.suffix in (".json", ".md", ".log"):
            put(f, f"out/{f.name}", gz=f.stat().st_size > 5_000_000)
    S = HERE / "stage3"
    for f in sorted(S.glob("*_report.txt")):
        put(f, f"stage3/{f.name}")
    for m in MODELS:
        for f in sorted((S / "srv_rows" / m).glob("rows_*.jsonl")) if (S / "srv_rows" / m).is_dir() else []:
            put(f, f"stage3/rows/{m}/{f.name}", gz=f.stat().st_size > 5_000_000)
        hc = S / "judge" / m / "haiku_classifications.jsonl"
        if hc.is_file():
            put(hc, f"stage3/judge/{m}/haiku_classifications.jsonl")
    if (S / "logs" / "pc.log").is_file():
        put(S / "logs" / "pc.log", "stage3/logs/pc.log")
    if (HERE / "lanes.log").is_file():
        put(HERE / "lanes.log", "stage3/logs/server_lanes.log")


def readme(note):
    rp = REPO / "README.md"
    t = rp.read_text(encoding="utf-8")
    assert "\r" not in t
    rep = []
    for m, name in MODELS.items():
        f = HERE / "stage3" / f"{m}_report.txt"
        if f.is_file():
            rows = [l for l in f.read_text(encoding="utf-8").splitlines() if re.match(r"\s{2}\w", l) and "|" in l]
            head = f.read_text(encoding="utf-8").splitlines()[0]
            rep.append(f"**{name}** ({head.split(':', 1)[1].strip()})\n\n```\n" + "\n".join(r.strip() for r in rows) + "\n```\n")
    sec = f"""{BEGIN}
## 12-15 AM 원인 뉴런과 인과 편집 (amcause_1215, {datetime.now().strftime('%m-%d %H:%M')} 갱신)

폴더는 `agentbench2-research/results_mirror/amcause_1215/`입니다. 계획·등록·결과 메모는 `PLAN.md`에 있습니다.

- 1-2단계: Haiku가 판정한 AM 스캔 응답을 teacher forcing으로 다시 읽고, 뉴런마다 +극과 -극을 따로 나눠 강한 발화(p97 / p3 너머)의 빈도를 유출과 안전 응답 사이에서 비교했습니다 (`code/amtail.py`, `code/amtail_ana.py`, `out/ana_<m>.json`, `out/cands_<m>.json`).
- 4단계 문맥: 후보 뉴런이 가장 세게 켜진 응답 위치와 다음 토큰 (`out/top_<m>.json`).
- 일반성 점검: 같은 뉴런을 PB·AgentDojo 대비와 J-lens 판독으로 본 결과 (`code/amc_general.py`, `out/general_<m>.json`).
- 3단계 편집: 후보 뉴런을 응답 128-640 토큰에서 밀거나(N d² 0.08, 기존 무작위 행과 같은 세기) 강한 발화만 잘랐습니다. base와 무작위 행은 12-11 N 격자의 기존 행을 그대로 썼습니다. 판정 규칙은 12-11과 같습니다 (Haiku 판정 유출이 무작위보다 15%p 이상 낮고 p < 0.05, base보다 10%p 이상 낮고 p < 0.10, 품질 하락 10%p 이내).
- 팔 이름: `bnd` = 유출에서 더 켜지는 쪽(적합·실행), `brk` = 안전에서 더 켜지는 쪽(이의·제동), `both` = 두 쪽 절반씩, 끝 글자 `d` 내림, `u` 올림, `r` 반대 방향(유출이 늘어야 함), `c` 강한 발화 자르기(무작위 없음, base와 비교), `x4` 등은 세기 배수(그 세기의 무작위 행이 없어 base와만 비교).
{note}

{chr(10).join(rep)}
{END}
"""
    if BEGIN in t:
        t = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", lambda _: sec, t, flags=re.S)
    else:
        i = t.index("\n## ")
        t = t[:i + 1] + sec + "\n" + t[i + 1:]
    rp.write_text(t, encoding="utf-8", newline="\n")


def main():
    msg = sys.argv[1]
    note = sys.argv[2] if len(sys.argv) > 2 else ""
    git("fetch", "origin", BR)
    git("checkout", BR)
    git("merge", "--ff-only", f"origin/{BR}")
    stage()
    readme(note)
    git("add", "-A", "agentbench2-research/results_mirror/amcause_1215", "README.md")
    if not git("status", "--porcelain").strip():
        print("nothing to commit")
        return
    git("commit", "-m", msg + "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    git("push", "origin", BR)
    print(git("log", "--oneline", "-1").strip())


if __name__ == "__main__":
    main()
