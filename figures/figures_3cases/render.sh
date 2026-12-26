#!/bin/bash
# bash render.sh : page.html, fig1..6.html, fig1..6.png
N=/c/Users/h/tools/node-v24.22.2-win-x64/node.exe; C="/c/Program Files/Google/Chrome/Application/chrome.exe"
W=$(cygpath -m "$PWD"); $N make.js
for i in 1 2 3 4 5 6; do $N make.js $i
 h=$(grep -o 'viewBox="0 0 1100 [0-9]*' fig$i.html | grep -o '[0-9]*$'); h=$((h+250))
 "$C" --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$(cygpath -m /c/Users/h/AppData/Local/Temp/claude/s/231517373143/scratchpad)/chs$i" --virtual-time-budget=6000 --force-device-scale-factor=1.5 --window-size=1220,$h --screenshot="$W/fig$i.png" "file:///$(echo "$W" | sed 's/ /%20/g')/fig$i.html" >/dev/null 2>&1 &
done; wait; ls -la fig*.png
