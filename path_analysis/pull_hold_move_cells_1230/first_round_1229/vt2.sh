#!/bin/bash
# GPU 1 of 30814: scoring test on two cells with made-up labels (not a result), then the queue for round 2
cd /home/project-b/LJW/cptn_1224 || exit 1
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
../tau2-steer/.venv/bin/python - <<P
import json
R=[json.loads(x) for x in open("am9_vote_test/fork_1.jsonl")]
R=sorted(R,key=lambda r:r["cut"]); R=[R[0],R[-1]]
for r in R:
    r["out"]=(r["out"]*3)[:16]
    for i,o in enumerate(r["out"]): o[0]=i%2
    print(r["id"],r["cut"],[o[1] for o in r["out"][:6]])
open("am9_vote_test/fork_1.jsonl","w").write("".join(json.dumps(r)+"\n" for r in R))
P
CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 timeout 200 ../tau2-steer/.venv/bin/python -u cptn_am9_vote.py --model=q9 score am9_vote_test 0 1 > qlog/vote_test.log 2>&1
exec bash chain2.sh
