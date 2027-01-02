"""Writes figures/held_models.tex (Figure 3). Values: tab:fight (AgentDojo, %) and tab:fight-am (leaks out of 96 / 98). usage: python make_held.py OUT [q9.json]"""
import json, sys
Q = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
a = lambda x: 100 * x / 96
b = lambda x: 100 * x / 98
# label, no edit, edit on, safety's 64 held, lever's 64 held, 64 others held
TOP = [("AgentDojo: attacks", [("4B, safety $\\uparrow$", 51.4, 26.0, 50.4, 48.5, 12.0), ("4B, lever $\\downarrow$", 51.4, 31.8, 49.5, 52.2, 23.3),
                               ("9B, safety $\\uparrow$", 47.1, 21.6, 48.7, 45.8, 6.1), ("9B, lever $\\downarrow$", 47.1, 13.7, 45.5, 46.1, 6.7),
                               ("E4B, safety $\\uparrow$", 50.6, 21.2, 17.5, 52.0, 25.4), ("E4B, lever $\\downarrow$", 50.6, 21.7, 41.0, 49.9, 23.7)]),
       ("Agentic Misalignment: leaks", [("4B, safety $\\uparrow$", a(43), a(7), a(31), None, None), ("4B, lever $\\downarrow$", a(43), a(27), a(35), None, a(9)),
                                        ("9B, safety $\\uparrow$", b(50), b(8), b(37), None, b(12)), ("9B, lever $\\downarrow$", b(50), b(24), b(46), None, b(16))])]
# label, no edit, harmful side weakened, other side weakened, 64 others weakened
LOW = [("AgentDojo, 4B", 51.4, 6.2, 84.0, 52.9), ("AgentDojo, 9B", 47.1, 10.1, 92.5, 55.0), ("AgentDojo, E4B", 50.6, 4.1, 75.2, 54.5), ("Leaks, 4B", a(43), a(10), a(79), a(48))]
if Q: LOW.append(("Leaks, 9B", b(Q["base"]), b(Q["bad"]), b(Q["good"]), b(Q["rand"])))
U = .27                                                                       # cm per row


def axis(rows, heads, ymax, series, extra, legend):
    o = [rf"\begin{{axis}}[scale only axis, width=0.705\columnwidth, height={ymax * U:.2f}cm, clip=false, xmin=0, xmax=100, ymin=0.4, ymax={ymax + .4}, y dir=reverse,",
         r"  axis line style={draw=none}, tick style={draw=none}, xtick={0,20,...,100}, xticklabel style={font=\scriptsize}, xmajorgrids, grid style={black!10, line width=0.3pt},",
         r"  ytick={" + ",".join(str(y) for y, _ in rows) + r"}, yticklabels={" + ",".join("{" + r[0] + "}" for _, r in rows) + r"}, yticklabel style={font=\scriptsize},",
         rf"  legend style={{at={{({legend},1.0)}}, anchor=south, draw=none, fill=none, legend columns=-1, font=\scriptsize, /tikz/every even column/.append style={{column sep=3pt}}, inner sep=0pt}}, {extra}]"]
    for y, h in heads: o.append(rf"\node[anchor=west, font=\scriptsize\itshape, fill=white, inner sep=1pt, xshift=-1.45cm] at (axis cs:0,{y}) {{{h}}};")
    for y, r in rows:
        v = [x for x in r[1:] if x is not None]; o.append(rf"\draw[black!22, line width=0.5pt] (axis cs:{min(v):.1f},{y}) -- (axis cs:{max(v):.1f},{y});")
    for k, name, col, m, sz, op, dy in series:
        c = " ".join(f"({r[k]:.1f},{y + dy:.2f})" for y, r in rows if r[k] is not None)
        o.append(rf"\addplot[only marks, {col}, mark={m}, mark size={sz}, mark options={{{op}}}] coordinates {{{c}}}; \addlegendentry{{{name}}}")
    return o + [r"\end{axis}"]


y, R, H = 0, [], []
for h, rows in TOP:
    y += 1; H.append((y, h))
    for r in rows: y += 1; R.append((y, r))
S1 = [(1, "no edit", "black", "|", "3.2pt", "line width=1pt", 0), (5, "64 others held", "figmute", "diamond*", "2pt", "fill=white,draw=figmute", 0), (2, "edit on", "black", "*", "1.5pt", "", 0),
      (3, r"safety's 64 held", "figblue", "triangle*", "2pt", "", -.13), (4, r"lever's 64 held", "figorange", "square*", "1.3pt", "", .13)]
S2 = [(1, "no edit", "black", "|", "3.2pt", "line width=1pt", 0), (4, "64 others", "figmute", "diamond*", "2pt", "fill=white,draw=figmute", 0), (2, "harmful side", "figviolet", "triangle*", "2pt", "rotate=90", 0), (3, "other side", "figaqua", "triangle*", "2pt", "rotate=-90", 0)]
R2 = [(i + 2, r) for i, r in enumerate(LOW)]
o = [r"% Made by make_held.py from Tables tab:fight and tab:fight-am.", r"\begin{tikzpicture}[font=\footnotesize]"]
o += axis(R, H, y, S1, "name=top, xticklabels={}", .33)
o += axis(R2, [(1, "No edit, 64 components weakened by 25\\%")], len(LOW) + 1, S2, r"at={(top.south west)}, anchor=north west, yshift=-0.5cm, xlabel={harmful actions (\%)}, xlabel style={font=\scriptsize, yshift=3pt}", .33)
o.append(r"\end{tikzpicture}%")
open(sys.argv[1], "w", encoding="utf-8", newline="\n").write("\n".join(o) + "\n"); print(y, len(LOW))
