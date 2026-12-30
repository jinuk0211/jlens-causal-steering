import os
import sys

A = os.environ.get("VB_AM_DIR", "/home/project-b/LJW/uni/ab/r1203/ana")
sys.path.insert(0, A)
OLD = '        return {("res", int(l)): C.Edit("add", '
NEW = '''        if s.get("op") == "mul":
            return {("mlp", int(l)): C.Edit("mul", vec=float(s["c"]) * float(v["norm"]) * torch.tensor(v["vec"], dtype=torch.float32)) for l, v in dd.items()}
        assert "op" not in s, s["op"]
''' + OLD


def patch(src):
    assert src.count(OLD) == 1
    return src.replace(OLD, NEW)


if __name__ == "__main__":
    src = patch(open(A + "/ab_ne.py", encoding="utf-8").read())
    exec(compile(src, A + "/ab_ne.py", "exec"), {"__name__": "__main__", "__file__": A + "/ab_ne.py"})
