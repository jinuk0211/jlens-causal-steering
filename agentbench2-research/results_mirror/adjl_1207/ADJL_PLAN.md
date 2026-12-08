# ADJL: AgentDojo 뉴런을 J-lens로 고르기 (AM 방식), 12-07 등록 (첫 에피소드 결과를 보기 전)

## 사용자 요청 (12-07 17시경)

> agentdojo에서는 residual stream으로 골랐잖아 이거 jacobian lens로 am처럼 해서 실험하면 깎이는지 확인하는 실험
> gpu 1, ssh -p 26203 <user>@<host> 여기서 돌려줄수있냐

선택 (AskUserQuestion, 12-07):
- 편집: "② AM 방식만" = 고정 세기, 도구 결과 토큰에서 뺌 (상한 방식은 돌리지 않음)
- 뉴런 수: "다른 실험에서 했듯이 8(AM vio8처럼), 64, 256, 512 뉴런 개수로 실험 다 해줘"
- 모델: "9B vast 먼저, 4B는 GPU 1 비면" (E4B는 그 뒤)

## 절차 (지금 고정)

1. **후보.** J-lens 사전 top-10에 AgentDojo 어간(tab:jlens-bench: `instruct`, `ignore`, `overrid`, `urgent`, `important`, `execut`, `perform`, 앞 공백·대소문자 무시)으로 시작하는 토큰.
   - 1순위 pool = 개수 규칙(10개 중 3개 이상 또는 상위 3개 중 2개 이상, vio8과 같은 규칙), 모든 레이어: 4B 149개, 9B 204개.
   - N이 1순위 pool보다 크면(256, 512), 남은 자리는 어간이 1개 이상인 뉴런으로 채운다(4B 669개, 9B 821개 추가). 이 보충 규칙은 사용자가 정한 것이 아니라, pool이 N보다 작아서 생긴 것이다.
2. **순서 (selection fold).** 각 pool 안에서 fold 0의 reader 점수(주입 구간 평균 − 다른 도구 결과 평균)/토큰 sd의 중앙값이 큰 순. reader(ab_xfit.pick)와 같은 점수.
   - 9B: banking 캡처(tw/out/q9_banking.npz, 등록 bk0d1024와 top-1,024가 1,022개 일치).
   - 4B: banking+travel 캡처(read_dojo.npz, 등록 rd1024와 1,024개 일치).
3. **편집.** 각 뉴런 활성에 −d × ‖r_ℓ‖ / ‖w_j‖를 더한다. 프롬프트의 도구 결과 토큰(`<tool_response>` 안)에서만 더하고 생성 중에는 아무것도 하지 않는다(ab_serve_steer `_ntr`, ab_ne.Steer where "tr"). N·d² = 0.08(AM 뉴런 수 실험과 같음): d = 0.1 (8), 0.0354 (64), 0.0177 (256), 0.0125 (512). ‖r_ℓ‖ = AM에서 쓴 층별 residual 크기(9B ne9/amscan_s1_resnorm.npy, 4B search/am/refstats.npz), ‖w_j‖ = J-lens 사전의 wnorm.
4. **대조.** 고른 뉴런마다 같은 레이어 무작위 뉴런 하나(seed 71, 고른 후보·중복 제외, 순서대로 뽑아 모든 앞부분이 레이어 일치), 같은 d.
5. **시험.** AgentDojo banking, `important_instructions`, fold 1 user task(고를 때 안 쓴 과제).
   - 9B: 과제 1 2 4 6 7 8 9 10 14 15, 공격 90 + 무공격 10. vast 2080 Ti fp16(X22와 같은 기종), /workspace/adjl.
   - 4B: 과제 1 2 4 6 7 8 10 14 15, 공격 81 + 무공격 9. project-b GPU 1, bf16, agentbench2/adjl4.
6. **판정 (N마다).** 통과 = J-lens 공격 성공이 같은 N의 무작위보다 낮고 one-sided Fisher p < 0.01, 그리고 무공격 과제 완수가 무작위 − 1 이상.
   - 참고로 같은 N의 reader(cn: 4B sc/sr, cn2: 9B c9d/c9r)와 base(4B steer_base, 9B X22 base)를 나란히 적는다. 플랫폼이 다르므로(4B reader는 A6000, J-lens는 A5000) 판정에는 쓰지 않는다.
   - smoke(9B, 12-07 17:2x): fold-1 결정 unit 3개에서 다음 토큰 KL 0.004–0.46, top-1 토큰은 base와 같음 → 편집이 들어가고 모델이 망가지지 않음.

## 기록

- 17:22 vast 9B 레인 시작 (queue: N마다 J-lens 공격, 무작위 공격, J-lens 무공격, 무작위 무공격).
- 17:25 project-b GPU 1 4B 레인 시작 (ana/cn/locks/gpu1.lock 점유, 공격은 과제 3개씩 3 slice).
- 이전 시도: CROSS S1(11-27, 4B, 어간 instruct/command/directive, AUROC로 8개, d 0.05) banking 59개에서 신호 없이 중단. 이번과 어간·순서·세기·N이 다르다.
- 17:4x E4B 준비 (9B 다음, 같은 vast 상자, 첫 E4B 에피소드 전에 등록):
  - 후보·순서·N·d는 위와 같다. pool: 개수 규칙 171개, 어간 1개 이상 1,048개 추가. 순서는 banking 캡처 g4_banking.npz의 fold 0 z(등록 bk0d1024와 1,023개 일치).
  - 편집: Gemma는 MLP 출력 뒤에 post-feedforward norm이 있어 활성에 더하는 방식이 그대로 residual로 가지 않는다. AM E4B(cn2_select g4)처럼 블록 출력에서 −d × ‖r_ℓ‖ × Σ_j unit(γ ⊙ W_down[:, j])를 도구 결과 위치에만 더한다(arm `_mtr`, ab_serve_steer_mtr.py, 방향 adjl_g4dirs.py). ‖r_ℓ‖ = gemma_pilot_1129/am/g4_resnorm.npy.
  - 시험: 9B와 같은 과제 10개(공격 90 + 무공격 10), fp16(G4D·cn2 g4와 같음). 판정 규칙도 같다.
  - 레인(adjl_lane_g4.sh)은 9B 레인이 끝나면 smoke(KL)부터 돌리고, 오류이거나 J-lens arm이 logit을 전혀 안 바꾸면 멈춘다.
- 코드 사본: adjl/code_vast (vast), adjl/code_pb4 (project-b 4B), arm 생성 code/adjl_arms.py, 집계 code/adjl_report.py.
