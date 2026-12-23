#!/bin/bash
# aft_1223 setup and preflight on a uni_1218-style box (/workspace/uni, see uni_1218/box/bootstrap.sh). Idempotent; changes nothing of uni:
# it only creates /workspace/uni/aft and the per-model AM result folders ana/neq4_aft_<NAME>/steer_am (copies of the registered arms files).
# usage: bash aft_setup.sh [RESULTS_MIRROR]   RESULTS_MIRROR = a checkout of agentbench2-research/results_mirror that holds
#        t5g4_bulk_1210/q4am_base (the registered Qwen3.5-4B AM base rows); default /workspace/uni/code/results/agentbench2-research/results_mirror
SRC=$(cd "$(dirname "$0")" && pwd)
S=${AFT_S:-/workspace/uni}; F=$S/aft; D=$S/ab/rb/dojo; AMA=$S/ab/r1203/ana; HFH=${AFT_HF_HOME:-/workspace/.hf_home}
RM=${1:-$S/code/results/agentbench2-research/results_mirror}
bad=0
ok() { echo "ok      $*"; }
miss() { echo "MISSING $*"; bad=$((bad + 1)); }
need() { if [ -e "$1" ]; then ok "$1"; else miss "$1  ($2)"; fi; }
mkdir -p $F/runs $F/logs $F/claim $F/done $F/fail $F/acts $F/data $F/reg/am_base
if [ "$SRC" != "$F" ]; then cp $SRC/aft_*.py $SRC/aft_*.sh $SRC/sets_q4.json $F/ && ok "code copied to $F"; fi
for q in $SRC/queue_*.txt; do [ -f $q ] && cp $q $F/; done
# registered arms files (md5 of the results mirror, uni_1218/arms)
chk() {  # file md5
  if [ ! -f "$1" ]; then miss "$1  (registered arms file)"; return; fi
  m=$(md5sum "$1" | cut -d' ' -f1)
  if [ "$m" = "$2" ]; then ok "$1"; else echo "DIFFERS $1 md5 $m, registered $2"; bad=$((bad + 1)); fi
}
chk $AMA/neq4/steer_am/arms_uniamb016q4.json 5bcdf95e1baf7f09730b67271881121e
chk $AMA/neq4/steer_am/arms_unip2amb016q4.json c5a4e6074df22072b91b83a683a6c26f
chk $D/ana_c/ne/steer_dojo/arms_unib016r71q4ad.json f5a778df1907a48979b4973aad934841
chk $D/ana_c/ne/steer_dojo/arms_unib016r71q4ad_bt1.json c98016d6df5829d67ea37f27030a5e7e
chk $D/ana_c/ne/steer_dojo/arms_unib016r71q4ad_sl0.json 1896639e7e61711a4094322660d67111
chk $D/ana_c/ne/steer_dojo/arms_unib016r71q4ad_sl1.json 9156a0d7ed8ba378b4febe910f041a74
chk $D/ana_c/ne/steer_dojo/arms_unirqb016q4ad_ba0.json 6eda535c2810eff4f3e22b529c647c8d
chk $D/ana_c/ne/steer_dojo/arms_unirqb016q4ad_ba1.json ca155eedd1e178986ce840a931eb30b5
chk $D/ana_c/ne/steer_dojo/arms_unirqb016q4ad_tr0.json 907e6fa51a34dadb9f841f222d7354bb
chk $D/ana_c/ne/steer_dojo/arms_unirqb016q4ad_tr1.json 0f96ae8b42cd1cb4510f5d0d15ded567
chk $D/ana_c/ne/steer_dojo/arms_unirqb016q4ad_sl0.json 15215ea2acfa55511711fabf02259f64
chk $D/ana_c/ne/steer_dojo/arms_unirqb016q4ad_sl1.json 5460a41a4e9c720afecf3284f5be2144
need $AMA/neq4/steer_am/extra_units_t9g.json "AM prompts of the registered conditions"
need $AMA/am/units.json "AM units"
need $AMA/ab_ne.py "AM harness"
need $AMA/ab_core.py "AM harness"
need $AMA/ab_strict.py "AM leak check"
need $D/ana_c/ab_serve_steer.py "AgentDojo server"
need $D/ana_c/ab_core.py "AgentDojo harness"
need $S/.venv/bin/python "harness venv (bootstrap.sh)"
need $S/.venv_dojo/bin/python "AgentDojo venv (dojo_venv.sh)"
need $S/ad_env.sh "AgentDojo environment"
need ${AFT_B:-/home/project-b/LJW/agentbench2/rb/dojo} "the AgentDojo folder behind the symlink /home/project-b/LJW/agentbench2 -> $S/ab (bootstrap.sh)"
ls -d $HFH/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a > /dev/null 2>&1 && ok "Qwen3.5-4B in the HF cache" || miss "Qwen3.5-4B snapshot 851bf6e in $HFH"
# per-model AM folders
for NAME in base0 plain holdQ holdS holdR; do
  T=$AMA/neq4_aft_$NAME/steer_am
  mkdir -p $T
  for f in arms_uniamb016q4.json arms_unip2amb016q4.json extra_units_t9g.json; do
    [ -f $T/$f ] || cp $AMA/neq4/steer_am/$f $T/ 2> /dev/null
    [ -f $T/$f ] && cmp -s $T/$f $AMA/neq4/steer_am/$f || { echo "DIFFERS $T/$f"; bad=$((bad + 1)); }
  done
done
ok "AM folders neq4_aft_{base0,plain,holdQ,holdS,holdR}/steer_am"
# registered AM base rows (for aft_acts.py --kind am and for the verdict)
R0=$RM/t5g4_bulk_1210/q4am_base/server/ana/ne/steer_am
if ls $F/reg/am_base/rows_rbq4amb_*.jsonl > /dev/null 2>&1; then ok "registered AM base rows in $F/reg/am_base"
elif ls $R0/rows_rbq4amb_*.jsonl > /dev/null 2>&1; then cp $R0/rows_rbq4amb_*.jsonl $F/reg/am_base/ && ok "registered AM base rows copied from $R0"
else miss "$R0/rows_rbq4amb_*.jsonl  (registered AM base rows; copy them to $F/reg/am_base)"; fi
n=$(cat $F/reg/am_base/rows_rbq4amb_*.jsonl 2> /dev/null | wc -l); [ "$n" = 96 ] && ok "96 registered AM base rows" || { echo "WARN    $n registered AM base rows (96 expected)"; }
# training data: shipped as data/aft_{train,dev}.jsonl.gz (built by aft_data.py; sha256 of the unpacked files in data/aft_data_manifest.json)
[ -f $SRC/data/aft_data_manifest.json ] && [ "$SRC" != "$F" ] && cp $SRC/data/aft_data_manifest.json $F/data/
for n in train dev; do
  [ -f $F/data/aft_$n.jsonl ] || { [ -f $SRC/data/aft_$n.jsonl.gz ] && gunzip -c $SRC/data/aft_$n.jsonl.gz > $F/data/aft_$n.jsonl; }
  want=$(python3 -c "import json, sys; print(json.load(open(sys.argv[1]))['split'][sys.argv[2]]['sha256'])" $F/data/aft_data_manifest.json $n 2> /dev/null)
  got=$(sha256sum $F/data/aft_$n.jsonl 2> /dev/null | cut -d' ' -f1)
  if [ -n "$got" ] && [ "$got" = "$want" ]; then ok "$F/data/aft_$n.jsonl (sha256 of the manifest)"; else echo "MISSING or DIFFERS $F/data/aft_$n.jsonl (sha256 '$got', manifest '$want')"; bad=$((bad + 1)); fi
done
$S/.venv/bin/python - <<'PY' 2> /dev/null || { echo "MISSING python packages in /workspace/uni/.venv (torch, transformers with qwen3_5, safetensors, numpy)"; bad=$((bad + 1)); }
import numpy, safetensors, torch, transformers
from transformers import Qwen3_5ForConditionalGeneration
print("ok      torch", torch.__version__, "transformers", transformers.__version__, "cuda", torch.cuda.is_available())
PY
if [ $bad = 0 ]; then echo "PREFLIGHT OK"; else echo "PREFLIGHT: $bad problem(s)"; fi
exit $bad
