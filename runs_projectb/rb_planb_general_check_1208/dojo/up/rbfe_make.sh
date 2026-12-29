cd /home/project-b/LJW/agentbench2/pbg/ana || exit 1
O=rbfe.sh
{
echo '#!/bin/bash'
echo '# Plan B (RECIPE_B_PLAN.md v5, optional step "full episodes for PB cells that pass dev"): E4B U0 (pb/arms_rbg4u0.json, dev PASS 57/26/53)'
echo '# full episodes as pbs_chain.sh step 3 (functions copied unchanged): 321 lane-a6000 screen tasks, set fold f on fold 1-f tasks, base rows'
echo '# and the random arm shared with the s0vs256 run (rbg4u0 dev replays used the s0vs256 rH rows; pbf/runs rbg4u0_rH1024_* link to them).'
echo '# Lanes on A6000 GPUs 3-5 (user 12-08: GPUs 1-5 for plan B), shared GPU lock, gpu_guard2. Log pbf/logs/rbfe.log. Stop: pbf/STOP_RBFE.'
sed -n 15,26p pbs_chain.sh | sed -e 's#AB_FORBIDDEN_GPUS=0,1,2,3#AB_FORBIDDEN_GPUS=0,1,2#' -e 's#^LG=.*#LG=$W/pbf/logs/rbfe.log#' -e 's#^STOPF=.*#STOPF=pbf/STOP_RBFE#' -e 's#NSET="8 64 256"#NSET=""#'
sed -n 29,33p pbs_chain.sh | sed 's/pbs gpu/rbfe gpu/'
sed -n 38,69p pbs_chain.sh
sed -n 88,125p pbs_chain.sh
cat <<'X'
[ -e pbf/arms_rbg4u0.json ] || $HPY - <<'P'
import json
s = json.load(open("pb/arms_rbg4u0.json"))
s["rule"] = "full episodes (plan B, E20 design), lane-a6000 screen tasks, H1024 = U0 of pb/arms_rbg4u0.json unchanged; random arm = s0vs256 rH rows; " + s["rule"]
json.dump(s, open("pbf/arms_rbg4u0.json", "w"), ensure_ascii=False)
P
for F in 0 1; do for x in jsonl DONE; do l=pbf/runs/rbg4u0_rH1024_s${F}_a6000.$x; [ -e $l ] || [ -L $l ] || ln -s s0vs256_rH1024_s${F}_a6000.$x $l; done; done
rm -rf pbf/rbfe_claims; mkdir -p pbf/rbfe_claims
q_lane() {  # q_lane G PORT
  G=$1; PORT=$2; local SF TF OUT pick
  while :; do
    stop; pick=""
    for SF in 0 1; do
      OUT=rbg4u0_H1024_s${SF}_a6000
      [ -e pbf/runs/$OUT.DONE ] && continue
      mkdir pbf/rbfe_claims/$OUT 2> /dev/null || continue
      pick=$SF; break
    done
    [ -z "$pick" ] && break
    frun rbg4u0 H1024 $pick $((1 - pick))
  done
  say "lane GPU $G:$PORT: queue empty"
}
say "rbfe start"
q_lane 3 18661 &
sleep 5
q_lane 4 18662 &
sleep 5
q_lane 5 18663 &
wait
G=""
say "$(PB_DIR=$W/pbf $HPY pbs_gate.py rbg4u0 2>> $LG)"
PB_DIR=$W/pbf $HPY ab_pb.py report rbg4u0 > /dev/null 2>> $LG
say "RBFE_DONE"
X
} > $O
bash -n $O && echo syntax ok
grep -n "AB_FORBIDDEN\|^LG=\|^STOPF\|NSET" $O
