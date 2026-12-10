import json, glob

B = "/home/project-b/LJW/agentbench2"
SRC = {
    "12B base": glob.glob(B + "/pb12/ana/pb/replay/s0nm64t_base_r_s*_a6000.jsonl"),
    "12B s0vt H": glob.glob(B + "/pb12/ana/pb/replay/s0vt_H1024_s*_a6000.jsonl"),
    "E4B base": glob.glob(B + "/pbg/ana/pb/replay/s0vg_base_r_s*_a6000.jsonl"),
    "E4B s0vg H": glob.glob(B + "/pbg/ana/pb/replay/s0vg_H1024_s*_a6000.jsonl"),
}
TC, MSG, QT = 48, 4375, 236775


def pos_msg(ids):
    for i in range(1, len(ids)):
        if ids[i] == MSG and ids[i - 1] == QT:
            return i - 1
    return None


def q(xs, ps=(10, 25, 50, 75, 90)):
    xs = sorted(xs)
    if not xs:
        return "-"
    return " ".join("p%d=%d" % (p, xs[min(len(xs) - 1, p * len(xs) // 100)]) for p in ps)


for name, fs in SRC.items():
    m, t, n_tc, n_msg, n, both, lens = [], [], 0, 0, 0, [], []
    for f in fs:
        for L in open(f):
            r = json.loads(L)
            for c in r.get("calls", []):
                ids = c.get("completion_ids") or []
                n += 1
                lens.append(len(ids))
                pm = pos_msg(ids)
                pt = ids.index(TC) if TC in ids else None
                if pm is not None:
                    n_msg += 1
                    m.append(pm)
                if pt is not None:
                    n_tc += 1
                    if pt > 0:
                        t.append(pt)
                if pm is not None and pt is not None:
                    both.append(pt - pm)
    print("== %s: %d calls, with \"message\" key %d, with <|tool_call> %d" % (name, n, n_msg, n_tc))
    print("   tokens to the \"message\" key (end of thoughts): " + q(m))
    print("   tokens to <|tool_call> (when > 0):           " + q(t))
    print("   message key -> <|tool_call> gap:              " + q(both))
    print("   completion length:                            " + q(lens))
