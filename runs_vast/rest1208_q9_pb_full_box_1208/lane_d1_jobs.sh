#!/bin/bash
# rest1208 D1 on 13319 (12-08): AM order control amwin ordam (arms_ordam.json; T9e prompts, window 128-640, d 0.1) in the T9e environment
# (.venv_d1 = project-b tau2-steer pins: torch 2.8.0 cu128, transformers 5.20.2, fla 0.3.2), bf16. Jobs = seed blocks of d1/jobs.txt
# (AB_SEED_OFF, AB_SEEDS; blocks start at even offsets from 5000 so batches are T9e's two-seed batches); project-b GPU 1 runs 5040-5047.
# A GPU claims a job with mkdir d1/claim/<off>. Rows: ana/ne/steer_am/rows_ordam_v<G>_<off>.jsonl. usage: bash lane_d1_jobs.sh GPU
G=$1; S=/workspace/pbq; LG=$S/logs/lane_d1.log
[ -f $S/INSTALL_D1_OK ] || { echo "$(date '+%F %T') g$G no D1 env yet" >> $LG; exit 0; }
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=r3090 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=4
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
mkdir -p $S/d1/claim $S/d1/done
while read -r OFF N; do
  [ -z "$OFF" ] && continue
  [ -f $S/STOP_D1 ] && { say STOP_D1; exit 0; }
  mkdir $S/d1/claim/$OFF 2> /dev/null || continue
  say "D1 seeds $OFF+$N start"
  AB_ARMS=viow8_d0.1,pr8a_d0.1,pr8b_d0.1,pr8c_d0.1 AB_SEED_OFF=$OFF AB_SEEDS=$N AB_ROWS_SUFFIX=_v${G}_$OFF AB_STEER_ROWS=16 $S/.venv_d1/bin/python -u $S/d1ana/ab_ne.py amwin ordam >> $S/logs/amwin_ordam_g$G.log 2>&1
  RC=$?
  say "D1 seeds $OFF+$N rc=$RC"
  if [ $RC = 0 ]; then touch $S/d1/done/$OFF; else rmdir $S/d1/claim/$OFF; say "released $OFF"; exit 5; fi
done < $S/d1/jobs.txt
say "no D1 jobs left"
