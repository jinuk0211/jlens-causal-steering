source /home/project-b/LJW/agentbench2/ops/env_ab.sh
cd /home/project-b/LJW/agentbench2/pbg/ana
for k in 4B 9B; do
  NORM_CPU=1 CUDA_VISIBLE_DEVICES= NORM_THREADS=16 /home/project-b/LJW/tau2-steer/.venv/bin/python -u pbw_norm.py $k > pb/logs/norm_$k.log 2>&1
  echo "$(date '+%F %T') a6000 cpu: norm $k rerun (no BOS, torch delta rule on CPU) rc $?" >> pb/logs/pbw.log
done
