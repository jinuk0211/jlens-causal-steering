import json
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject

src, dst, vals = sys.argv[1:4]
V = json.load(open(vals, encoding="utf-8"))

BLUE = "0.14509 0.49019 0.87843"
ORANGE = "0.95686 0.44705 0.18823"
GRAY = "0.54902 0.54902 0.54902"
DARK = "0.09803 0.09803 0.09803"
WHITE = "1 1 1"
DIA_BIG = "q 0.0 -2.96962 m 2.96962 0.0 l 0.0 2.96962 l -2.96962 0.0 l 0.0 -2.96962 l h B Q "
DIA_SMALL = "q 0.0 -2.13795 m 2.13795 0.0 l 0.0 2.13795 l -2.13795 0.0 l 0.0 -2.13795 l h B Q "
TRI_DOWN = "q -2.96962 2.2 m 2.96962 2.2 l 0.0 -2.2 l -2.96962 2.2 l h B Q "

r = PdfReader(src)
w = PdfWriter(clone_from=r)
page = w.pages[0]
lines = page.get_contents().get_data().decode("latin-1").split("\n")


def path_of(cm, size):
    for i, l in enumerate(lines):
        if l.strip() == cm and lines[i + 1].strip().startswith(f"q 0.0 -{size} m"):
            return lines[i + 1]
    raise SystemExit(f"no marker path {cm} {size}")


CIRC_BIG = path_of("1 0 0 1 470.96248 85.76585 cm", "2.29945")
CIRC_SMALL = path_of("1 0 0 1 470.96248 141.51122 cm", "1.65564")


def block(clip, fill, wd, edge, xx, yy, path, join="1"):
    return ["q ", clip + " ", "W ", "n ", "0 J ", f"{join} j ", f"{fill} rg ", f"{wd} w ", f"{edge} RG ", "[ ] 0.0 d ", "q ",
            f"1 0 0 1 {xx:.5f} {yy:.5f} cm ", path, "Q ", "Q "]


def stroke(clip, cap, wd, col, dash, pts):
    out = ["q ", clip + " ", "W ", "n ", f"{cap} J ", "1 j ", f"{wd} w ", f"{col} RG ", f"{dash} 0.0 d "]
    out.append(f"{pts[0][0]:.5f} {pts[0][1]:.5f} m ")
    out += [f"{x:.5f} {y:.5f} l " for x, y in pts[1:]]
    return out + ["S ", "Q "]


def dagger(tx, ty):
    oy = ty - 3.311
    return ["q ", f"{DARK} RG ", f"{DARK} rg ", "q ", f"1 0 0 1 {tx:.3f} {oy:.3f} cm", "1.0 0.0 0.0 1.0 0.0 0.0 cm ", "q ",
            f"{DARK} rg {DARK} RG", f"1 0 0 1 {-tx:.3f} {-oy:.3f} cm", "BT", f"/F47 5.9776 Tf {tx:.3f} {ty:.3f} Td [(y)]TJ",
            "0 g 0 G", "ET", f"1 0 0 1 {tx:.3f} {oy:.3f} cm", "Q ", f"1 0 0 1 {-tx:.3f} {-oy:.3f} cm", "Q ", "Q "]


def labeled(clip, filled, x, y):
    if filled:
        return block(clip, BLUE, "0.6", WHITE, x, y, CIRC_BIG)
    return block(clip, WHITE, "1.1", BLUE, x, y, CIRC_BIG)


def block_start(cm_line):
    hits = [i for i, l in enumerate(lines) if l.strip() == cm_line]
    assert len(hits) == 1, (cm_line, hits)
    i = hits[0]
    assert lines[i - 1].strip() == "q" and lines[i - 11].strip() == "q" and lines[i + 3].strip() == "Q", (cm_line, lines[i - 11:i + 4])
    return i - 11


ins = {}
drop = set()
notes = []

T = V.get("g12")
if T:
    X = {"8": 360.28859, "64": 426.69299, "256": 470.96248}
    SC = "348.8995 81.66681 134.67653 65.58263 re"
    ST = "348.8995 28.89 134.67653 30.1194 re"
    ysc = lambda v: 81.66681 + v * 65.58263 / 80.0
    yst = lambda v: 28.89 + (v - 60.0) * 30.1194 / 40.0
    Ns = ["8", "64", "256"]
    for panel, clip, yf, key, base_cm, anchor_cm in (
            ("score", SC, ysc, "score", "1 0 0 1 470.96248 119.37677 cm", "1 0 0 1 470.96248 141.51122 cm"),
            ("standard", ST, yst, "std", "1 0 0 1 470.96248 53.7392 cm", "1 0 0 1 470.96248 54.49178 cm")):
        b = T["base"][key]
        s = block_start(base_cm)
        drop.update(range(s, s + 15))
        out = stroke(clip, "0", "0.8", DARK, "[ 0.79701 1.27522 ]", [(X[n], yf(b)) for n in Ns])
        out += stroke(clip, "0", "0.90001", GRAY, "[ 2.68994 1.79329 ]", [(X[n], yf(T[n]["r_" + key])) for n in Ns])
        out += stroke(clip, "2", "1.40001", BLUE, "[ ]", [(X[n], yf(T[n]["h_" + key])) for n in Ns])
        for n in ("8", "64"):
            out += block(clip, GRAY, "0.5", WHITE, X[n], yf(T[n]["r_" + key]), CIRC_SMALL)
        for n in ("8", "64"):
            out += labeled(clip, T[n]["filled"], X[n], yf(T[n]["h_" + key]))
            if key == "std" and T[n]["h_std"] <= b - 10:
                out += dagger(X[n] + 3.616, yf(T[n]["h_std"]) - 6.068)
        ins[block_start(anchor_cm)] = out
        notes.append(f"12B {panel}: base {b}, " + ", ".join(f"N={n} H {T[n]['h_' + key]} rH {T[n]['r_' + key]}" for n in Ns))

S = V.get("e4b_stem64")
if S:
    x = 270.46928 + (210.41504 - 204.06488)
    SC = "192.6752 81.66681 134.67653 65.58263 re"
    ST = "192.6752 28.89 134.67653 30.1194 re"
    ysc = lambda v: 81.66681 + v * 65.58263 / 80.0
    yst = lambda v: 28.89 + (v - 60.0) * 30.1194 / 40.0

    def orange(clip, yy, path):
        if S["filled"]:
            return block(clip, ORANGE, "0.6", WHITE, x, yy, path, "0")
        return block(clip, WHITE, "0.6", ORANGE, x, yy, path, "0")

    def after_stem8(clip):
        hits = [i for i, l in enumerate(lines) if l.strip() == clip and lines[i + 5].strip() == f"{ORANGE} rg"]
        assert len(hits) == 1, (clip, hits)
        i = hits[0]
        while not lines[i].strip().startswith("1 0 0 1 210.41504"):
            i += 1
        return i + 3

    out = block(SC, GRAY, "0.5", WHITE, x, ysc(S["r_score"]), DIA_SMALL, "0") + orange(SC, ysc(S["h_score"]), DIA_BIG)
    ins[after_stem8(SC) + 1] = out
    out = block(ST, GRAY, "0.5", WHITE, x, yst(S["r_std"]), DIA_SMALL, "0")
    if S["h_std"] >= 60:
        ys = yst(S["h_std"])
        out += orange(ST, ys, DIA_BIG)
        tx, ty = x + 3.616, ys - 6.068
    else:
        ys = 28.89 + 2.9
        out += orange(ST, ys, TRI_DOWN)
        tx, ty = x + 4.2, ys - 1.6
    if S["h_std"] <= S["base_std"] - 10:
        out += dagger(tx, ty)
    ins[after_stem8(ST) + 1] = out
    notes.append(f"E4B stem N=64: score H {S['h_score']} rH {S['r_score']}, standard H {S['h_std']} rH {S['r_std']} (base {S['base_std']})")

res = []
for i, l in enumerate(lines):
    if i in ins:
        res += ins[i]
    if i not in drop:
        res.append(l)
s = DecodedStreamObject()
s.set_data("\n".join(res).encode("latin-1"))
page.replace_contents(s.flate_encode())
w.write(dst)
print("\n".join(notes))
print(f"dropped {len(drop)} lines (12B base segments), inserted {sum(len(v) for v in ins.values())} lines")
