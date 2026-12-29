from pathlib import Path

R = Path("/home/project-b/LJW/agentbench2/rb")
H = {
    "rbo12.sh": [
        "# rbo12 (12-11, user \"ordered는 왜 안되있니\"): the ordered arm U1b08_mtr for the Table 1 Gemma-4-12B-it AgentDojo scope,",
        "# U1 dirs of arms_rbg12ad[_<sel>].json pushed c x bulk_med[l], N d^2 0.08 (arms_rbo12ad[_<sel>].json, dojo/rbf_u1_bulk.py g12),",
        "# banking fold-0 sets + bk1, travel tr0 / tr1, slack sl0 / sl1. A6000 GPUs 0, 3, 4, 5, one lane each (32 GB per job), as rbg12 / rbw.",
        "# Same runner as rbg12.sh (run_rbf2_slice.sh, done_f markers, claims, 3 tries). Queue rb/rbo12_queue.txt. Log rb/logs/rbo12.log. Stop: rb/STOP_RBO12.",
    ],
    "rbo4.sh": [
        "# rbo4 (12-11, user \"ordered는 왜 안되있니\"): the ordered arm U1b08_mtr for the Table 1 Gemma-4-E4B-it AgentDojo scope,",
        "# U1 dirs of arms_rbg4ad[_<sel>].json pushed c x bulk_med[l], N d^2 0.08 (arms_rbo4ad[_<sel>].json, dojo/rbf_u1_bulk.py g4),",
        "# banking fold-0 sets + bk1, slack sl1 + sl0. A5000 GPUs 1-2 only (one lane each), same platform as rbw4 (U0b08 / Rb08).",
        "# Same runner as rbw4.sh (run_rbf2_slice.sh, done_f markers, claims, 3 tries). Queue rb/rbo4_queue.txt. Log rb/logs/rbo4.log. Stop: rb/STOP_RBO4.",
    ],
}
for f, h in H.items():
    p = R / f
    L = p.read_text().split("\n")
    assert L[0].startswith("#!") and all(x.startswith("#") for x in L[1:5])
    p.write_text("\n".join([L[0]] + h + L[5:]))
    print(f, "header fixed")
