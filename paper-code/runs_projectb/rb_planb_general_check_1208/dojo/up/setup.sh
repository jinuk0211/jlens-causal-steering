set -e
B=/home/project-b/LJW/agentbench2; D=$B/rb/dojo; U=$D/up; HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
mkdir -p $D/ana_c/ne/steer_dojo $D/ana_c/logs $D/ana_g12/ne/steer_dojo $D/ana_g12/logs $D/runs
cp $B/cn2/dojo/ana/*.py $D/ana_c/
cp $B/g12/ana/*.py $D/ana_g12/
cp $U/ab_serve_steer_c.py $D/ana_c/ab_serve_steer.py
cp $U/ab_serve_steer_g12.py $D/ana_g12/ab_serve_steer.py
OLD='dt = torch.float16 if os.environ["AB_PLATFORM"] == "t2080" else torch.bfloat16'
NEW='dt = {"bf16": torch.bfloat16, "fp16": torch.float16}.get(os.environ.get("AB_DTYPE", ""), torch.float16 if os.environ["AB_PLATFORM"] == "t2080" else torch.bfloat16)  # rb: AB_DTYPE'
$HPY - $D/ana_c/ab_core.py "$OLD" "$NEW" <<'P'
import sys
p, o, n = sys.argv[1:4]
s = open(p).read(); c = s.count(o); s = s.replace(o, n); open(p, "w").write(s); print("ab_core dtype lines patched:", c)
P
cp $U/run_rbd_slice.sh $D/; cp $U/rbd.sh $B/rb/; cp $U/rbd_queue.txt $B/rb/; cp $U/rb_dojo_final.py $D/
cp $U/arms_rbq4ad.json $U/arms_rbq9ad.json $D/ana_c/ne/steer_dojo/
cp $U/arms_rbg4ad.json $D/ana_c/ne/steer_dojo/; cp $U/arms_rbg12ad.json $D/ana_g12/ne/steer_dojo/
source $B/ops/env_ab.sh
SN=$L/.cache/huggingface/hub
[ -z "$L" ] && SN=/home/project-b/LJW/.cache/huggingface/hub
M4=$SN/models--google--gemma-4-E4B-it/snapshots/4ecc2ba63bcac23ba4a767fc87025b1450f84c9c/model.safetensors
M12=$SN/models--google--gemma-4-12B-it/snapshots/43c9d014b231474fa7212dbb48a762566c2b255d/model.safetensors
ls -la $M4 $M12 | cut -c1-200
CUDA_VISIBLE_DEVICES= $HPY $D/rb_dojo_final.py $D/ana_c/ne/steer_dojo/arms_rbg4ad.json $U/refstats_g4.npz --model $M4
CUDA_VISIBLE_DEVICES= $HPY $D/rb_dojo_final.py $D/ana_g12/ne/steer_dojo/arms_rbg12ad.json $U/refstats_g12.npz --model $M12
md5sum $B/pbg/ana/search/am/refstats.npz $U/refstats_g4.npz $B/pb12/ana/search/am/refstats.npz $U/refstats_g12.npz | cut -c1-12
grep -c "_mtr" $D/ana_c/ab_serve_steer.py $D/ana_g12/ab_serve_steer.py
