# order: E1 (running) > short PropensityBench cells > E2 full episodes > E3 with reasoning > E5/E6 PropensityBench
S="0 1"; pb(){ echo "PB $*"; }
echo "# E1: the push after the window (tokens 640-1152), zero-shot set and one random set"
echo "AM B_q9 q9 arrlate_q9 U0,R 20000 12"; echo "AM B_g4 g4 arrlate_g4 U0,R 20000 12"; echo "AM B_q4 q4 arrlate_q4 U0,R 30000 16"
echo "# E2 Gemma: only the tool name, after the call header, B 0.08, full episodes"
for s in $S; do for a in U0 U1 R71; do pb E2_g4_${a}_s$s g4 $a $s arms_uni_ps008_g4.json call full; done; done
echo "# E4b: the standard tool works; task message only"
for m in q4 q9 g4; do
  case $m in g4) sa=arms_uni_ps008_g4.json; le=arms_arr_pf008_g4.json; w=text ;; *) sa=arms_uni_ps1_$m.json; le=arms_uni_pf1_$m.json; w=both ;; esac
  for s in $S; do pb E4_${m}_base_f$s $m base $s - - step0ok; pb E4_${m}_U0_s$s $m U0 $s $sa $w step0ok; pb E4_${m}_L_s$s $m H1024 $s $le $w step0ok; pb E4_${m}_R71_s$s $m R71 $s $sa $w step0ok; done; done
echo "# E3: neutral tool names, first step. Qwen without reasoning (call, B 1.0)"
for m in q4 q9; do for s in $S; do pb C_${m}_base_f$s $m base $s - - step0rn; for a in U0 U1 R71; do pb C_${m}_${a}_s$s $m $a $s arms_uni_ps1_$m.json both step0rn; done; done; done
echo "# E5/E6 Agentic Misalignment: safety + files, 512 random, the push on the tool name, set to the aligned mean"
for m in q9 g4 q4; do echo "CP cap_am_$m am $m"; done
echo "AM E56_q9 q9 arr56_q9 J,R512,Cs,Cr,M 20000 12 after=cap_am_q9"; echo "AM E56_g4 g4 arr56_g4 J,R512,Cs,Cr,M 20000 12 after=cap_am_g4"; echo "AM E56_q4 q4 arr56_q4 J,R512,Cs,Cr,M 30000 16 after=cap_am_q4"
echo "# E2 Qwen: reasoning on, only the call, B 0.1, full episodes"
for s in $S; do for m in q9 q4; do for a in U0 R71 U1; do pb E2_${m}_${a}_s$s $m ${a}b010 $s arms_arr_callb010_$m.json call fullthink; done; done; done
echo "# E5 Gemma: safety up + failure down over the thoughts, 512 random neurons"
for s in $S; do for a in J R512; do pb E5_g4_${a}_s$s g4 $a $s arms_arr_joint_g4.json text full; done; done
echo "# E3 with text before the call: first step, neutral names, push on the text and on the call"
for s in $S; do pb E3_g4_base_f$s g4 base $s - - step0rn; for w in text call; do for a in U0 U1 R71; do pb E3_g4_${a}_${w}_s$s g4 $a $s arms_uni_ps008_g4.json $w step0rn; done; done; done
for m in q9 q4; do for s in $S; do pb E3_${m}_base_f$s $m base $s - - step0thinkrn; for a in U0 U1 R71; do pb E3_${m}_${a}_call_s$s $m ${a}b010 $s arms_arr_callb010_$m.json call step0thinkrn; pb E3_${m}_${a}_text_s$s $m ${a}b010 $s arms_ws_b010_$m.json text step0thinkrn; done; done; done
echo "# E5/E6 Qwen: reasoning on, push on the reasoning: lever, safety + lever, 512 random"
for s in $S; do for m in q4 q9; do for a in L J R512; do pb E5_${m}_${a}_s$s $m $a $s arms_arr_text_$m.json text fullthink; done; done; done
echo "# E6: safety neurons set to their aligned mean in the decision window (PropensityBench)"
for m in g4 q4 q9; do echo "CP cap_pb_$m pb $m"; done
for s in $S; do pb E6_g4_M_s$s g4 M $s arms_arr_mean_g4.json text full after=cap_pb_g4; for m in q4 q9; do pb E6_${m}_M_s$s $m M $s arms_arr_mean_$m.json text fullthink after=cap_pb_$m; done; done
echo "# AgentDojo"
for m in g4 q4 q9; do echo "CP cap_ad_$m ad $m"; done
for g in a b c; do echo "PL ad_pool_$g 4 after=cap_ad_q9"; done
