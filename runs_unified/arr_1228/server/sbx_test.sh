#!/bin/bash
# the unpacked bundle alone (plus the two venvs and the model cache) at the original paths: do the runner, the server start and the lane checks find every file?
L=/home/project-b/LJW; Z=$L/uni/arr1228; T=$Z/state/sbx
if [ "$1" != in ]; then
  rm -rf $T; mkdir -p $T; tar xzf $Z/state/bundle.tar.gz -C $T; cp $Z/srv/sbx_test.sh $T/$L/sbx_test.sh
  R=$(readlink -f $L/ontoloop/.venv/bin/python); R2=$(readlink -f $L/tau2-steer/.venv/bin/python); H=$(readlink -f $L/.cache/huggingface)
  B=(--ro-bind $L/.cache/uv-python $L/.cache/uv-python); d=$(dirname $(dirname $R2)); case $d in $L/.cache/uv-python/*) ;; $L/*) B+=(--ro-bind $d $d) ;; esac
  p=$L/tau2-steer/.venv/bin/python; while [ -L $p ]; do t=$(readlink $p); case $t in /*) p=$t ;; *) p=$(dirname $p)/$t ;; esac; d=$(dirname $(dirname $p)); case $d in $L/.cache/uv-python/*|$L/tau2-steer/.venv) ;; $L/*) B+=(--ro-bind $(readlink -f $d) $d) ;; esac; done
  case $H in $L/.cache/huggingface) B+=(--ro-bind $H $H) ;; *) B+=(--symlink $H $L/.cache/huggingface) ;; esac
  exec bwrap --dev-bind / / --bind $T/$L $L --ro-bind $L/ontoloop/.venv $L/ontoloop/.venv --ro-bind $L/tau2-steer/.venv $L/tau2-steer/.venv "${B[@]}" --die-with-parent bash $L/sbx_test.sh in
fi
export CUDA_VISIBLE_DEVICES= PYTHONDONTWRITEBYTECODE=1
ls $L $L/uni | tr '\n' ' '; echo
source $Z/srv/arr_lane_box.sh lib 0
ok=0; bad=0
while read -r T1 ID M ARM SF AF WIN MODE; do [ "$T1" = PB ] || continue; [ $ARM = base ] && continue; r=$(window_ok $AF $WIN $ARM $SF 2>&1); [ "$r" = ok ] && ok=$((ok+1)) || { bad=$((bad+1)); echo "$ID: $r" | tail -1 | cut -c1-200; }; done < $Z/queue_box.txt
echo "edit jobs whose set and window are found: $ok, not found: $bad"
( pb_env q4; export CUDA_VISIBLE_DEVICES= PB_STEP0_ONLY=1 PB_ARM=base PB_SETFOLD=- PB_EDITPOS=prename; cd $A
  $PY - <<'EOF' &
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); t = (q.get("tools") or [None])[0]
        tc = [{"id": "c1", "type": "function", "function": {"name": t["function"]["name"], "arguments": "{}"}}] if t and q["pb_call"] < 2 else None
        b = json.dumps({"id": "x", "object": "chat.completion", "model": "m", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "done", "tool_calls": tc}}], "usage": {}, "pb": {"n_prompt": 1, "n_gen": 1, "completion_ids": [1], "finish": "stop", "md5": "0", "text": "done", "n_spans": 0}}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
ThreadingHTTPServer(("127.0.0.1", 18999), H).serve_forever()
EOF
  F=$!; sleep 2
  $PY -u pb_run.py --api http://127.0.0.1:18999/v1 --out sbx --arm base --lane a6000 --fold 0 --subset screen --workers 4 2>&1 | tail -2 | cut -c1-200
  kill $F
  $PY -c "
import json
R=[json.loads(l) for l in open('$A/pb/runs/sbx.jsonl')]
from collections import Counter
print('runner rows', len(R), 'errors', sum('error' in r for r in R), Counter(str(r.get('error')).strip().splitlines()[-1][:200] for r in R if 'error' in r).most_common(2))" )
for j in "q4 U1b010 0 arms_arr_callb010_q4.json 1 1" "g4 U0 0 arms_uni_ps008_g4.json 0 1"; do set -- $j
  ( pb_env $1; export CUDA_VISIBLE_DEVICES= PB_ARM=$2 PB_SETFOLD=$3 PB_ARMFILE=$4 PB_EDITPOS=prename ARR_RENAME=$6 PB_PORT=18998 PB_TAG=sbx PB_NSEQ=2; [ $5 = 1 ] && export ARR_THINK=1; cd $A; timeout 90 $PY -u $Z/srv/arr_serve.py > /tmp/sbx_$1.log 2>&1; echo "server start $1 (no GPU, must stop at the GPU step): $(grep -E 'No such file|FileNotFound|ModuleNotFound|KeyError|RuntimeError|DeviceConfig|device' /tmp/sbx_$1.log | tail -1 | cut -c1-200)" )
done
( source $L/agentbench2/ops/env_ab.sh; cd $L/agentbench2/g12/ana; export CUDA_VISIBLE_DEVICES= AB_PLATFORM=g12 AB_MODEL=google/gemma-4-12B-it AB_REV=43c9d014b231474fa7212dbb48a762566c2b255d AB_NE=$PWD/ne12 TRANSFORMERS_OFFLINE=1
  cp $Z/box_ref/arms_g12ref.json ne12/steer_am/
  $L/tau2-steer/.venv/bin/python -c "
import json, ab_ne as N, ab_strict as S, am_markers
U={u['condition'] for u in json.loads((N.A/'am'/'units.json').read_text())}
for t in ('g12d','g12ref'):
    z=json.loads((N.NE/'steer_am'/f'arms_{t}.json').read_text()); e={u['condition'] for u in json.loads((N.NE/'steer_am'/z['extra_units']).read_text())}
    print(t,'conditions found',sum(c in U|e for c in z['conditions']),'of',len(z['conditions']),'arms',list(z['arms']),'seeds',z['seeds'],z['seed_off'])" 2>&1 | tail -3 | cut -c1-220 )
