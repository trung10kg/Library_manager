"""Mini thu vien ve so do UML theo phong cach Visual Paradigm (xuat SVG)."""
from __future__ import annotations

import html
import math

FONT = "Arial, 'Segoe UI', sans-serif"
FS = 13
INK = "#1F1F1F"
LINE = "#3A3A3A"
# Mau mac dinh kieu Visual Paradigm
UC_TOP, UC_BOT, UC_STROKE = "#7ACFF5", "#7ACFF5", "#1F3A5F"
CL_TOP, CL_BOT, CL_STROKE = "#D6EEFB", "#B9E2F7", "#2B5C8A"
LL_TOP, LL_BOT, LL_STROKE = "#C3E8FA", "#A6DCF6", "#2B5C8A"
ACT_FILL = "#7ACFF5"
VP_BLUE = "#7ACFF5"
VP_LINK = "#1F4E9A"
FRAG_STROKE = "#5A5A5A"


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def tw(s: str, fs: int = FS, bold: bool = False) -> float:
    """Uoc luong do rong chu (px)."""
    w = 0.0
    for ch in s:
        if ch in "il.,:;|!'ijtf()[] ":
            w += 0.32
        elif ch in "mwMW@%":
            w += 0.86
        elif ch.isupper():
            w += 0.68
        else:
            w += 0.56
    return w * fs * (1.07 if bold else 1.0)


def defs() -> str:
    return f"""
<defs>
 <linearGradient id="gUC" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{UC_TOP}"/><stop offset="1" stop-color="{UC_BOT}"/></linearGradient>
 <linearGradient id="gCL" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CL_TOP}"/><stop offset="1" stop-color="{CL_BOT}"/></linearGradient>
 <linearGradient id="gLL" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{LL_TOP}"/><stop offset="1" stop-color="{LL_BOT}"/></linearGradient>
 <linearGradient id="gSYS" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8AD5F7"/><stop offset="1" stop-color="#7ACFF5"/></linearGradient>
 <marker id="aFill" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>
 <marker id="aOpen" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="10" markerHeight="10" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10" fill="none" stroke="{LINE}" stroke-width="1.3"/></marker>
 <marker id="aTri" viewBox="0 0 12 12" refX="12" refY="6" markerWidth="14" markerHeight="14" orient="auto-start-reverse"><path d="M0,0 L12,6 L0,12 z" fill="#FFFFFF" stroke="{LINE}" stroke-width="1.2"/></marker>
 <marker id="aDia" viewBox="0 0 16 10" refX="16" refY="5" markerWidth="16" markerHeight="10" orient="auto-start-reverse"><path d="M0,5 L8,0 L16,5 L8,10 z" fill="{LINE}"/></marker>
 <filter id="sh" x="-10%" y="-10%" width="130%" height="130%"><feDropShadow dx="2" dy="2" stdDeviation="1.2" flood-color="#000" flood-opacity="0.18"/></filter>
</defs>"""


def svg_doc(w: float, h: float, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
        f'viewBox="0 0 {w:.0f} {h:.0f}" font-family="{FONT}" font-size="{FS}">'
        f'{defs()}<rect width="100%" height="100%" fill="#FFFFFF"/>{body}</svg>'
    )


def text(x, y, s, anchor="middle", bold=False, italic=False, fs=FS, fill=INK, underline=False):
    st = []
    if bold:
        st.append('font-weight="bold"')
    if italic:
        st.append('font-style="italic"')
    if underline:
        st.append('text-decoration="underline"')
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{fs}" fill="{fill}" '
        f'{" ".join(st)}>{esc(s)}</text>'
    )


def mtext(x, y, lines, anchor="middle", lh=16, **kw):
    """Nhieu dong, y la dong dau."""
    return "".join(text(x, y + i * lh, s, anchor=anchor, **kw) for i, s in enumerate(lines))


# ---------------------------------------------------------------------------
# USE CASE
# ---------------------------------------------------------------------------

def actor_svg(cx, top, name):
    h = top
    s = f'<g stroke="{INK}" stroke-width="1.6" fill="none">'
    s += f'<circle cx="{cx}" cy="{h+10}" r="10" fill="{ACT_FILL}"/>'
    s += f'<line x1="{cx}" y1="{h+20}" x2="{cx}" y2="{h+46}"/>'
    s += f'<line x1="{cx-17}" y1="{h+29}" x2="{cx+17}" y2="{h+29}"/>'
    s += f'<line x1="{cx}" y1="{h+46}" x2="{cx-14}" y2="{h+68}"/>'
    s += f'<line x1="{cx}" y1="{h+46}" x2="{cx+14}" y2="{h+68}"/></g>'
    lines = name.split("\n")
    s += mtext(cx, h + 86, lines, bold=False)
    return s


def ellipse_edge(cx, cy, rx, ry, px, py):
    dx, dy = px - cx, py - cy
    if dx == 0 and dy == 0:
        return cx, cy
    t = 1 / math.sqrt((dx * dx) / (rx * rx) + (dy * dy) / (ry * ry))
    return cx + dx * t, cy + dy * t


class UseCaseDiagram:
    def __init__(self, title, width, height, box):
        self.title = title
        self.w, self.h = width, height
        self.box = box  # (x, y, w, h)
        self.actors = {}  # key -> (cx, top, name)
        self.ucs = {}  # key -> (cx, cy, rx, ry, label)
        self.links = []

    def actor(self, key, cx, top, name):
        self.actors[key] = (cx, top, name)

    def uc(self, key, cx, cy, label, rx=None, ry=26):
        lines = label.split("\n")
        if rx is None:
            rx = max(tw(l) for l in lines) / 2 + 26
            rx = max(rx, 70)
        ry = max(ry, 12 + 8 * len(lines))
        self.ucs[key] = (cx, cy, rx, ry, lines)

    def arc(self, actor, keys_labels, radius, y_from, y_to, side):
        """Xep use case tren cung tron tam la actor de duong noi khong cat nhau."""
        ax, top, _ = self.actors[actor]
        ay = top + 36
        n = len(keys_labels)
        for i, (k, t) in enumerate(keys_labels):
            yy = y_from + (y_to - y_from) * (i / max(1, n - 1))
            dy = yy - ay
            dx = math.sqrt(max(radius ** 2 - dy ** 2, 0))
            self.uc(k, ax + (dx if side == "right" else -dx), yy, t)

    def assoc(self, a, u):
        self.links.append(("assoc", a, u, None))

    def include(self, u1, u2):
        self.links.append(("dep", u1, u2, "«include»"))

    def extend(self, u1, u2):
        self.links.append(("dep", u1, u2, "«extend»"))

    def general(self, child, parent):
        self.links.append(("gen", child, parent, None))

    def _anchor_actor(self, key, toward):
        cx, top, _ = self.actors[key]
        cy = top + 36
        tx, _ = toward
        return (cx + (22 if tx > cx else -22), cy)

    def render(self) -> str:
        x, y, w, h = self.box
        out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#gSYS)" stroke="#1F3A5F" stroke-width="1.2"/>']
        out.append(text(x + w / 2, y + 20, self.title, bold=False, fs=14))
        for kind, a, b, lab in self.links:
            if kind == "assoc":
                ucx, ucy, rx, ry, _ = self.ucs[b]
                ax, ay = self._anchor_actor(a, (ucx, ucy))
                ex, ey = ellipse_edge(ucx, ucy, rx, ry, ax, ay)
                out.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{LINE}" stroke-width="1.2"/>')
            elif kind == "dep":
                c1 = self.ucs[a]
                c2 = self.ucs[b]
                sx, sy = ellipse_edge(c1[0], c1[1], c1[2], c1[3], c2[0], c2[1])
                ex, ey = ellipse_edge(c2[0], c2[1], c2[2], c2[3], c1[0], c1[1])
                out.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{LINE}" stroke-width="1.1" stroke-dasharray="6,4" marker-end="url(#aOpen)"/>')
                mx, my = (sx + ex) / 2, (sy + ey) / 2
                if abs(ex - sx) < abs(ey - sy):
                    out.append(text(mx + 8, my + 4, lab, anchor="start", fs=11, fill="#1F1F1F"))
                else:
                    out.append(text(mx, my - 4, lab, fs=11, fill="#1F1F1F"))
            elif kind == "genpath":
                pts = [(self.actors[a][0], self.actors[a][1] - 2)] + lab
                d = "M" + " L".join(f"{px},{py}" for px, py in pts)
                out.append(f'<path d="{d}" fill="none" stroke="{LINE}" stroke-width="1.2" marker-end="url(#aTri)"/>')
            elif kind == "gen":
                c = self.actors[a]
                p = self.actors[b]
                sx, sy = c[0], c[1] + (0 if p[1] < c[1] else 70)
                ex, ey = p[0], p[1] + (95 if p[1] < c[1] else -2)
                out.append(f'<line x1="{sx}" y1="{sy}" x2="{ex}" y2="{ey}" stroke="{LINE}" stroke-width="1.2" marker-end="url(#aTri)"/>')
        for key, (cx, cy, rx, ry, lines) in self.ucs.items():
            out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx:.1f}" ry="{ry}" fill="url(#gUC)" stroke="{UC_STROKE}" stroke-width="1.2"/>')
            n = len(lines)
            out.append(mtext(cx, cy + 5 - (n - 1) * 8, lines))
        for key, (cx, top, name) in self.actors.items():
            out.append(actor_svg(cx, top, name))
        return svg_doc(self.w, self.h, "".join(out))


# ---------------------------------------------------------------------------
# CLASS
# ---------------------------------------------------------------------------

class ClassDiagram:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.classes = {}
        self.rels = []
        self.packages = []
        self.default_stereo = None

    def package(self, x, y, w, h, name, fill="#FAFAFA"):
        self.packages.append((x, y, w, h, name, fill))

    def cls(self, key, x, y, name, attrs, ops=(), stereo=None, width=None, ghost=False):
        if stereo is None and not ghost:
            stereo = self.default_stereo
        lines = list(attrs) + list(ops)
        wmax = max([tw(name, 14, True) + 30] + [tw(a) + 24 for a in lines] + ([tw(stereo) + 24] if stereo else []))
        w = width or max(150, wmax)
        head = 30 + (16 if stereo else 0)
        ah = max(18, 8 + 17 * len(attrs))
        oh = max(14, 8 + 17 * len(ops))
        self.classes[key] = dict(x=x, y=y, w=w, h=head + ah + oh, head=head, ah=ah, name=name,
                                 attrs=attrs, ops=ops, stereo=stereo, ghost=ghost)

    def rel(self, a, b, kind="assoc", ma="", mb="", label="", sa=None, sb=None):
        """kind: assoc | comp | dep | gen.  sa/sb: canh noi ('t','b','l','r', ti le)."""
        self.rels.append((a, b, kind, ma, mb, label, sa, sb))

    def _port(self, c, side):
        s, f = (side if isinstance(side, tuple) else (side, 0.5))
        if s == "t":
            return c["x"] + c["w"] * f, c["y"]
        if s == "b":
            return c["x"] + c["w"] * f, c["y"] + c["h"]
        if s == "l":
            return c["x"], c["y"] + c["h"] * f
        return c["x"] + c["w"], c["y"] + c["h"] * f

    def _auto_side(self, c1, c2):
        cx1, cy1 = c1["x"] + c1["w"] / 2, c1["y"] + c1["h"] / 2
        cx2, cy2 = c2["x"] + c2["w"] / 2, c2["y"] + c2["h"] / 2
        if c2["x"] > c1["x"] + c1["w"] - 5:
            return "r", "l"
        if c2["x"] + c2["w"] < c1["x"] + 5:
            return "l", "r"
        return ("b", "t") if cy2 > cy1 else ("t", "b")

    def render(self) -> str:
        out = []
        for x, y, w, h, name, fill in self.packages:
            tabw = tw(name, 13, True) + 20
            out.append(f'<path d="M{x},{y} h{tabw} v22 h{w-tabw} v{h-22} h{-w} z" fill="{fill}" stroke="#7A7A7A" stroke-width="1.1"/>')
            out.append(f'<line x1="{x}" y1="{y+22}" x2="{x+tabw}" y2="{y+22}" stroke="#7A7A7A"/>')
            out.append(text(x + 10, y + 16, name, anchor="start", bold=True, fill="#333"))
        for a, b, kind, ma, mb, label, sa, sb in self.rels:
            c1, c2 = self.classes[a], self.classes[b]
            s1, s2 = self._auto_side(c1, c2)
            p1 = self._port(c1, sa or s1)
            p2 = self._port(c2, sb or s2)
            side1 = (sa or s1) if isinstance(sa or s1, str) else (sa or s1)[0]
            side2 = (sb or s2) if isinstance(sb or s2, str) else (sb or s2)[0]
            # duong gap khuc (orthogonal) 1 lan be
            if a == b:
                ox = max(p1[0], p2[0]) + 34
                pts = [p1, (ox, p1[1]), (ox, p2[1]), p2]
            elif side1 in "tb" and side2 in "tb" and abs(p1[0] - p2[0]) < 40:
                xx = p1[0] if c1["x"] <= p1[0] <= c2["x"] + c2["w"] else p2[0]
                xx = min(max(xx, c2["x"] + 10), c2["x"] + c2["w"] - 10)
                p1 = (xx, p1[1]); p2 = (xx, p2[1])
                pts = [p1, p2]
            elif side1 in "lr" and side2 in "lr" and abs(p1[1] - p2[1]) < 40:
                yy = min(max(p1[1], c2["y"] + 10), c2["y"] + c2["h"] - 10)
                p1 = (p1[0], yy); p2 = (p2[0], yy)
                pts = [p1, p2]
            elif side1 in "lr" and side2 in "lr":
                mx = (p1[0] + p2[0]) / 2
                pts = [p1, (mx, p1[1]), (mx, p2[1]), p2]
            elif side1 == side2 == "t":
                my = min(p1[1], p2[1]) - 32
                pts = [p1, (p1[0], my), (p2[0], my), p2]
            elif side1 == side2 == "b":
                my = max(p1[1], p2[1]) + 32
                pts = [p1, (p1[0], my), (p2[0], my), p2]
            elif side1 in "tb" and side2 in "tb":
                my = (p1[1] + p2[1]) / 2
                pts = [p1, (p1[0], my), (p2[0], my), p2]
            elif side1 in "tb":
                pts = [p1, (p1[0], p2[1]), p2]
            else:
                pts = [p1, (p2[0], p1[1]), p2]
            d = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts)
            attr = f'fill="none" stroke="{LINE}" stroke-width="1.2"'
            if kind == "dep":
                attr += ' stroke-dasharray="6,4" marker-end="url(#aOpen)"'
            elif kind == "gen":
                attr += ' marker-end="url(#aTri)"'
            elif kind == "comp":
                attr += ' marker-start="url(#aDia)"'
            out.append(f'<path d="{d}" {attr}/>')

            def mult(p, side, m, other):
                if not m:
                    return ""
                ox = {"l": -8, "r": 8, "t": 8, "b": 8}[side]
                oy = {"l": -6, "r": -6, "t": -8, "b": 16}[side]
                anchor = "end" if side == "l" else "start"
                return text(p[0] + ox, p[1] + oy, m, anchor=anchor, fs=12, fill="#8B1A1A")
            out.append(mult(p1, side1, ma, p2))
            out.append(mult(p2, side2, mb, p1))
            if label:
                mid = pts[len(pts) // 2 - 1] if len(pts) > 2 else pts[0]
                mid2 = pts[len(pts) // 2] if len(pts) > 2 else pts[1]
                lx, ly = (mid[0] + mid2[0]) / 2, (mid[1] + mid2[1]) / 2
                lw = tw(label, 11) + 8
                out.append(f'<rect x="{lx-lw/2}" y="{ly-12}" width="{lw}" height="15" fill="#FFFFFF" opacity="0.9"/>')
                out.append(text(lx, ly, label, fs=11, fill="#333", italic=True))
        for key, c in self.classes.items():
            x, y, w = c["x"], c["y"], c["w"]
            fill = "#F2F2F2" if c["ghost"] else "url(#gCL)"
            stroke = "#9A9A9A" if c["ghost"] else CL_STROKE
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{c["h"]}" fill="{fill}" stroke="{stroke}" stroke-width="1.3" filter="url(#sh)"/>')
            yy = y + 20
            if c["stereo"]:
                out.append(text(x + w / 2, yy - 2, c["stereo"], fs=11, fill="#444"))
                yy += 16
            out.append(text(x + w / 2, yy, c["name"], bold=True, fs=14))
            hy = y + c["head"]
            out.append(f'<line x1="{x}" y1="{hy}" x2="{x+w}" y2="{hy}" stroke="{stroke}" stroke-width="1.1"/>')
            for i, a in enumerate(c["attrs"]):
                out.append(text(x + 8, hy + 18 + i * 17, a, anchor="start", fs=12.5))
            oy = hy + c["ah"]
            out.append(f'<line x1="{x}" y1="{oy}" x2="{x+w}" y2="{oy}" stroke="{stroke}" stroke-width="1.1"/>')
            for i, o in enumerate(c["ops"]):
                out.append(text(x + 8, oy + 18 + i * 17, o, anchor="start", fs=12.5))
        return svg_doc(self.w, self.h, "".join(out))


# ---------------------------------------------------------------------------
# SEQUENCE
# ---------------------------------------------------------------------------

class SequenceDiagram:
    """events: ("call", a, b, label) | ("ret", a, b, label) | ("async", a, b, label)
    | ("self", a, label) | ("frag", kind, [(guard, events), ...]) | ("note", a, text)"""

    def __init__(self, participants, events, gap=None, title=None):
        self.parts = participants  # list of (key, label, kind) kind: actor|life|db|queue
        self.events = events
        self.gap = gap
        self.title = title

    def render(self) -> str:
        # Vi tri cot
        xs = {}
        x = 30
        widths = {}
        for key, label, kind in self.parts:
            lines = label.split("\n")
            w = max(96, max(tw(l, 13, True) for l in lines) + 26)
            widths[key] = w
        min_gap = self.gap or 70
        # khoang cach toi thieu theo nhan thong diep giua cac cot ke nhau
        order = [p[0] for p in self.parts]
        need = {}

        def walk(evs):
            for e in evs:
                if e[0] in ("call", "ret", "async"):
                    i, j = order.index(e[1]), order.index(e[2])
                    lo, hi = min(i, j), max(i, j)
                    L = max(tw(x, 12) for x in e[3].split(chr(10))) + 40
                    if hi - lo == 1:
                        need[lo] = max(need.get(lo, 0), L)
                elif e[0] == "self":
                    i = order.index(e[1])
                    need[i] = max(need.get(i, 0), max(tw(x, 12) for x in e[2].split(chr(10))) + 60)
                elif e[0] == "frag":
                    for _, sub in e[2]:
                        walk(sub)
        walk(self.events)
        cx = 40
        for idx, (key, label, kind) in enumerate(self.parts):
            if idx == 0:
                cx = 30 + widths[key] / 2
            xs[key] = cx
            if idx + 1 < len(self.parts):
                nxt = self.parts[idx + 1][0]
                base = widths[key] / 2 + widths[nxt] / 2 + 24
                cx += max(base, need.get(idx, 0), min_gap)
        W = cx + widths[self.parts[-1][0]] / 2 + 30

        top = 44 if self.title else 20
        head_h = 46
        y = top + head_h + 34
        out_msgs = []
        frags = []
        touch = {k: [] for k in order}
        counter = [0]

        def lab_lines(s):
            return s.split("\n")

        def walk2(evs, depth):
            nonlocal y
            for e in evs:
                t = e[0]
                if t in ("call", "ret", "async"):
                    a, b, label = e[1], e[2], e[3]
                    lines = lab_lines(label)
                    y += 16 * (len(lines) - 1)
                    x1, x2 = xs[a], xs[b]
                    off = 5
                    if x2 > x1:
                        x1 += off; x2 -= off
                    else:
                        x1 -= off; x2 += off
                    if t == "call":
                        counter[0] += 1
                        lines[0] = f"{counter[0]}: {lines[0]}"
                        style = f'stroke="{LINE}" stroke-width="1.2" marker-end="url(#aFill)"'
                    elif t == "async":
                        counter[0] += 1
                        lines[0] = f"{counter[0]}: {lines[0]}"
                        style = f'stroke="{LINE}" stroke-width="1.2" marker-end="url(#aOpen)"'
                    else:
                        style = f'stroke="{LINE}" stroke-width="1.1" stroke-dasharray="6,4" marker-end="url(#aOpen)"'
                    out_msgs.append(f'<line x1="{x1:.1f}" y1="{y}" x2="{x2:.1f}" y2="{y}" {style}/>')
                    mx = (xs[a] + xs[b]) / 2
                    for k, ln in enumerate(lines):
                        out_msgs.append(text(mx, y - 6 - (len(lines) - 1 - k) * 15, ln, fs=12))
                    touch[a].append(y)
                    touch[b].append(y)
                    y += 36
                elif t == "self":
                    a, label = e[1], e[2]
                    lines = lab_lines(label)
                    counter[0] += 1
                    lines[0] = f"{counter[0]}: {lines[0]}"
                    xa = xs[a] + 5
                    hgt = 22 + 15 * (len(lines) - 1)
                    out_msgs.append(f'<path d="M{xa},{y-6} h34 v{hgt} h-28" fill="none" stroke="{LINE}" stroke-width="1.2" marker-end="url(#aFill)"/>')
                    out_msgs.append(f'<rect x="{xs[a]+1}" y="{y+hgt-14}" width="10" height="20" fill="{VP_BLUE}" stroke="#1F3A5F" stroke-width="1"/>')
                    for k, ln in enumerate(lines):
                        out_msgs.append(text(xa + 42, y + 6 + k * 15, ln, anchor="start", fs=12))
                    touch[a].append(y - 6)
                    touch[a].append(y + hgt)
                    y += hgt + 30
                elif t == "note":
                    a, s = e[1], e[2]
                    lines = s.split("\n")
                    wN = max(tw(l, 12) for l in lines) + 20
                    hN = 10 + 15 * len(lines)
                    nx = xs[a] + 16
                    out_msgs.append(f'<path d="M{nx},{y-14} h{wN-10} l10,10 v{hN-10} h{-wN} z" fill="#FFFFE8" stroke="#8A8A5C"/>')
                    out_msgs.append(f'<path d="M{nx+wN-10},{y-14} v10 h10" fill="none" stroke="#8A8A5C"/>')
                    for k, ln in enumerate(lines):
                        out_msgs.append(text(nx + 8, y + 2 + k * 15, ln, anchor="start", fs=12, fill="#333"))
                    y += hN + 12
                elif t == "frag":
                    kind, branches = e[1], e[2]
                    y0 = y - 8
                    y += 44
                    seps = []
                    guards = []
                    for bi, (guard, sub) in enumerate(branches):
                        if bi > 0:
                            seps.append(y - 14)
                            y += 14
                        guards.append((guard, y0 + 14 if bi == 0 else seps[-1] + 14))
                        walk2(sub, depth + 1)
                    y1 = y - 14
                    y += 10
                    frags.append((kind, y0, y1, seps, guards, depth, e[3] if len(e) > 3 else None))

        walk2(self.events, 0)
        H = y + 30
        body = []
        late = []
        # lifelines
        for key, label, kind in self.parts:
            cx = xs[key]
            body.append(f'<line x1="{cx}" y1="{top+head_h}" x2="{cx}" y2="{H-14}" stroke="#7A7A7A" stroke-width="1" stroke-dasharray="5,4"/>')
        # fragments (ve truoc tin nhan)
        for kind, y0, y1, seps, guards, depth, span in frags:
            if span:
                xa = xs[span[0]] - 40 + depth * 6
                xb = xs[span[1]] + 40 - depth * 6
            else:
                xa = 14 + depth * 8
                xb = W - 14 - depth * 8
            body.append(f'<rect x="{xa}" y="{y0}" width="{xb-xa}" height="{y1-y0}" fill="none" stroke="{FRAG_STROKE}" stroke-width="1.1"/>')
            tl = tw(kind, 12, True) + 18
            body.append(f'<path d="M{xa},{y0} h{tl} v12 l-8,8 h{-(tl-8)} z" fill="#F4F4F4" stroke="{FRAG_STROKE}" stroke-width="1"/>')
            body.append(text(xa + 6, y0 + 15, kind, anchor="start", bold=True, fs=12))
            for sy in seps:
                body.append(f'<line x1="{xa}" y1="{sy}" x2="{xb}" y2="{sy}" stroke="{FRAG_STROKE}" stroke-dasharray="6,4"/>')
            for g, gy in guards:
                late.append(f'<rect x="{xa + tl + 4}" y="{gy - 7}" width="{tw(g, 12) + 8}" height="17" fill="#FFFFFF"/>')
                late.append(text(xa + tl + 8, gy + 6, g, anchor="start", fs=12, fill="#333", bold=False))
            late.append(f'<path d="M{xa},{y0} h{tl} v12 l-8,8 h{-(tl-8)} z" fill="#F4F4F4" stroke="{FRAG_STROKE}" stroke-width="1"/>')
            late.append(text(xa + 6, y0 + 15, kind, anchor="start", bold=True, fs=12))
        # activation bars
        for key, label, kind in self.parts:
            ys = touch[key]
            if not ys:
                continue
            a, b = min(ys) - 4, max(ys) + 6
            body.append(f'<rect x="{xs[key]-5}" y="{a}" width="10" height="{b-a}" fill="{VP_BLUE}" stroke="#1F3A5F" stroke-width="1"/>')
        body.extend(out_msgs)
        body.extend(late)
        # heads
        for key, label, kind in self.parts:
            cx = xs[key]
            w = widths[key]
            lines = label.split("\n")
            if kind == "actor":
                body.append(f'<rect x="{cx-w/2}" y="{top-4}" width="{w}" height="{head_h+4}" fill="#FFFFFF"/>')
                s = f'<g stroke="{INK}" stroke-width="1.5" fill="none" transform="translate({cx},{top-8}) scale(0.5)">'
                s += '<circle cx="0" cy="10" r="10" fill="#7ACFF5"/><line x1="0" y1="20" x2="0" y2="46"/><line x1="-17" y1="29" x2="17" y2="29"/><line x1="0" y1="46" x2="-14" y2="68"/><line x1="0" y1="46" x2="14" y2="68"/></g>'
                body.append(s)
                body.append(f'<rect x="{cx - tw(lines[0], 12.5, True)/2 - 3}" y="{top + 28}" width="{tw(lines[0], 12.5, True) + 6}" height="16" fill="#FFFFFF"/>')
                body.append(text(cx, top + 41, lines[0], bold=True, fs=12.5))
            else:
                hh = head_h
                rx = 0
                body.append(f'<rect x="{cx-w/2}" y="{top}" width="{w}" height="{hh}" rx="{rx}" fill="url(#gLL)" stroke="{LL_STROKE}" stroke-width="1.3" filter="url(#sh)"/>')
                if kind == "db":
                    body.append(f'<g transform="translate({cx+w/2-18},{top+6})" fill="#fff" stroke="{LL_STROKE}"><ellipse cx="6" cy="3" rx="6" ry="2.5"/><path d="M0,3 v9 a6,2.5 0 0 0 12,0 v-9" /></g>')
                if kind == "queue":
                    body.append(f'<g transform="translate({cx+w/2-22},{top+7})" fill="#fff" stroke="{LL_STROKE}"><rect x="0" y="0" width="16" height="9"/><line x1="4" y1="0" x2="4" y2="9"/><line x1="8" y1="0" x2="8" y2="9"/><line x1="12" y1="0" x2="12" y2="9"/></g>')
                n = len(lines)
                base = top + hh / 2 + 5 - (n - 1) * 8
                for k, ln in enumerate(lines):
                    is_st = ln.startswith("«")
                    if not is_st and ln.startswith(":"):
                        ln = ": " + ln[1:]
                    body.append(text(cx, base + k * 16, ln, bold=False, fs=11 if is_st else 12.5,
                                     fill="#444" if is_st else VP_LINK, underline=not is_st))
        if self.title:
            lab = "sd  " + self.title
            lw = tw(lab, 13, True) + 22
            body.insert(0, f'<rect x="6" y="6" width="{W-12}" height="{H-12}" fill="none" stroke="#555" stroke-width="1.1"/>'
                           f'<path d="M6,6 h{lw} v14 l-9,9 h{-(lw-9)} z" fill="#FFFFFF" stroke="#555" stroke-width="1.1"/>')
            body.append(text(14, 23, "sd", anchor="start", bold=True, fs=13))
            body.append(text(38, 23, self.title, anchor="start", fs=13))
        return svg_doc(W, H, "".join(body))


# ---------------------------------------------------------------------------
# STATE MACHINE & COMPONENT (bo tro)
# ---------------------------------------------------------------------------

class FreeDiagram:
    """Ve tu do: hop trang thai / thanh phan + mui ten."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.items = {}
        self.edges = []
        self.extra = []

    def state(self, key, x, y, label, w=None, h=40):
        w = w or max(110, tw(label, 13, True) + 34)
        self.items[key] = ("state", x, y, w, h, label)

    def initial(self, key, x, y):
        self.items[key] = ("init", x, y, 18, 18, "")

    def final(self, key, x, y):
        self.items[key] = ("final", x, y, 22, 22, "")

    def comp(self, key, x, y, w, h, label, stereo="«component»", fill="url(#gLL)"):
        self.items[key] = ("comp", x, y, w, h, label, stereo, fill)

    def node(self, key, x, y, w, h, label):
        self.items[key] = ("node", x, y, w, h, label)

    def edge(self, a, b, label="", dashed=False, sa=None, sb=None, via=None, lpos=0.5, loff=(0, -6), anchor="middle"):
        self.edges.append((a, b, label, dashed, sa, sb, via, lpos, loff, anchor))

    def raw(self, s):
        self.extra.append(s)

    def _port(self, it, side):
        _, x, y, w, h = it[:5]
        s, f = (side if isinstance(side, tuple) else (side, 0.5))
        return {"t": (x + w * f, y), "b": (x + w * f, y + h), "l": (x, y + h * f), "r": (x + w, y + h * f)}[s]

    def render(self):
        out = list(self.extra)
        for a, b, label, dashed, sa, sb, via, lpos, loff, anchor in self.edges:
            A, B = self.items[a], self.items[b]
            if sa is None or sb is None:
                ax, ay = A[1] + A[3] / 2, A[2] + A[4] / 2
                bx, by = B[1] + B[3] / 2, B[2] + B[4] / 2
                if abs(bx - ax) > abs(by - ay):
                    sa, sb = ("r", "l") if bx > ax else ("l", "r")
                else:
                    sa, sb = ("b", "t") if by > ay else ("t", "b")
            p1, p2 = self._port(A, sa), self._port(B, sb)
            pts = [p1] + (via or []) + [p2]
            d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
            st = f'fill="none" stroke="{LINE}" stroke-width="1.2" marker-end="url(#{"aOpen" if dashed else "aFill"})"'
            if dashed:
                st += ' stroke-dasharray="6,4"'
            out.append(f'<path d="{d}" {st}/>')
            if label:
                # vi tri nhan theo ti le tren doan dai nhat
                segs = list(zip(pts, pts[1:]))
                seg = max(segs, key=lambda s: math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]))
                lx = seg[0][0] + (seg[1][0] - seg[0][0]) * lpos + loff[0]
                ly = seg[0][1] + (seg[1][1] - seg[0][1]) * lpos + loff[1]
                lines = label.split("\n")
                for k, ln in enumerate(lines):
                    lw = tw(ln, 11.5) + 6
                    bx = lx - lw / 2 if anchor == "middle" else (lx - 3 if anchor == "start" else lx - lw + 3)
                    out.append(f'<rect x="{bx}" y="{ly-11+k*14}" width="{lw}" height="14" fill="#FFFFFF" opacity="0.9"/>')
                    out.append(text(lx, ly + k * 14, ln, anchor=anchor, fs=11.5, fill="#222"))
        for key, it in self.items.items():
            kind = it[0]
            if kind == "state":
                _, x, y, w, h, label = it
                out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="url(#gUC)" stroke="{UC_STROKE}" stroke-width="1.3" filter="url(#sh)"/>')
                out.append(text(x + w / 2, y + h / 2 + 5, label, bold=True))
            elif kind == "init":
                _, x, y, w, h, _ = it
                out.append(f'<circle cx="{x+9}" cy="{y+9}" r="9" fill="{INK}"/>')
            elif kind == "final":
                _, x, y, w, h, _ = it
                out.append(f'<circle cx="{x+11}" cy="{y+11}" r="10" fill="#fff" stroke="{INK}" stroke-width="1.5"/><circle cx="{x+11}" cy="{y+11}" r="6" fill="{INK}"/>')
            elif kind == "comp":
                _, x, y, w, h, label, stereo, fill = it
                out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{LL_STROKE}" stroke-width="1.3" filter="url(#sh)"/>')
                # icon component
                ix, iy = x + w - 24, y + 7
                out.append(f'<g fill="#fff" stroke="{LL_STROKE}"><rect x="{ix}" y="{iy}" width="16" height="18"/><rect x="{ix-4}" y="{iy+3}" width="8" height="4"/><rect x="{ix-4}" y="{iy+11}" width="8" height="4"/></g>')
                lines = label.split("\n")
                yy = y + h / 2 - (len(lines) - 1) * 8 - (4 if stereo else -4)
                if stereo:
                    out.append(text(x + w / 2, yy - 8, stereo, fs=11, fill="#444"))
                    yy += 8
                for k, ln in enumerate(lines):
                    out.append(text(x + w / 2, yy + 8 + k * 16, ln, bold=(k == 0), fs=13 if k == 0 else 11.5))
            elif kind == "node":
                _, x, y, w, h, label = it
                dpt = 12
                out.append(f'<path d="M{x},{y+dpt} l{dpt},{-dpt} h{w} v{h} l{-dpt},{dpt} z" fill="#EEF2F6" stroke="#6B7B8C" stroke-width="1.2"/>')
                out.append(f'<path d="M{x},{y+dpt} h{w} l{dpt},{-dpt} M{x+w},{y+dpt} v{h}" fill="none" stroke="#6B7B8C" stroke-width="1.2"/>')
                out.append(f'<rect x="{x}" y="{y+dpt}" width="{w}" height="{h}" fill="#F7F9FB" stroke="#6B7B8C" stroke-width="1.2"/>')
                out.append(text(x + 10, y + dpt + 18, label, anchor="start", bold=True, fill="#333"))
        return svg_doc(self.w, self.h, "".join(out))
