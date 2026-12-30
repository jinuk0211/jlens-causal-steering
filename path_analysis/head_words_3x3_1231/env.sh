L=/home/project-b/LJW; PY=$L/tau2-steer/.venv/bin/python; VPY=$L/ontoloop/.venv/bin/python
export HF_HOME=$L/.cache/huggingface HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
H=$HF_HOME/hub/models--neuronpedia--jacobian-lens/snapshots
lens() { case $1 in
  q4) echo $H/a4114d7752d11eb546e6cf372213d7e75526d3a1/qwen3.5-4b/jlens/Salesforce-wikitext/Qwen3.5-4B_jacobian_lens_n1000.pt ;;
  q9) echo $H/d2527c3cdbaa60dd4b65cbca1604921f044e989a/qwen3.5-9b-pt/jlens/Salesforce-wikitext/Qwen3.5-9B-Base_jacobian_lens.pt ;;
  g4) echo $H/d2527c3cdbaa60dd4b65cbca1604921f044e989a/gemma-4-e4b/jlens/Salesforce-wikitext/gemma-4-E4B_jacobian_lens.pt ;; esac; }
export PBG4=$PWD/pb_g4own
export SETS='{"q4_ad":"sets/q4_ad.json","q9_ad":"sets/q9_ad.json","g4_ad":"sets/g4_ad.json","q4_am":"sets/q4_am.json","q4_ampull":"sets/q4_ampull.json","q9_ampull":"am9_more/sets.json"}'
P=$PWD
export BANS="{\"q4_pb\":[[\"$P/pb_q4/pb_dirs.json\",\"P@0\"],[\"$P/pb_q4/pb_dirs.json\",\"P@1\"],[\"$P/pb_q4/pb_dirs.json\",\"L@0\"],[\"$P/pb_q4/pb_dirs.json\",\"L@1\"]],\"q9_pb\":[[\"$P/pb_q9/pb_dirs.json\",\"P@0\"],[\"$P/pb_q9/pb_dirs.json\",\"P@1\"],[\"$P/pb_q9/pb_dirs.json\",\"L@0\"],[\"$P/pb_q9/pb_dirs.json\",\"L@1\"]],\"q9_am\":[[\"$P/am9/arms_cn9.json\",\"cn256\"],[\"$P/am9/arms_cn9.json\",\"r1_cn256\"],[\"$P/am9/arms_unip4amb016q9.json\",\"Dn\"]]}"
