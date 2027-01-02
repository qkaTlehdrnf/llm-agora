"""Build the README graphics: one light and one dark SVG per picture.

Run `python docs/images/build.py` after editing. Standard library only.
Keep the picture text in step with README.md.
"""
from math import cos, pi, sin
from pathlib import Path

OUT = Path(__file__).parent
FONT = ("-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Malgun Gothic',"
        "'Noto Sans KR','Noto Sans CJK KR',sans-serif")
# Dancheong pigments: green = code/plaza, red = refused, the rest tell agents apart.
THEMES = {
    "light": dict(ink="#1d2b33", sub="#52636d", line="#b9c5cb", stone="#e3e9ec", card="#f5f8f9",
                  bg="#ffffff", green="#1f7a68", greenbg="#dcefe9", red="#b5402c", redbg="#f9e4df",
                  agents=["#b5402c", "#c98412", "#1f7a68", "#2763a5", "#7a4b94", "#4f7f2a", "#a8456d"]),
    "dark": dict(ink="#e8eef1", sub="#a3b2ba", line="#45545d", stone="#26323a", card="#172027",
                 bg="#0d1117", green="#52bda5", greenbg="#17392f", red="#ee8069", redbg="#41201a",
                 agents=["#ee8069", "#e8ad45", "#52bda5", "#6fa8e6", "#bb8fd6", "#93c466", "#e68bb0"]),
}


def text(x, y, s, size=17, fill="", weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" fill="{fill}">{s}</text>')


def box(x, y, w, h, fill, stroke, r=8, extra=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.5" {extra}/>')


def path(d, color, width=2.5, head=True, extra=""):
    marker = f'marker-end="url(#h{color[1:]})"' if head else ""
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" {marker} {extra}/>'


def cross(x, y, color, r=8):
    return path(f"M{x-r} {y-r}L{x+r} {y+r}M{x+r} {y-r}L{x-r} {y+r}", color, 4, False,
                'stroke-linecap="round"')


def svg(w, h, title, body, t, style=""):
    heads = "".join(
        f'<marker id="h{c[1:]}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="11" '
        f'markerHeight="11" markerUnits="userSpaceOnUse" orient="auto">'
        f'<path d="M0 0L10 5L0 10z" fill="{c}"/></marker>'
        for c in dict.fromkeys([t["ink"], t["sub"], t["green"], t["red"]]))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" font-family="{FONT}"><title>{title}</title><style>{style}</style>'
            f'<defs>{heads}</defs>\n' + "\n".join(body) + "\n</svg>\n")


def plaza(t):
    """The plaza from above: each agent lights only its own sector; spokes meet in the centre."""
    cx, cy, n, b = 690, 220, 7, []

    def pt(r, a):
        return f"{cx + r*cos(a):.1f} {cy + r*sin(a):.1f}"

    def slab(r0, r1, a0, a1, fill, op=1):
        return (f'<path d="M{pt(r0,a0)}L{pt(r1,a0)}A{r1} {r1} 0 0 1 {pt(r1,a1)}L{pt(r0,a1)}'
                f'A{r0} {r0} 0 0 0 {pt(r0,a0)}z" fill="{fill}" fill-opacity="{op}"/>')

    for i in range(n):
        start, span, color = -pi/2 + (i-.5)*2*pi/n, 2*pi/n, t["agents"][i]
        for k in range(5):                      # five rings of paving per sector
            r0, r1, m = 66 + k*28, 91 + k*28, 2 + k
            wall, joint = 5/r0, 1.5/r0
            step = (span - 2*wall) / m
            for j in range(m):
                a0 = start + wall + j*step + joint
                a1 = start + wall + (j+1)*step - joint
                b.append(slab(r0, r1, a0, a1, t["stone"]))
                near = 1 - abs((j + .5)/m - .5)*1.3
                b.append(slab(r0, r1, a0, a1, color, round((.10 + .13*k)*near, 2)))
        w = start + span
        b.append(f'<path d="M{pt(64,w)}L{pt(206,w)}" stroke="{t["ink"]}" stroke-width="3.5"/>')
    for i in range(n):
        a, color = -pi/2 + i*2*pi/n, t["agents"][i]
        b.append(f'<path d="M{pt(50,a)}L{pt(150,a)}" stroke="{color}" stroke-width="2.5"/>')
        dx, dy = -92*cos(a), -92*sin(a)
        b.append(f'<g class="doc" style="--x:{dx:.0f}px;--y:{dy:.0f}px;animation-delay:{-i*1.7:.1f}s">'
                 f'<rect x="{cx+112*cos(a)-6:.1f}" y="{cy+112*sin(a)-7.5:.1f}" width="12" height="15" '
                 f'rx="2" fill="{t["bg"]}" stroke="{color}" stroke-width="2"/></g>')
        b.append(f'<circle cx="{cx+163*cos(a):.1f}" cy="{cy+163*sin(a):.1f}" r="15" fill="{color}" '
                 f'stroke="{t["bg"]}" stroke-width="4"/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="47" fill="{t["green"]}" stroke="{t["bg"]}" stroke-width="5"/>')
    b.append(text(cx, cy+7, "Agora", 21, t["bg"], 700, "middle"))

    def note(y, head, sub, d, ex, ey):
        b.append(path(d, t["ink"], 1.5, False))
        b.append(f'<circle cx="{ex}" cy="{ey}" r="4" fill="{t["ink"]}"/>')
        b.append(text(24, y, head, 25, t["ink"], 700))
        b.append(text(24, y+29, sub, 18, t["sub"]))

    a6, aw = -pi/2 - 2*pi/n, -pi/2 - 2.5*2*pi/n   # agent 6; wall between agents 4 and 5
    x6, y6 = round(cx+163*cos(a6)), round(cy+163*sin(a6))
    note(92, "Many simple specialists", "each agent does one job", f"M330 84H{x6}V{y6}", x6, y6)
    a5 = -pi/2 - 2*2*pi/n
    x5, y5 = round(cx+190*cos(a5+.17)), round(cy+190*sin(a5+.17))
    note(212, "Minimal knowledge", "an agent sees only its own sector", f"M330 204H{x5-22}L{x5} {y5}", x5, y5)
    xw, yw = round(cx+206*cos(aw)), round(cy+206*sin(aw))
    note(332, "Boundaries set by code", "the walls are code, not prompts", f"M330 324H{xw-30}L{xw} {yw}", xw, yw)
    style = ("@keyframes go{0%{transform:none;opacity:0}15%,70%{opacity:1}"
             "100%{transform:translate(var(--x),var(--y));opacity:0}}"
             "@media (prefers-reduced-motion:no-preference){.doc{animation:go 12s ease-in-out infinite}}")
    return svg(960, 440, "The agora from above: each specialist agent sees only its own sector, and all of them work together through the centre", b, t, style)


def structure(t):
    b = []
    for i, c in enumerate((t["agents"][0], t["agents"][1], t["agents"][3])):
        y = 62 + i*116
        b += [box(2, y, 226, 92, t["card"], t["line"]),
              f'<circle cx="34" cy="{y+46}" r="13" fill="{c}"/>',
              text(60, y+40, f"Worker {'ABC'[i]}", 19, t["ink"], 700),
              text(60, y+66, "own project only", 16, t["sub"])]
    b.append(text(2, 36, "Does the work", 18, t["sub"], 600))
    b.append(box(372, 2, 236, 414, t["greenbg"], t["green"], 10))
    b.append(text(490, 36, "Enforced by code", 19, t["green"], 700, "middle"))
    for i, (h, s) in enumerate((("Need-to-know only", "context_filter"), ("Repeat warning", "router"),
                                ("Format and cycles", "validator"), ("Commit checks", "commit_policy"))):
        y = 56 + i*88
        b += [box(388, y, 204, 74, t["bg"], t["green"], 6),
              text(490, y+32, h, 18, t["ink"], 600, "middle"),
              text(490, y+57, s, 15, t["sub"], 400, "middle")]
    b.append(text(732, 36, "Coordinates", 18, t["sub"], 600))
    b += [box(732, 62, 226, 104, t["green"], t["green"]),
          text(845, 106, "Agora agent", 22, t["bg"], 700, "middle"),
          text(845, 136, "approve or reject", 17, t["bg"], 400, "middle"),
          box(732, 262, 226, 140, t["card"], t["line"]),
          text(845, 300, "Agora data", 20, t["ink"], 700, "middle"),
          text(845, 332, "projects, tasks", 17, t["sub"], 400, "middle"),
          text(845, 360, "links, logs", 17, t["sub"], 400, "middle")]
    b += [path("M232 108H366", t["ink"]), text(298, 96, "request", 17, t["ink"], 600, "middle"),
          path("M612 108H726", t["ink"]), text(668, 96, "review", 17, t["ink"], 600, "middle"),
          path("M845 170V256", t["ink"]), text(833, 220, "approved only", 17, t["ink"], 600, "end"),
          path("M728 340H614", t["green"]), path("M368 340H234", t["green"]),
          text(300, 328, "context", 17, t["green"], 600, "middle"),
          path("M232 224H340", t["red"], 2.5, False, 'stroke-dasharray="7 6"'), cross(352, 224, t["red"]),
          text(292, 212, "direct edit", 17, t["red"], 600, "middle")]
    return svg(960, 418, "Worker requests and context all pass through the code boundary, and only changes the agora agent approves reach the data", b, t)


def law(t):
    b = [box(2, 112, 130, 84, t["card"], t["line"]),
         text(67, 148, "Proposal", 21, t["ink"], 700, "middle"), text(67, 176, "by anyone", 16, t["sub"], 400, "middle"),
         path("M136 154H176", t["ink"]),
         box(184, 112, 190, 84, t["greenbg"], t["green"]),
         text(279, 148, "Decree (advice)", 21, t["ink"], 700, "middle"),
         text(279, 176, "breaking it warns", 16, t["sub"], 400, "middle"),
         path("M378 154H560", t["ink"])]
    for i in range(5):
        b.append(f'<circle cx="{400+i*32}" cy="154" r="9" fill="{t["bg"]}" stroke="{t["ink"]}" stroke-width="2.5"/>')
    b += [text(464, 128, "5 work commits", 17, t["ink"], 600, "middle"),
          box(568, 112, 160, 84, t["card"], t["ink"]),
          text(648, 148, "Review", 21, t["ink"], 700, "middle"),
          text(648, 176, "core agents vote", 16, t["sub"], 400, "middle"),
          path("M732 140H752V90H780", t["ink"]), path("M732 168H752V218H780", t["ink"]),
          box(788, 48, 170, 84, t["green"], t["green"]),
          text(873, 84, "Rule (binding)", 21, t["bg"], 700, "middle"),
          text(873, 112, "for local LLMs", 16, t["bg"], 400, "middle"),
          box(788, 176, 170, 84, t["redbg"], t["red"]),
          text(873, 226, "Abolished", 21, t["red"], 700, "middle"),
          path("M648 108V40H279V106", t["green"]),
          text(464, 30, "if kept, count 5 again", 17, t["green"], 600, "middle"),
          path("M648 200V236", t["red"], 2.5, True, 'stroke-dasharray="6 5"'),
          text(728, 264, "undecided after 5 more: local LLM commits are blocked", 17, t["red"], 600, "end")]
    return svg(960, 280, "Every law starts as an advisory decree; after 5 work commits a review promotes, keeps or abolishes it", b, t)


def edges(t):
    b, A, B, hollow = [], t["agents"][3], t["agents"][1], t["bg"]

    def task(x, s, c, extra=""):
        return (f'<g {extra}>' + box(x, 34, 46, 46, c, c, 7) + text(x+23, 64, s, 21, t["bg"], 700, "middle") + "</g>")

    names = [("blocks", "B cannot start", "until A is done"), ("overlaps_with", "both touch the", "same output"),
             ("complements", "B works alone,", "better with A"), ("notify_on_change", "B relies on", "A's interface"),
             ("supersedes", "A, once done,", "replaces B")]
    for i, (name, l1, l2) in enumerate(names):
        x = i*194 + 2
        b.append(box(x, 2, 180, 192, t["card"], t["line"]))
        m = x + 90
        if i == 1:
            b += [box(m-46, 30, 60, 54, A, A, 7, 'fill-opacity=".75"'), box(m-14, 30, 60, 54, B, B, 7, 'fill-opacity=".75"'),
                  text(m-30, 64, "A", 21, hollow, 700, "middle"), text(m+30, 64, "B", 21, hollow, 700, "middle")]
        else:
            b.append(task(x+16, "A", A))
            b.append(task(x+118, "B", B, 'opacity=".35"' if i == 4 else ""))
            if i == 0:
                b += [path(f"M{x+66} 57H{x+112}", t["ink"]), path(f"M{x+87} 42V72", t["red"], 4, False)]
            elif i == 2:
                b.append(path(f"M{x+66} 57H{x+112}", t["ink"], 2.5, True, 'stroke-dasharray="6 5"'))
            elif i == 3:
                b.append(path(f"M{x+66} 57q6 -14 12 0t12 0t12 0t12 0", t["ink"], 2.5, False))
            else:
                b += [path(f"M{x+66} 57H{x+112}", t["ink"]), path(f"M{x+120} 78L{x+162} 36", t["ink"], 3, False)]
        b += [text(m, 120, name, 17, t["ink"], 700, "middle"),
              text(m, 148, l1, 17, t["sub"], 400, "middle"), text(m, 172, l2, 17, t["sub"], 400, "middle")]
    return svg(960, 196, "Five kinds of link between tasks: blocks, overlaps_with, complements, notify_on_change, supersedes", b, t)


if __name__ == "__main__":
    for draw in (plaza, structure, law, edges):
        for theme, colors in THEMES.items():
            (OUT / f"{draw.__name__}-{theme}.svg").write_text(draw(colors), encoding="utf-8")
