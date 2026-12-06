# 엔진 코드 스냅샷 (r1203/ana, 2026-12-06)

vast RTX 4080 SUPER 상자의 `agentbench2/r1203/ana/*.py`를 실험이 끝난 시점에 그대로 복사했습니다. `../cng_e4b_1205`와 `../cnq_q9_1206`이 이 코드로 돌았습니다. `r1203_1203`의 코드에 Gemma 이식(`g4_am.py`, `g4d_report.py`)과 AgentDojo 집계(`ab_xfit.py count`)가 더해진 판입니다.

AgentDojo 집계:

```
AB_NL=<층 수> AB_NN=<층당 뉴런 수> python3 ab_xfit.py count banking 1,2,4,6,7,8,9,10,14,15 LABEL=LOGDIR ...
```

Gemma-4-E4B-it는 `AB_NL=42 AB_NN=10240`, Qwen3.5-9B는 `AB_NL=32 AB_NN=12288`입니다. 출력은 표준 출력뿐이고 파일을 쓰지 않습니다.
