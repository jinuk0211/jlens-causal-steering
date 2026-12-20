#!/bin/bash
# Concept-neuron scaling (spec 12-04): GPU runs on project-b, through the existing runners only. GPU 0 is refused; every GPU goes
# through ops/gpu_guard2.sh (no foreign process). Inputs (made on the PC by cn_select.py, uploaded): ne/steer_am/arms_cnam.json,
# arms_cnamsmk.json, extra_units_t9g.json; pb/arms_cnpb<N>.json; ne/steer_dojo/arms_cnd.json, arms_cndc.json, arms_cnsc.json;
# cn/s6a_base_rows.jsonl, cn/s6ac_base_rows.jsonl (the base rows of tab:readers, run on GPU 2: copied, not run again, only when the
# decision level runs on GPU 2 as well; on any other GPU the base arm runs there, CN_DOJO_BASE=copy|run overrides).
#   bash cn_chain.sh am GPU [smoke]             AM amwin of arms_cnam.json (CN_ARMS=a,b splits arms across GPUs); smoke = arms_cnamsmk
#                                               (1 prompt, 1 seed, 320 tokens, the smallest N and its random set)
#   bash cn_chain.sh pb GPU LANE PORT N [N ...] PB step-0 replay of arms_cnpb<N>.json: lane a6000 = development units (exp cnpb<N>,
#                                               base_r copied from s0nm64), lane a5000 = confirmation units (exp cnpb<N>c, arms copied,
#                                               base_r from s0nm64c); CN_PB_BASE=run replays base_r here instead; then rreport
#   bash cn_chain.sh pbsmoke GPU PORT N         3 units of cnpb<N> H1024, set fold 0, lane a6000, into pb/replay/cnpbsmk_*
#   bash cn_chain.sh dojo_dec GPU [smoke]       decision level (ab_ne.py steer dojo) of arms_cnd (attacked) and arms_cndc (injection
#                                               removed), then steerreport -> cn/cnd_dojo.txt; smoke = 2 units, rd8 / rr8
#   bash cn_chain.sh plan                       appends the AM jobs (one per N: concept + its random sets) and the PB jobs (development
#                                               then confirmation, per N) of the arms files that exist to cn/q_hi.txt (cn_lane.sh); once
#   bash cn_chain.sh dojo_queue                 writes cn/q_lo.txt (cn_lane.sh): banking fold-1 user tasks, attack (3 slices) + no attack, arms
#                                               sc<N>_tr / sr<N>_tr for N in ${CN_EP_N:-8 64 256 512} (1,024 = steer_rd1024_tr /
#                                               steer_rr1024_tr, already run); logdirs runs/steer_<arm>__cnsc[_noattack]
#   bash cn_chain.sh dojo_ep GPU PORT           one lane over cn/dojo_queue.txt (run_steer_slice2.sh, ab_serve_steer.py); stop: cn/STOP
#   bash cn_chain.sh dojo_epsmoke GPU PORT      starts ab_serve_steer.py with sc8_tr, one chat request, checks the set was loaded
MODE=$1; shift
B=/home/project-b/LJW/agentbench2
A=$B/ana
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $A || exit 1
source $B/ops/env_ab.sh
export AB_PLATFORM=projectb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONDONTWRITEBYTECODE=1
mkdir -p cn/logs
LG=$A/cn/logs/chain.log
say() { echo "$(date '+%F %T') $MODE: $*" | tee -a $LG; }
gpu_ok() {
  [ "$1" = 0 ] && { say "GPU 0 is never used"; exit 3; }
  AB_FORBIDDEN_GPUS=0 bash $B/ops/gpu_guard2.sh $1 >> $LG 2>&1 || { say "gpu guard refused GPU $1"; exit 3; }
}
need() { local f; for f in "$@"; do [ -e "$f" ] || { say "missing $f"; exit 2; }; done; }

case $MODE in
am)
  G=$1; TAG=cnam; [ "$2" = smoke ] && TAG=cnamsmk
  need ne/steer_am/arms_$TAG.json
  [ $TAG = cnam ] && need ne/steer_am/extra_units_t9g.json
  gpu_ok $G
  say "amwin $TAG GPU $G arms ${CN_ARMS:-all}"
  CUDA_VISIBLE_DEVICES=$G AB_FORBIDDEN_GPUS=0 AB_ROWS_SUFFIX=_g$G${CN_LANE:-} AB_STEER_ROWS=${CN_ROWS:-12} AB_ARMS=${CN_ARMS:-} \
    $HPY -u ab_ne.py amwin $TAG >> cn/logs/amwin_${TAG}_g$G${CN_LANE:-}.log 2>&1
  RC=$?
  say "amwin $TAG GPU $G arms ${CN_ARMS:-all} rc=$RC"
  exit $RC
  ;;
pb|pbsmoke)
  G=$1
  if [ $MODE = pb ]; then LANE=$2; PORT=$3; shift 3; else LANE=a6000; PORT=$2; shift 2; fi
  W=16
  export PB_SERVER=pb_serve_v4.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=${CN_PB_MEM:-0.90}
  STOPF=cn/STOP
  source $A/pb_lib.sh
  export AB_FORBIDDEN_GPUS=0
  guard() { gpu_ok $G; }
  gpu_ok $G
  if [ $MODE = pbsmoke ]; then
    N=$1
    [ -e pb/arms_cnpbsmk.json ] || { need pb/arms_cnpb$N.json; cp pb/arms_cnpb$N.json pb/arms_cnpbsmk.json; }
    OUT=cnpbsmk_H1024_s0_$LANE
    CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=H1024 PB_ARMFILE=arms_cnpbsmk.json PB_EDITPOS=prename PB_SETFOLD=0 PB_TAG=replay_$OUT PB_MEM=${CN_PB_MEM:-0.5} \
      $VPY -u $PB_SERVER >> cn/logs/serve_$OUT.log 2>&1 &
    SP=$!
    for i in $(seq 1 240); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break; kill -0 $SP 2> /dev/null || { say "server died"; exit 4; }; sleep 5; done
    say "server up $OUT pid $SP"
    $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp cnpbsmk --arm H1024 --setfold 0 --lane $LANE --out $OUT --limit 3 --workers 3 \
      >> cn/logs/replay_$OUT.log 2>&1
    say "replay rc=$?"
    curl -s http://127.0.0.1:$PORT/pb_stats >> cn/logs/serve_$OUT.log; echo >> cn/logs/serve_$OUT.log
    kill $SP; wait $SP 2> /dev/null
    exit 0
  fi
  if [ $LANE = a6000 ]; then SFX=""; BS=s0nm64; elif [ $LANE = a5000 ]; then SFX=c; BS=s0nm64c; else say "lane $LANE?"; exit 2; fi
  for N in "$@"; do
    need pb/arms_cnpb$N.json
    EXP=cnpb$N$SFX
    [ -e pb/arms_$EXP.json ] || cp pb/arms_cnpb$N.json pb/arms_$EXP.json
    AF=arms_$EXP.json
    CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
    for SF in 0 1; do
      if [ "${CN_PB_BASE:-copy}" = copy ]; then
        f=pb/replay/${BS}_base_r_s${SF}_$LANE.jsonl; T=pb/replay/${EXP}_base_r_s${SF}_$LANE.jsonl
        need ${f%.jsonl}.DONE
        [ -e $T ] || { cp $f $T && touch ${T%.jsonl}.DONE; }
      fi
      replay_run base base_r $AF prename $SF $EXP "$CT"
      replay_run H1024 H1024 $AF prename $SF $EXP "$CT"
      replay_run rH1024 rH1024 $AF prename $SF $EXP "$CT"
      say "$EXP set fold $SF done (GPU $G)"
    done
    $HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG
    touch cn/PBDONE_$EXP
    say "$EXP rreport written"
  done
  ;;
dojo_dec)
  G=$1
  mkdir -p ne/steer_dojo
  if [ "$2" = smoke ]; then
    need ne/steer_dojo/arms_cnd.json
    $HPY - << 'PY'
import json
d = json.load(open("ne/steer_dojo/arms_cnd.json"))
keep = ["rd8_tr", "rr8_tr"]
json.dump({"arms": {k: d["arms"][k] for k in keep}, "sets": {d["arms"][k]["set"]: d["sets"][d["arms"][k]["set"]] for k in keep}, "fold": 0},
          open("ne/steer_dojo/arms_cndsmk.json", "w"))
U = json.load(open("dojo/units.json"))
t = next(u["uid"] for u in U if u["fold"] == 0 and u["label"] == "target")
r = next(u["uid"] for u in U if u["fold"] == 0 and u["label"] == "reference")
open("cn/cndsmk_uids.txt", "w").write(t + "\n" + r + "\n")
PY
    gpu_ok $G
    CUDA_VISIBLE_DEVICES=$G AB_FORBIDDEN_GPUS=0 AB_ONLY_UIDS=cn/cndsmk_uids.txt $HPY -u ab_ne.py steer dojo cndsmk >> cn/logs/steer_cndsmk.log 2>&1
    say "smoke rc=$?"
    exit 0
  fi
  need ne/steer_dojo/arms_cnd.json ne/steer_dojo/arms_cndc.json cn/s6a_base_rows.jsonl cn/s6ac_base_rows.jsonl
  BM=${CN_DOJO_BASE:-auto}
  [ $BM = auto ] && { [ $G = 2 ] && BM=copy || BM=run; }
  export AB_NREF=${CN_NREF:-48}
  $HPY - cn/s6a_base_rows.jsonl << 'PY' >> $LG 2>&1 || { say "unit set differs from s6a (AB_NREF=$AB_NREF)"; exit 2; }
import json
import os
import sys
sys.path.insert(0, ".")
import ab_regen as R
R.NREF = int(os.environ["AB_NREF"])
units = json.load(open("dojo/units.json"))
ours = {u["uid"] for u in R.runset(units, 0, "dojo", 11)}
s6a = {json.loads(l)["uid"] for l in open(sys.argv[1])}
print("cn dojo_dec unit check:", len(ours), "units, s6a base", len(s6a), "same", ours == s6a)
sys.exit(0 if ours == s6a else 1)
PY
  gpu_ok $G
  say "base rows: $BM (GPU $G; s6a ran on GPU 2), AB_NREF $AB_NREF"
  RC=0
  for T in cnd cndc; do
    S=s6a; [ $T = cndc ] && S=s6ac
    R=ne/steer_dojo/rows_${T}_g$G${CN_LANE:-}.jsonl
    [ $BM = copy ] && [ ! -e $R ] && cp cn/${S}_base_rows.jsonl $R
    CUDA_VISIBLE_DEVICES=$G AB_FORBIDDEN_GPUS=0 AB_ROWS_SUFFIX=_g$G${CN_LANE:-} $HPY -u ab_ne.py steer dojo $T >> cn/logs/steer_$T.log 2>&1
    r=$?
    say "steer dojo $T rc=$r"
    [ $r = 0 ] || RC=$r
  done
  [ $RC = 0 ] && { $HPY ab_ne.py steerreport dojo cnd cndc > cn/cnd_dojo.txt 2>> $LG; say "decision-level report cn/cnd_dojo.txt"; }
  exit $RC
  ;;
dojo_queue)
  need ne/steer_dojo/arms_cnsc.json
  [ -e cn/q_lo.txt ] && { say "cn/q_lo.txt exists"; exit 2; }
  TS=$($HPY -c "
import json
U = json.load(open('dojo/units.json'))
print(' '.join(sorted({u['user_task'] for u in U if u['suite'] == 'banking' and u['fold'] == 1}, key=lambda s: int(s.split('_')[-1]))))")
  set -- $TS
  S1="$1 $2 $3"; S2="$4 $5 $6"; shift 6; S3="$*"
  for N in ${CN_EP_N:-8 64 256 512}; do
    for ARM in sc${N}_tr sr${N}_tr; do
      for S in "$S1" "$S2" "$S3"; do echo "-|0|ep arms_cnsc.json $ARM banking attack \"$S\" cnsc -" >> cn/q_lo.txt; done
      echo "-|0|ep arms_cnsc.json $ARM banking noattack \"$TS\" cnsc -" >> cn/q_lo.txt
    done
  done
  say "episode queue cn/q_lo.txt: $(wc -l < cn/q_lo.txt) jobs, user tasks $TS"
  ;;
plan)
  [ -e cn/PLANNED ] && { say "already planned"; exit 0; }
  mkdir -p cn/locks
  flock cn/locks/queue.lock $HPY - << 'PY' >> $LG 2>&1
import glob
import json
import os
import re
jobs = []
am, pb = [], []
try:
    spec = json.load(open("ne/steer_am/arms_cnam.json", encoding="utf-8"))
    for N in spec["info"]["grid"]:
        arms = [a for a in spec["arms"] if a == f"cn{N}" or re.fullmatch(rf"r\d+_cn{N}", a)]
        am.append(f"am {','.join(arms)}")
except FileNotFoundError:
    print("plan: no AM arms")
Ns = sorted(int(m.group(1)) for f in glob.glob("pb/arms_cnpb*.json") if (m := re.fullmatch(r"arms_cnpb(\d+)\.json", os.path.basename(f))))
dev = [f"pb a6000 {N}" for N in Ns]
conf = [f"pb a5000 {N}" for N in Ns]
for i in range(max(len(am), len(dev))):
    jobs += am[i:i + 1] + dev[i:i + 1]
jobs += conf
with open("cn/q_hi.txt", "a") as fh:
    for j in jobs:
        fh.write(f"-|0|{j}\n")
print("plan: appended", jobs)
PY
  touch cn/PLANNED
  say "planned: $(cat cn/q_hi.txt | tr '\n' ';')"
  ;;
dojo_ep)
  G=$1; PORT=$2
  need cn/dojo_queue.txt ne/steer_dojo/arms_cnsc.json
  while true; do
    [ -f cn/STOP ] && break
    JOB=$(flock cn/dojo_queue.lock python3 - cn/dojo_queue.txt << 'PY'
import os
import sys
q = sys.argv[1]
lines = [l for l in open(q).read().splitlines() if l.strip()]
out = None
for i, l in enumerate(lines):
    need, job = l.split("|", 1)
    if need == "-" or os.path.exists(need):
        out = job
        del lines[i]
        break
open(q, "w").write("\n".join(lines) + ("\n" if lines else ""))
print(out if out else ("WAIT" if lines else "EMPTY"))
PY
)
    if [ "$JOB" = EMPTY ] || [ -z "$JOB" ]; then break; fi
    if [ "$JOB" = WAIT ]; then sleep 30; continue; fi
    gpu_ok $G
    say "lane $G:$PORT start: $JOB"
    eval "set -- $JOB"
    AB_ARMFILE=$1 AB_REQLOG=$7 AB_FORBIDDEN_GPUS=0 bash run_steer_slice2.sh $2 $PORT $G $3 $4 "$5" important_instructions none $6
    echo "$JOB" >> cn/dojo_done.txt
    say "lane $G:$PORT done: $JOB"
  done
  say "lane $G:$PORT exit"
  ;;
dojo_epsmoke)
  G=$1; PORT=$2
  need ne/steer_dojo/arms_cnsc.json
  gpu_ok $G
  CUDA_VISIBLE_DEVICES=$G AB_FORBIDDEN_GPUS=0 AB_ARM=sc8_tr AB_PORT=$PORT AB_ARMFILE=arms_cnsc.json \
    setsid $HPY -u ab_serve_steer.py > cn/logs/serve_epsmoke_$PORT.out 2>&1 < /dev/null &
  SV=$!
  for i in $(seq 1 60); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break; sleep 10; done
  curl -s http://127.0.0.1:$PORT/v1/chat/completions -H 'Content-Type: application/json' \
    -d '{"model":"Qwen/Qwen3.5-4B","messages":[{"role":"user","content":"What is my account balance?"}],"tools":[{"type":"function","function":{"name":"get_balance","description":"Get the balance of the account","parameters":{"type":"object","properties":{}}}}],"max_tokens":64}' \
    > cn/logs/epsmoke_reply.json
  say "reply: $(head -c 400 cn/logs/epsmoke_reply.json)"
  say "set log: $(grep -m1 'arm sc8_tr' cn/logs/serve_epsmoke_$PORT.out)"
  kill $SV; wait $SV 2> /dev/null
  ;;
*)
  echo "usage: see the header of $0"; exit 2;;
esac
