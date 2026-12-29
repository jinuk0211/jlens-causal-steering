from pathlib import Path

src = Path("/home/project-b/LJW/agentbench2/ana/pb_run.py")
dst = Path("/home/project-b/LJW/agentbench2/ana/pb_run_claim.py")
s = src.read_text(encoding="utf-8")
a = "import multiprocessing as mp\n"
assert s.count(a) == 1
s = s.replace(a, a + "import os\n")
a = "def run_task(t):\n"
assert s.count(a) == 1
s = s.replace(a, a + "    if os.environ.get(\"PB_CLAIM\"):\n"
                     "        try:\n            os.mkdir(os.path.join(os.environ[\"PB_CLAIM\"], t[\"id\"]))\n"
                     "        except FileExistsError:\n            return {\"skipped\": True}\n")
dst.write_text(s, encoding="utf-8")
print("pb_run_claim.py written")
