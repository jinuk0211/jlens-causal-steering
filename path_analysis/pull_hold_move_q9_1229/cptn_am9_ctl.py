"""Control for A2 of cptn_am9.py (2026-12-29 KST, written before any row of this arm, but AFTER the results of the five arms of cptn_am9.py were seen)

L+other64    lever, as many other parts of the same kinds from all later layers held at their value without the lever: the same draws (other0, other1), prompts, seeds 20000-20006, noise and
             program as P+other64. 98 answers.
Rule         Fisher, two-sided. An arm with more than 30 % unfinished answers is reported but not read.
             A2c  L+own64 (46/98) leaks more than L+other64, p < .05 -> what undoes the lever is that THESE heads are held, not that 64 parts are held.
             Also reported: L+other64 against the stored lever rows (24/98) and against the stored rows without a push (50/98).
Usage: python cptn_am9_ctl.py --model=q9 write DIR SHARD N      (DIR needs the sets.json of am_path_q9)"""
import sys

import cptn_am9 as A

A.ARMS = {"L+other64": ("L", ("other0", "other1"), "ref0")}

if __name__ == "__main__":
    a = sys.argv
    assert a[1] == "write", a
    A.write(a[2], int(a[3]), int(a[4]))
