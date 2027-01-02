#!/bin/bash
# removes only the temp folders of my stopped install, unpacks the code without replacing any file that exists
cd /tmp; for d in "$@"; do [ -d "/tmp/$d" ] && [ -z "$(ls -A /proc/*/fd 2>/dev/null | head -0)" ] && rm -rf "/tmp/$d"; done
ls -d /home/project-b/LJW/uni/arr1228 /home/project-b/LJW/uni/ab/ana /home/project-b/LJW/agentbench2/ops 2>/dev/null
tar xzf /workspace/g4call/code.tgz --skip-old-files -C / && echo unpacked && rm -f /workspace/g4call/code.tgz
md5sum /home/project-b/LJW/uni/ab/ana/pb/tasks.json /home/project-b/LJW/uni/ab/ana/pb_serve_v4.py /home/project-b/LJW/uni/arr1228/srv/arr_serve.py; ls /home/project-b/LJW/uni/ab/ana/pb/scen | wc -l
df -h / /dev/shm | tail -2; du -sh /dev/shm/g4call/hf; cat /workspace/g4call/logs/setup.log; tail -1 /workspace/g4call/logs/uv.log | cut -c1-120
