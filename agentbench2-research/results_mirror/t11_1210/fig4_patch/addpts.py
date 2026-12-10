import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject

src, dst, n_tick, rest_e, rest_r, std_e, std_r, filled, dagger = sys.argv[1:10]
rest_e, rest_r, std_e, std_r = map(float, (rest_e, rest_r, std_e, std_r))
filled = filled == "1"
dagger = dagger == "1"

TICK_X = {"8": 204.06488, "64": 270.46928, "256": 314.73817}
STEM_DX = 210.41504 - 204.06488
x = TICK_X[n_tick] + STEM_DX

REST_CLIP = "192.6752 259.9157 134.67653 65.58263 re"
STD_CLIP = "192.6752 207.13889 134.67653 30.1194 re"
STD_Y0 = 207.13889
y_rest = lambda v: 259.9157 + v * 65.58263 / 80.0
y_std = lambda v: STD_Y0 + (v - 60.0) * 30.1194 / 40.0

ORANGE = "0.95686 0.44705 0.18823"
GRAY = "0.54902 0.54902 0.54902"
DARK = "0.09803 0.09803 0.09803"
DIA_BIG = "q 0.0 -2.96962 m 2.96962 0.0 l 0.0 2.96962 l -2.96962 0.0 l 0.0 -2.96962 l h B Q "
DIA_SMALL = "q 0.0 -2.13795 m 2.13795 0.0 l 0.0 2.13795 l -2.13795 0.0 l 0.0 -2.13795 l h B Q "
TRI_DOWN = "q -2.96962 2.2 m 2.96962 2.2 l 0.0 -2.2 l -2.96962 2.2 l h B Q "


def block(clip, fill, w, edge, xx, yy, path):
    return "\n".join(["q ", clip + " ", "W ", "n ", "0 J ", "0 j ", f"{fill} rg ", f"{w} w ", f"{edge} RG ", "[ ] 0.0 d ", "q ",
                      f"1 0 0 1 {xx:.5f} {yy:.5f} cm ", path, "Q ", "Q "])


def dagger_block(tx, ty):
    oy = ty - 3.311
    return "\n".join(["q ", f"{DARK} RG ", f"{DARK} rg ", "q ", f"1 0 0 1 {tx:.3f} {oy:.3f} cm", "1.0 0.0 0.0 1.0 0.0 0.0 cm ", "q ",
                      f"{DARK} rg {DARK} RG", f"1 0 0 1 {-tx:.3f} {-oy:.3f} cm", "BT", f"/F47 5.9776 Tf {tx:.3f} {ty:.3f} Td [(y)]TJ",
                      "0 g 0 G", "ET", f"1 0 0 1 {tx:.3f} {oy:.3f} cm", "Q ", f"1 0 0 1 {-tx:.3f} {-oy:.3f} cm", "Q ", "Q "])


def orange(clip, yy, path):
    if filled:
        return block(clip, ORANGE, "0.6", "1 1 1", x, yy, path)
    return block(clip, "1 1 1", "0.6", ORANGE, x, yy, path)


r = PdfReader(src)
w = PdfWriter(clone_from=r)
page = w.pages[0]
c = page.get_contents().get_data().decode("latin-1")
lines = c.split("\n")


def anchor(clip):
    hits = [i for i, l in enumerate(lines) if l.strip() == clip and i + 5 < len(lines) and lines[i + 5].strip() == f"{ORANGE} rg"]
    assert len(hits) == 1, (clip, hits)
    i = hits[0]
    while not lines[i].strip().startswith("1 0 0 1 210.41504"):
        i += 1
    return i + 3


a_rest = anchor(REST_CLIP)
a_std = anchor(STD_CLIP)
rest = block(REST_CLIP, GRAY, "0.5", "1 1 1", x, y_rest(rest_r), DIA_SMALL) + "\n" + orange(REST_CLIP, y_rest(rest_e), DIA_BIG)
std = block(STD_CLIP, GRAY, "0.5", "1 1 1", x, y_std(std_r), DIA_SMALL)
if std_e >= 60:
    ys = y_std(std_e)
    std += "\n" + orange(STD_CLIP, ys, DIA_BIG)
    tx, ty = x + 3.616, ys - 6.068
else:
    ys = STD_Y0 + 2.9
    std += "\n" + orange(STD_CLIP, ys, TRI_DOWN)
    tx, ty = x + 4.2, ys - 1.6
if dagger:
    std += "\n" + dagger_block(tx, ty)
ins = {a_rest: rest, a_std: std}
out = []
for i, l in enumerate(lines):
    out.append(l)
    if i in ins:
        out.append(ins[i])
s = DecodedStreamObject()
s.set_data("\n".join(out).encode("latin-1"))
page.replace_contents(s.flate_encode())
w.write(dst)
print(f"inserted after lines {a_rest}, {a_std}: x {x:.3f}; restricted {rest_e}/{rest_r}; standard {std_e}/{std_r} "
      f"({'on scale' if std_e >= 60 else 'below 60: triangle on the lower edge'}); filled {filled}; dagger {dagger}")
