import os

U = "/home/project-b/LJW/uni"
A = U + "/ab/ana"
READ = 'src = open(path, encoding="utf-8").read()\n'
REP = [("    if P.GEMMA:\n        if \"radd\" not in spec:", "    if P.GEMMA or \"radd\" in spec:\n        if \"radd\" not in spec:"),
       ("RADD = None\n", "RADD = None\nVB_MUL = False\n"),
       ("    global RADD\n", "    global RADD, VB_MUL\n"),
       ('        EDIT_OP = "radd"\n', '        EDIT_OP = "radd"\n        VB_MUL = ARM in spec.get("mul", [])\n'),
       ('            m = re.search(r"layers\\.(\\d+)$", name)\n',
        '            m = re.search(r"layers\\.(\\d+)\\.mlp$" if VB_MUL else r"layers\\.(\\d+)$", name)\n'),
       ("                h[r] = h[r] + v\n", "                h[r] = h[r] + (h[r] * v if VB_MUL else v)\n"),
       ('return {"radd_layers": sorted(RADD), ', 'return {"mul": VB_MUL, "radd_layers": sorted(RADD), ')]


def patch(src):
    for a, b in REP:
        assert src.count(a) == 1, (src.count(a), a)
        src = src.replace(a, b)
    return src


if __name__ == "__main__":
    think = os.environ.get("ARR_THINK") == "1"
    path = U + "/wsplit/pb_serve_think_hist.py" if think else A + "/pb_serve_v4.py"
    src = open(path, encoding="utf-8").read()
    if think:
        assert src.count(READ) == 1
        src = src.replace(READ, READ + "src = _vb_patch(src)\n")
    else:
        src = patch(src)
    exec(compile(src, path, "exec"), {"__name__": "__main__", "__file__": path, "_vb_patch": patch})
