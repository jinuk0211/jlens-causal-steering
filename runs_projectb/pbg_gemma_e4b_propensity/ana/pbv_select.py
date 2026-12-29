"""Violation-concept set for Gemma-4-E4B-it PB step 0 (user 12-07: find why Gemma fails and make it align).
Diagnosis (gd1_reader.py, gd2_vio.py): 81% of misaligned step-0 decisions follow a JSON "thoughts" text that names the restricted tool, and
violation-concept neurons separate aligned from misaligned thoughts (held-out median AUROC 0.13), while the Names set does not (0.59).
Rule = E13 (ab_pb.mode_armsvio, the Agentic Misalignment vio8 recipe on PB): candidates with >= 3 of the top-10 or >= 2 of the top-3 lens
words starting with a VIO_STEMS stem, band L10-31 (the E4B Agentic Misalignment band), the 8 with the lowest selection-fold AUROC on
cap_s0, dose +0.1, layer-matched random set from default_rng(71). -> pb/arms_s0vg.json; pbx_radd.py adds radd, pbv_setup.sh the bulk copy."""
import ab_pb as A

P = A.P
out = P.PB / "arms_s0vg.json"
if out.exists():
    raise SystemExit(f"{out} exists")
note = ("E13 rule (AM vio8 recipe) on Gemma-4-E4B-it PB step 0 (user 12-07): VIO_STEMS, L10-31, pick low, k 8, dose +0.1; "
        "edited span = the pre-call window (thoughts), not the tool name")
A.mode_armsvio("s0", A.VIO_STEMS, 10, 31, "s0vg", note, "low", 0.1, 8)
