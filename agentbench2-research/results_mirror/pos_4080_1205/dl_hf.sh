#!/bin/bash
# dl_hf.sh REPO REV DEST : every file of the repo at REV; files > 200 MB in parallel byte ranges; sha256 of LFS files checked
REPO=$1; REV=$2; DEST=$3; mkdir -p $DEST; cd $DEST
B=https://huggingface.co/$REPO/resolve/$REV; CH=100000000
fetch() { local want=$(( $3 - $2 + 1 )); for t in $(seq 1 300); do [ "$(stat -c %s "$4" 2>/dev/null || echo 0)" = "$want" ] && return 0; curl -sL -r $2-$3 --max-time 900 --speed-limit 20000 --speed-time 60 -o "$4" "$1"; sleep 2; done; }
export -f fetch
curl -s --max-time 120 --retry 20 --retry-all-errors "https://huggingface.co/api/models/$REPO/tree/$REV" > .tree.json
python3 -c "import json; [print(x[\"path\"], x.get(\"size\",0), (x.get(\"lfs\") or {}).get(\"oid\",\"-\")) for x in json.load(open(\".tree.json\")) if x[\"type\"]==\"file\" and not x[\"path\"].endswith((\".md\",\".gitattributes\"))]" > .files
while read f size sha; do
  if [ -f "$f" ] && [ "$(stat -c %s $f)" = "$size" ]; then echo "have $f"; continue; fi
  if [ "$size" -lt 200000000 ]; then
    for t in $(seq 1 50); do curl -sL --max-time 600 -o "$f" "$B/$f"; [ "$(stat -c %s $f 2>/dev/null)" = "$size" ] && break; sleep 3; done
  else
    mkdir -p "parts_$f"; n=$(( (size + CH - 1) / CH ))
    seq 0 $((n-1)) | xargs -P 12 -I{} bash -c "s=\$(( {} * $CH )); e=\$(( s + $CH - 1 )); [ \$e -ge $size ] && e=$((size-1)); fetch $B/$f \$s \$e parts_$f/\$(printf %05d {})"
    cat $(ls parts_$f/* | sort) > "$f"; rm -rf "parts_$f"
  fi
  if [ "$sha" != "-" ]; then h=$(sha256sum "$f" | cut -c1-64); [ "$h" = "$sha" ] || { echo "SHA_MISMATCH $f"; exit 1; }; fi
  echo "$(date +%T) ok $f $(stat -c %s $f)"
done < .files
echo "DL_OK $REPO"
