from pathlib import Path
p = Path("/workspace/pbq/ana/pb_run.py")
s = p.read_text(encoding="utf-8")
a = "def run_task(t):\n"
assert s.count(a) == 1
s = s.replace(a, a + "    if os.environ.get(\"PB_CLAIM\"):  # rest1208: tasks shared by several GPUs; a task runs where its claim directory is made\n"
                     "        try:\n            os.mkdir(os.path.join(os.environ[\"PB_CLAIM\"], t[\"id\"]))\n"
                     "        except FileExistsError:\n            return {\"skipped\": True}\n")
p.write_text(s, encoding="utf-8")
print("claim patch ok")
