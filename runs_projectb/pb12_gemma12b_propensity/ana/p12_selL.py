"""Earlier-band check for Gemma-4-12B-it PB (12-08; the 12B s0vt set sits at L21-35, E4B s0vg at L11-25): the s0vt rule (E13, VIO_STEMS,
8 lowest selection-fold AUROC, +0.1 x resnorm / ||w||, random default_rng(71)) on L8-24. -> pb/arms_s0vtL.json; then pbx_radd.py and
p12_scale.py (ref s0vg) give arms_s0vtLb.json."""
import ab_pb as A

note = "earlier band L8-24 (12-08): E13 rule on Gemma-4-12B-it PB step 0, VIO_STEMS, pick low, k 8, dose +0.1, pre-call window"
A.mode_armsvio("s0", A.VIO_STEMS, 8, 24, "s0vtL", note, "low", 0.1, 8)
