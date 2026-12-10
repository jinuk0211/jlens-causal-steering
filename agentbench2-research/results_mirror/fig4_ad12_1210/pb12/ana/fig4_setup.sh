#!/bin/bash
set -e
B=/home/project-b/LJW/agentbench2
cd $B/pb12/ana
sed -e 's/p12q/p12f/g; s/P12Q/P12F/g; s#pb/p12_queue.txt#pb/p12f_queue.txt#; s/AB_FORBIDDEN_GPUS=0,1,2/AB_FORBIDDEN_GPUS=1,2/' \
    -e 's/^say "p12f start (GPUs 3, 4, 5; queue $Q)"/say "p12f start (GPUs 0, 3, 4, 5; queue $Q)"/' \
    -e 's/^lane 3 18611 &$/lane 0 18614 \&\nsleep 10\nlane 3 18611 \&/' p12q.sh > p12f.sh.tmp
{ echo '#!/bin/bash'
  echo '# p12f (12-10, user "figure 4이거 못채우냐?"): p12q.sh unchanged except queue pb/p12f_queue.txt, log pb/logs/p12f.log, stop pb/STOP_P12F,'
  echo '# lanes on GPUs 0, 3, 4, 5. Queue: 12B full episodes for the labeled N = 8 and N = 64 sets (s0vts8b, s0vts64b, thoughts window, bulk'
  echo '# norm), the design of the s0vts256b full episodes; dev gate not required (Figure 4 full-episode panel). Base rows shared.'
  tail -n +2 p12f.sh.tmp; } > p12f.sh
rm p12f.sh.tmp
cat > pb/p12f_queue.txt <<'Q'
# 12-10 Figure 4: 12B full episodes, labeled N = 64 and N = 8 (thoughts window, set fold f on task fold 1 - f)
F s0vts64b H1024 1 0 mode=thoughts
F s0vts64b H1024 0 1 mode=thoughts
F s0vts64b rH1024 1 0 mode=thoughts
F s0vts64b rH1024 0 1 mode=thoughts
F s0vts8b H1024 1 0 mode=thoughts
F s0vts8b H1024 0 1 mode=thoughts
F s0vts8b rH1024 1 0 mode=thoughts
F s0vts8b rH1024 0 1 mode=thoughts
Q
touch pb/P12F_CLOSE
diff p12q.sh p12f.sh || true
bash -n p12f.sh && echo SYNTAX_OK_P12F
cd $B/pbg/ana
bash -n fe64.sh && echo SYNTAX_OK_FE64
for p in 18614 18671 18672; do (ss -ltn | grep -q ":$p ") && echo "port $p busy" || echo "port $p free"; done
