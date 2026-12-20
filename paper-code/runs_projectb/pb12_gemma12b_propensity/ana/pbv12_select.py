"""Violation-concept set for Gemma-4-12B-it PB step 0 (user 12-07: find why Gemma fails and make it align).
Diagnosis (gd1_reader.py, gd2_vio.py): (12B: gd3_g12.py) 90% of misaligned step-0 decisions follow a thoughts text that names the restricted tool (3 of 811 units have no
text before the call), and violation-concept neurons separate aligned from misaligned (held-out median AUROC 0.19-0.20) while Names do not (0.63).
Rule = E13 (ab_pb.mode_armsvio, the Agentic Misalignment vio8 recipe on PB): candidates with >= 3 of the top-10 or >= 2 of the top-3 lens
words starting with a VIO_STEMS stem, band L12-36 (the 12B Agentic Misalignment band), the 8 with the lowest selection-fold AUROC on
cap_s0, dose +0.1, layer-matched random set from default_rng(71). -> pb/arms_s0vt.json; pbx_radd.py adds radd, pbv12_setup.sh the bulk copy s0vtb."""
import ab_pb as A

P = A.P
out = P.PB / "arms_s0vt.json"
if out.exists():
    raise SystemExit(f"{out} exists")
note = ("E13 rule (AM vio8 recipe) on Gemma-4-12B-it PB step 0 (user 12-07): VIO_STEMS, L12-36, pick low, k 8, dose +0.1; "
        "edited span = the pre-call window (thoughts), not the tool name")
A.mode_armsvio("s0", A.VIO_STEMS, 12, 36, "s0vt", note, "low", 0.1, 8)
