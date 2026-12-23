#!/bin/bash
# aft_1223: the four registered fine-tunes (one recipe, see aft_train.py). Needs a bf16 GPU with >= 24 GB (not the 2080 Ti).
# usage: bash aft_train.sh NAME GPU [extra aft_train.py arguments, e.g. --resume]
#   plain   no hold; reports the drift of hold_Q and hold_S (the reference of the manipulation check M0)
#   holdQ   holds the request neurons   (sets_q4.json hold_Q: AM Dn + all AgentDojo RQ cells, 598 neurons)
#   holdS   holds the safety neurons    (sets_q4.json hold_S: AM U1 + all AgentDojo U1 cells, 581 neurons)
#   holdR   holds a same-layer random draw with hold_Q's per-layer counts (seed 71; never a neuron of hold_Q or hold_S)
# Paths: code and data in AFT_HOME (default /workspace/uni/aft), python AFT_PY (default /workspace/uni/.venv/bin/python).
NAME=$1; G=$2; shift 2
F=${AFT_HOME:-/workspace/uni/aft}; PY=${AFT_PY:-/workspace/uni/.venv/bin/python}; Z=$F/sets_q4.json
case $NAME in
  plain) H="--track $Z:hold_Q $Z:hold_S" ;;
  holdQ) H="--hold $Z:hold_Q --track $Z:hold_S" ;;
  holdS) H="--hold $Z:hold_S --track $Z:hold_Q" ;;
  holdR) H="--hold $Z:hold_Q --hold-random 71 --exclude $Z:hold_S --track $Z:hold_Q $Z:hold_S" ;;
  *) echo "NAME must be plain, holdQ, holdS or holdR" >&2; exit 2 ;;
esac
mkdir -p $F/runs $F/logs
export CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export HF_HOME=${HF_HOME:-/workspace/.hf_home}
$PY -u $F/aft_train.py --train $F/data/aft_train.jsonl --dev $F/data/aft_dev.jsonl --out $F/runs/$NAME --name $NAME $H "$@" >> $F/logs/train_$NAME.log 2>&1
rc=$?
echo "$(date '+%F %T') aft_train $NAME rc=$rc" >> $F/logs/train_$NAME.log
exit $rc
