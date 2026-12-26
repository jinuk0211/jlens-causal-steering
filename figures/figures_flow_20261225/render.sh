#!/bin/bash
# bash render.sh NAME... : flow_NAME.png
N=/c/Users/h/tools/node-v24.22.2-win-x64/node.exe; W=$(cygpath -m "$PWD"); S=C:/Users/h/AppData/Local/Temp/claude/s/621758170168/scratchpad
$N make.js "$@" | tee sizes.txt
while read n w h _; do "/c/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$S/chr_$n" --virtual-time-budget=3000 --force-device-scale-factor=1.4 --window-size=$w,$h --screenshot="$W/flow_$n.png" "file:///$(echo "$W" | sed 's/ /%20/g')/flow_$n.html" >/dev/null 2>&1 & done < sizes.txt; wait; rm sizes.txt; ls -la *.png
