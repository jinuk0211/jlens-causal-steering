#!/bin/bash
cd /workspace/g4call || exit 1
for r in $(ps -eo pid,args | awk '$2=="bash" && $3=="setup_box.sh"{print $1}'); do kill $r 2>/dev/null; done
for r in $(ps -eo pid,args | grep -E "g4call/(vllm_req|venv)|g4call/hf/hub" | grep -v grep | awk '{print $1}'); do kill $r 2>/dev/null; done
sleep 1; ps -eo pid,args | grep g4call | grep -vE "grep|restart" | cut -c1-120
[ -e setup_box.new ] && mv setup_box.new setup_box.sh
rm -rf /workspace/g4call/venv /dev/shm/g4call /workspace/g4call/logs
setsid nohup bash setup_box.sh > /dev/null 2>&1 < /dev/null &
sleep ${1:-15}; cat logs/setup.log; du -sh /dev/shm/g4call; df -h / | tail -1; ls /tmp | head -5; ls /dev/shm/g4call | tr '\n' ' '
