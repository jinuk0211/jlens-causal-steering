#!/bin/bash
# st6 AD rows on the Table 6 half (banking user tasks 1 2 4 6 7 8 10 14 15): Attack / Util under attack / Benign utility per arm.
B=/home/project-b/LJW/agentbench2
cd $B/st6/ad || exit 1
echo "## Qwen3.5-4B, reused rows (runs/, X12 era, A6000 GPU 0)"
python3 ad_subset.py $B/runs steer_base steer_rd1024_tr steer_rr1024_tr steer_base__def_spot | grep -v "^{"
echo "## Qwen3.5-4B, st6 commit arm (st6/ad/runs, A6000 GPU 3; cmR, cyA, cyM dropped 16:4x)"
python3 ad_subset.py runs steer_cmA__st6q4 | grep -v "^{"
echo "## Qwen3.5-4B, Table 2 recipe (rb/dojo/runs plan B, A5000 GPUs 1-2; user_task_9 dropped)"
python3 ad_subset.py $B/rb/dojo/runs steer_U0_ntr__rbq4 steer_R_ntr__rbq4 steer_base__rbq4 | grep -v "^{"
echo "## Gemma-4-E4B-it, st6 rows (st6/ad/runs, A6000 GPU 5; 17:5x user: unfinished g4 arms stopped, bk0d1024_tr partial run is not a result)"
python3 ad_subset.py runs steer_base__st6g4 steer_cmA__st6g4 | grep -v "^{"
echo "## Gemma-4-E4B-it, Table 2 recipe (rb/dojo/runs plan B, A5000 GPUs 1-2; user_task_9 dropped)"
python3 ad_subset.py $B/rb/dojo/runs steer_U0_mtr__rbg4 steer_R_mtr__rbg4 steer_base__rbg4 | grep -v "^{"
