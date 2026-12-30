cd "$(dirname "$0")"; . ./env.sh
ln -sfn $L/cptn_1224/ad ad; ln -sfn $L/t18_1230/ad_q9 ad_q9; ln -sfn $L/cptn_1224/ad_g4 ad_g4; ln -sfn $L/cptn_1224/out out; ln -sfn $L/cptn_1224/seg_items.json seg_items.json
ln -sfn $L/t18_1230/am9 am9; ln -sfn $L/t18_1230/am9_more am9_more; ln -sfn $L/t18_1230/ana ana; ln -sfn $L/how_g4_1230/pb_g4 pb_g4; ln -sfn $L/cptn_1224/pb_rows pb_rows
mkdir -p logs res pb_q4 pb_q9
$PY - <<'P'
import json
a = json.load(open("out/src_sets.json"))["sets"]["M64"]; b = json.load(open("/home/project-b/LJW/cptn_1224/am_lever/src2_sets.json"))["L64"]
json.dump({"P64": a, "L64": b}, open("sets/q4_am.json", "w")); print("4B AM sets", len(a), len(b))
v = json.load(open("/home/project-b/LJW/cptn_1224/ad_path/vote_sets.json")); json.dump({k: v[k] for k in ("AMbad64", "AMgood64")}, open("sets/q4_ampull.json", "w")); print("4B AM pull", {k: len(v[k]) for k in ("AMbad64", "AMgood64")}, "readable", v.get("gate"))
P
ls -la am9_more | head -20; ls ad_q9 ad_g4 am9
