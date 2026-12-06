#!/bin/bash
# parallel ranged download of the cuDNN wheel torch 2.8.0+cu128 needs (uv single-stream stalls on this link)
cd /workspace/wheels
U=https://pypi.nvidia.com/nvidia-cudnn-cu12/nvidia_cudnn_cu12-9.10.2.21-py3-none-manylinux_2_27_x86_64.whl
f=nvidia_cudnn_cu12-9.10.2.21-py3-none-manylinux_2_27_x86_64.whl; CH=25000000
fetch() { local want=$(( $3 - $2 + 1 )); for t in $(seq 1 200); do [ "$(stat -c %s "$4" 2>/dev/null || echo 0)" = "$want" ] && return 0; curl -sL -r $2-$3 --max-time 600 --speed-limit 20000 --speed-time 60 -o "$4" "$1"; sleep 2; done; }
export -f fetch
size=$(curl -sIL --max-time 60 --retry 20 --retry-all-errors "$U" | grep -i "^content-length" | tail -1 | awk "{print \$2}" | tr -d "\r")
mkdir -p parts; n=$(( (size + CH - 1) / CH ))
seq 0 $((n-1)) | xargs -P 12 -I{} bash -c "s=\$(( {} * $CH )); e=\$(( s + $CH - 1 )); [ \$e -ge $size ] && e=$((size-1)); fetch $U \$s \$e parts/\$(printf %05d {})"
cat $(ls parts/* | sort) > "$f"
echo "949452be657fa16687d0930933f032835951ef0892b37d2d53824d1a84dc97a8  $f" | sha256sum -c - && python3 -c "import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); print(\"zip ok\", len(z.namelist()), z.testzip())" "$f" && [ "$(stat -c %s $f)" = "$size" ] && rm -rf parts && echo "WHL_DONE $size"
