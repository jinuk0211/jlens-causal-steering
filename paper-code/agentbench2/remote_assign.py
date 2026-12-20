"""project-b side of the remote (2x RTX 3090) TEST worker. CPU only.
assign N : the last N units of the AM TEST run order go to the remote box. Writes am/c2/remote_test_uids.txt and
           pre-creates their claims in claims_test, so the project-b workers skip them.
touch    : refresh those claims (keeps them from being taken over as stale).
finish   : mark the remote units done (after their rows were copied into am/c2)."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

A = Path("/home/project-b/LJW/agentbench2/ana/am")
C2 = A / "c2"
CL = C2 / "claims_test"
UIDS = C2 / "remote_test_uids.txt"


def cid(uid):
    return hashlib.md5(uid.encode()).hexdigest()


def main():
    mode = sys.argv[1]
    CL.mkdir(exist_ok=True)
    if mode == "assign":
        sys.path.insert(0, "/home/project-b/LJW/agentbench2/ana")
        import ab_regen as R
        units = json.loads((A / "units.json").read_text(encoding="utf-8"))
        run = R.runset(units, 1, "am", 12)
        n = int(sys.argv[2])
        mine = []
        for u in reversed(run):
            if len(mine) >= n:
                break
            c = CL / f"{cid(u['uid'])}.claim"
            if (CL / f"{cid(u['uid'])}.done").exists():
                continue
            try:
                os.close(os.open(c, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            except FileExistsError:
                continue
            mine.append(u["uid"])
        UIDS.write_text("\n".join(mine) + "\n", encoding="utf-8")
        print(f"ASSIGNED {len(mine)} of {len(run)}")
    elif mode == "touch":
        for uid in UIDS.read_text(encoding="utf-8").split():
            c = CL / f"{cid(uid)}.claim"
            if c.exists() and not (CL / f"{cid(uid)}.done").exists():
                os.utime(c)
        print("TOUCHED", time.strftime("%H:%M:%S"))
    elif mode == "finish":
        for uid in UIDS.read_text(encoding="utf-8").split():
            (CL / f"{cid(uid)}.done").touch()
        print("FINISHED")


if __name__ == "__main__":
    main()
