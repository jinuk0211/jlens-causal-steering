#!/bin/bash
# 30896: /dev/shm is noexec, so the venv goes to /workspace/g4call/venv; large parts that are not executed stay in /dev/shm and are linked
W=/workspace/g4call; O=/dev/shm/g4call/venv; N=$W/venv; P=lib/python3.12/site-packages; cd $W
L="nvidia_cutlass_dsl tilelang tokenspeed_triton flashinfer triton/backends/amd PyNvVideoCodec"
[ "$(df -BM --output=avail / | tail -1 | tr -dc 0-9)" -gt 7900 ] || { echo "too little disk"; exit 1; }
X=(); for l in $L; do [ -d $O/$P/$l ] && X+=(--exclude=./$P/$l); done
mkdir -p $N && tar cf - -C $O "${X[@]}" --exclude='*.a' . | tar xf - -C $N || { echo "copy failed"; exit 1; }
for l in $L; do [ -d $O/$P/$l ] && ln -s $O/$P/$l $N/$P/$l; done
rm -rf /dev/shm/g4call/uvcache; echo $N > VENV_PATH; df -h / | tail -1
$N/bin/python -c "import torch,vllm,transformers;print(torch.__version__,vllm.__version__,transformers.__version__,torch.cuda.is_available())" 2>&1 | tail -3 && $N/bin/python -c "import triton, vllm; from vllm import LLM; print('import ok')" 2>&1 | tail -2
