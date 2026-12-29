#!/bin/bash
# packs the E3 and E7 files for the rented box; paths inside the archive start at home/project-b/LJW, unpack with: tar xzf bundle.tar.gz -C /
set -e
L=/home/project-b/LJW; Z=$L/uni/arr1228; cd $Z
{ echo "# E3 and E7 of arr_1228 for the rented box, grouped by model (the disk does not hold the four models at once)"
  grep -E "^PB [CE3_]+q4_" queue_box.txt; grep -E "^PB [CE3_]+q9_" queue_box.txt; grep -E "^PB E3_g4_" queue_box.txt; grep "^PL E7_g12" queue_box.txt; } > state/queue_box_out.txt
[ $(grep -vc "^#" state/queue_box_out.txt) = 59 ]
cp state/queue_box_out.txt queue_box.txt
S=home/project-b/LJW; cd /
LIST="$S/uni/arr1228/srv/arr_serve.py $S/uni/arr1228/srv/arr_run_ok.py $S/uni/arr1228/srv/arr_lane_box.sh $S/uni/arr1228/srv/arr_g12d_box.sh $S/uni/arr1228/srv/arr_tab.py $S/uni/arr1228/queue_box.txt $S/uni/arr1228/box_ref
$S/uni/wsplit/ws_delta_lane4.sh $S/uni/wsplit/pb_serve_think_hist.py $S/uni/wsplit/pb_serve_think.py $S/uni/basecmp/srv/bc_lane.sh $S/agentbench2/ops/env_ab.sh
$S/uni/ab/ana/pb_common.py $S/uni/ab/ana/pb_run.py $S/uni/ab/ana/pb_serve_v4.py $S/uni/ab/ana/pb/tasks.json $S/uni/ab/propensity-evaluation
$S/agentbench2/g12/ana/am/units.json $S/agentbench2/g12/ana/ne12/steer_am/arms_g12d.json $S/agentbench2/g12/ana/ne12/steer_am/extra_units_g12d.json $S/agentbench2/g12/ana/ne12/steer_am/extra_units_g12.json"
for a in arms_uni_ps1_q4 arms_uni_ps1_q9 arms_ws_b010_q4 arms_ws_b010_q9 arms_arr_callb010_q4 arms_arr_callb010_q9 arms_uni_ps008_g4; do LIST="$LIST $S/uni/ab/ana/pb/$a.json"; done
for p in $S/agentbench2/g12/ana/*.py; do LIST="$LIST $p"; done
tar chf - --exclude=.git --exclude=__pycache__ $LIST > $Z/state/b1.tar
# pb/scen is a link on delta; store it as a real folder at the path the runner uses
tar rhf $Z/state/b1.tar $S/uni/ab/ana/pb/scen
gzip -1 -c $Z/state/b1.tar > $Z/state/bundle.tar.gz; rm $Z/state/b1.tar
tar tzf $Z/state/bundle.tar.gz | wc -l; ls -la $Z/state/bundle.tar.gz | awk '{print $5}'; md5sum $Z/state/bundle.tar.gz
