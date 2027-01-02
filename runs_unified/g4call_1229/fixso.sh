#!/bin/bash
# makes every library that the working server maps a real file on / (the linked folders become real folders whose other files stay links into /dev/shm)
W=/workspace/g4call; N=$W/venv/lib/python3.12/site-packages; O=/dev/shm/g4call/venv/lib/python3.12/site-packages; cd $W
sed 's#.*/site-packages/##' so_used.txt | while read -r f; do
  s=$N/$f; [ -e "$s" ] || { echo "missing $f"; continue; }
  case $(readlink -f "$s") in /dev/shm/*) ;; *) continue ;; esac
  d=""; IFS=/ read -ra a <<< "$(dirname "$f")"
  for x in "${a[@]}"; do d=${d:+$d/}$x; if [ -L "$N/$d" ]; then t=$(readlink -f "$N/$d"); rm "$N/$d"; mkdir "$N/$d"; for e in "$t"/* "$t"/.[!.]*; do [ -e "$e" ] && ln -s "$e" "$N/$d/"; done; fi; done
  t=$(readlink -f "$s"); rm "$s"; cp "$t" "$s"; echo "real now: $f $(du -m "$s" | cut -f1) MB"
done
df -h / | tail -1; rm -rf done/* claim/*; rm -f logs/lane.log logs/serve_*.log
exec 9>&-; setsid nohup bash start.sh H1024:1 R71:1 > /dev/null 2>&1 < /dev/null &
sleep 1; pgrep -af "then[.]sh|start[.]sh|lane[.]sh"
