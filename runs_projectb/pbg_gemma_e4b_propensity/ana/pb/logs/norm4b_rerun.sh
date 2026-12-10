source /home/project-b/LJW/agentbench2/ops/env_ab.sh
cd /home/project-b/LJW/agentbench2/pbg/ana
NORM_CPU=1 CUDA_VISIBLE_DEVICES= NORM_THREADS=16 /home/project-b/LJW/tau2-steer/.venv/bin/python -u pbw_norm.py 4B > pb/logs/norm_4B.log 2>&1
echo "$(date '+%F %T') a6000 cpu: norm 4B rerun (detach fix) rc $?" >> pb/logs/pbw.log
