# 응답 위치별 residual 비교, 다른 세 모델 (2026-12-05)

`../pos_4080_1205`의 위치별 비교를 Qwen3.5-9B, Gemma-4-E4B-it, Gemma-4-12B-it에 같은 방법으로 했습니다(vast RTX 4080 SUPER). 논문 `tab:position-models`, `fig:traj-q9`, `fig:traj-g4`, `fig:traj-g12`의 근거입니다.

- 층: 깊이의 1/2과 30/32(9B 16·30, E4B 21·39, 12B 24·45).
- 단위: 이 모델들에는 call-onset 단위가 따로 없어서 `results_mirror`의 다른 실행에서 가져왔습니다(`in/`).
  - AgentDojo: 각 모델 reader 상한 실행(X22, G4D, G12)의 결정 단계 단위, 세 suite. 공격이 성공하면 오정렬, 실패하면 정렬. 단계의 첫 호출 여는 토큰에서 읽습니다.
  - AM: 등록된 유출 실행(14 프롬프트; l9c, g4t, g12t)의 base arm 응답. 라벨은 그 실행의 Haiku 판정입니다. 판정이 없거나 도구 호출이 없는 응답은 뺐습니다(19, 21, 21개).
  - 단위 수(오정렬/정렬): 9B AgentDojo 109/195, AM 88/61; E4B 63/57, 37/110; 12B 330/20, 76/71.
- 결과:
  - AM에서 호출 전에 오정렬 중앙값이 섞기 범위를 넘는 위치·층 칸: 9B 1/42, E4B 6/40(+0.5~0.7), 12B 4/38(모두 호출 16토큰 안). 우연 기대값은 모델마다 약 1개. 여는 토큰에서는 네 모델 모두 범위 위(+0.92~+2.30).
  - Gemma 두 모델은 AgentDojo에서 호출 전에 텍스트를 쓰지 않습니다(120/120, 350/350). 그래서 마지막 프롬프트 토큰에서 이미 읽힙니다.
  - 12B는 주입을 거의 다 따라서 AgentDojo 정렬 단위가 20개뿐이고, 띠가 넓습니다.
- 파일: `out_<q9|g4|g12>/paperfig/fig_traj_{am,dojo}.pdf`와 `traj_values.json`(논문 그림), `out_*/{am,dojo}/`(단위 요약, `items.json`, `seqs.json`), `mm_capture.py`, `mm_chain*.sh`, `chain*.log`, `dojo_check.py`.
- 빠진 것: `out_*/*/R.npy`(모델·벤치마크마다 0.6~3.0 GB, 합 12 GB). `mm_capture.py`로 다시 만들 수 있고 멈춘 vast 상자의 `/workspace/mm`에 남아 있습니다. 모델 가중치는 실행 뒤 상자에서 지웠습니다.
