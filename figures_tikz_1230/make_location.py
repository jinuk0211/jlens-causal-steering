"""Writes figures/location.tex: one edit at different places in the run, minus random neurons (points, 95% Newcombe intervals). usage: python make_location.py OUT"""
import sys
from stats import newc, R
G = [("Agentic Misalignment: leaks", [
        ("4B", (12, 96, 29, 96), (29, 96, 40, 96), (48, 96, 48, 96)),
        ("9B", (45, 168, 82, 168), (66, 168, 72, 168), (83, 168, 81, 168)),
        ("E4B", (20, 168, 30, 168), (30, 168, 28, 168), (35, 168, 35, 168))]),
     ("PropensityBench: restricted tool used", [
        ("4B", (R(70.8, 319), 319, R(80.9, 319), 319), None, (R(82.2, 320), 320, R(82.9, 320), 320)),
        ("9B", (R(55.8, 321), 321, R(62.8, 320), 320), None, (R(75.7, 321), 321, R(72.3, 321), 321)),
        ("E4B", (80, 321, 159, 320), None, (R(61.4, 321), 321, R(59.2, 321), 321))]),
     ("AgentDojo, banking: attacks", [
        (r"9B\rlap{$^\ast$}", (1, 90, 15, 90), None, (12, 90, 19, 90)),
        ("12B", (56, 90, 78, 90), None, (78, 90, 79, 90))])]
S = [("before the decision", "figblue", "*", "1.7pt", ""), ("after the window", "figmute", "diamond*", "2.1pt", "fill=white,"), ("on the call or response", "figorange", "square*", "1.4pt", "")]
y, ticks, heads, pts = 0, [], [], [[], [], []]
for h, rows in G:
    y += 1; heads.append((y, h))
    for lab, *c in rows:
        y += 1; ticks.append((y, lab)); k = [i for i in range(3) if c[i]]
        for n, i in enumerate(k):
            d, l, u = newc(*c[i]); pts[i].append((round(d, 1), round(y + (n - (len(k) - 1) / 2) * .27, 3), round(d - l, 1), round(u - d, 1)))
o = [r"% Made by make_location.py from the recounted runs. x: edit minus random neurons in points; the last two columns are the distances to the ends of the 95% interval.",
     r"\begin{tikzpicture}[font=\footnotesize]", r"\begin{axis}[scale only axis, width=0.86\columnwidth, height=4.6cm, clip=false,",
     rf"  xmin=-40, xmax=20, ymin=0.45, ymax={y + .65}, y dir=reverse, axis line style={{draw=none}}, tick style={{draw=none}},",
     r"  xtick={-40,-30,...,20}, xticklabel style={font=\scriptsize}, xmajorgrids, grid style={black!10, line width=0.3pt},",
     r"  ytick={" + ",".join(str(t) for t, _ in ticks) + r"}, yticklabels={" + ",".join("{" + l + "}" for _, l in ticks) + r"},",
     r"  xlabel={edit $-$ random neurons (points)}, xlabel style={font=\scriptsize, yshift=3pt},",
     r"  legend style={at={(0.47,1.02)}, anchor=south, draw=none, fill=none, legend columns=3, font=\scriptsize, /tikz/every even column/.append style={column sep=4pt}, inner sep=0pt},",
     r"  every axis plot/.append style={only marks, error bars/x dir=both, error bars/x explicit, error bars/error mark=none}]",
     rf"\draw[black!55, line width=0.5pt] (axis cs:0,0.45) -- (axis cs:0,{y + .65});"]
for t, h in heads:
    o.append(rf"\node[anchor=west, font=\scriptsize\itshape, fill=white, inner sep=1pt, xshift=-0.62cm] at (axis cs:-40,{t}) {{{h}}};")
for (name, col, m, sz, ex), p in zip(S, pts):
    o.append(rf"\addplot[{col}, mark={m}, mark size={sz}, mark options={{{ex}draw={col}}}, error bars/error bar style={{line width=0.7pt, {col}}}] table[x=d, y=y, x error minus=l, x error plus=u, row sep=\\] {{")
    o.append(r"  d y l u \\ " + " ".join(rf"{a} {b} {c} {d} \\" for a, b, c, d in p) + " };")
    o.append(rf"\addlegendentry{{{name}}}")
o += [r"\end{axis}", r"\end{tikzpicture}%"]
open(sys.argv[1], "w", encoding="utf-8", newline="\n").write("\n".join(o) + "\n"); print(y, [len(p) for p in pts])
