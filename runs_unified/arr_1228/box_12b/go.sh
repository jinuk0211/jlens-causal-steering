#!/bin/bash
# arr1228 on the rented box: unpack the bundle, link venvs and models to the delta paths, start the lane, release each model's jobs once it is there.
# Order 4B, E4B, 9B, 12B: the 9B and then the 12B sit on /dev/shm (52 GB disk). Log: /workspace/arr/logs/go.log
A=/workspace/arr; P=/home/project-b/LJW; Z=$P/uni/arr1228; H=/workspace/.hf_home; Q=$Z/queue_box.txt
BM=$1
say() { echo "$(date -u '+%F %T') $*" >> $A/logs/go.log; }
exec 9> $A/go.lock; flock -n 9 || { say "already running"; exit 0; }
say "go start"
until [ -s $A/bundle.tar.gz ] && [ "$(md5sum $A/bundle.tar.gz | cut -c1-32)" = "$BM" ]; do sleep 5; done
if [ ! -e $A/UNPACKED ]; then
  tar xzf $A/bundle.tar.gz -C / --no-same-owner || { say "FAILED unpack"; exit 1; }
  mkdir -p $P/ontoloop $P/tau2-steer $P/.cache $H/hub
  ln -sfn $A/.venv_vllm $P/ontoloop/.venv; ln -sfn $A/.venv $P/tau2-steer/.venv; ln -sfn $H $P/.cache/huggingface
  cp $A/box_check.py $Z/srv/
  cp $Q $Z/queue_box.orig.txt
  { head -1 $Q; for m in q4 g4 q9; do grep -E "^PB [^ ]+ $m " $Q | sed "s/^/#hold_$m /"; done; grep '^PL ' $Q | sed 's/^/#hold_g12 /'; } > $Q.new
  a=$(grep -cE '^(PB|PL) ' $Q); b=$(grep -c '^#hold_' $Q.new)
  [ "$a" = "$b" ] && [ "$a" = 59 ] || { say "FAILED queue rewrite $a $b"; exit 1; }
  mv $Q.new $Q; touch $A/UNPACKED; say "unpacked, $a jobs held"
fi
release() { sed "s/^#hold_$1 //" $Q > $Q.tmp && mv $Q.tmp $Q; touch $A/REL_$1; say "released $1 ($(grep -cE '^(PB|PL) ' $Q) jobs open)"; }
left() { local n=0 id; for id in $(grep -E "^PB [^ ]+ $1 " $Z/queue_box.orig.txt | cut -d' ' -f2); do [ -e $Z/done/$id ] || [ "$(cat $Z/fail/$id 2> /dev/null | wc -l)" -ge 2 ] || n=$((n + 1)); done; echo $n; }
link_shm() { ln -sfn /dev/shm/hf/hub/$1 $H/hub/$1; }
F9=0; F12=0; LANE=0
while true; do
  if [ -e $A/ENV_OK_vllm ]; then
    [ -e $A/MODEL_OK_Qwen3.5-4B ] && [ ! -e $A/REL_q4 ] && release q4
    [ -e $A/MODEL_OK_gemma-4-E4B-it ] && [ ! -e $A/REL_g4 ] && release g4
    if [ $LANE = 0 ] && [ -e $A/REL_q4 ]; then
      LANE=1
      if ! kill -0 "$(cat $Z/state/lane_g0.pid 2> /dev/null)" 2> /dev/null; then
        cd $Z && setsid nohup bash srv/arr_lane_box.sh 0 > $A/logs/lane.out 2>&1 < /dev/null 9>&- & say "lane started"
      fi
    fi
  fi
  if [ $F9 = 0 ] && [ -e $A/ENV_OK_vllm ] && [ -e $A/ENV_OK_hf ] && [ ! -e $A/MODEL_OK_Qwen3.5-9B ]; then
    F9=1; say "fetch 9B"; bash $A/fetch_model.sh Qwen/Qwen3.5-9B c202236235762e1c871ad0ccb60c8ee5ba337b9a /dev/shm/hf 9>&- &
  fi
  if [ -e $A/MODEL_OK_Qwen3.5-9B ] && [ ! -e $A/REL_q9 ]; then link_shm models--Qwen--Qwen3.5-9B; release q9; fi
  if [ $F12 = 0 ] && [ -e $A/REL_q9 ] && [ "$(left q9)" = 0 ]; then
    F12=1; say "9B jobs over; remove the 9B copy, fetch 12B"
    rm -f $H/hub/models--Qwen--Qwen3.5-9B; rm -rf /dev/shm/hf/hub/models--Qwen--Qwen3.5-9B
    bash $A/fetch_model.sh google/gemma-4-12B-it 43c9d014b231474fa7212dbb48a762566c2b255d /dev/shm/hf 9>&- &
  fi
  if [ -e $A/MODEL_OK_gemma-4-12B-it ]; then link_shm models--google--gemma-4-12B-it; say "12B is there; E7 stays held until its comparison run is checked"; break; fi
  sleep 15
done
say "go end"
