"""
Draws the diagrams of the report as SVG, straight from the same text descriptions the
Visual Paradigm plugin reads (see references/diagram-format.md), so the pictures in the
report and the .vpp files share one layout and one set of names.

usage: render_svg.py OUT_DIR SPEC.txt [SPEC.txt ...]
writes OUT_DIR/<spec>.svg, and OUT_DIR/<spec>.png when Playwright is installed (Word needs
a bitmap next to the SVG for old readers; Word itself prints the SVG as vectors).
"""
import math
import os
import sys
from html import escape

from PIL import ImageFont

FONT_FILE = "arial.ttf"
FONT_BOLD = "arialbd.ttf"
SIZE = 11
_fonts = {}

LINE = "#1f2d3d"
# the default colours of Visual Paradigm, so the figures look like the diagrams in the .vpp files
VP_BLUE = "#7acff5"
CLASS_FILL, CLASS_HEAD = VP_BLUE, VP_BLUE
PACKAGE_FILL = "#dcecf8"
LANE_FILL = "#dcecf8"
MARK_RED = "#d0021b"
LANE_HEADER = 30
ACTION_FILL = VP_BLUE
USECASE_FILL = VP_BLUE
TABLE_FILL, TABLE_HEAD = "#fbc995", "#f7a95c"
EXTERNAL_FILL = "#f6ec9c"
PROCESS_FILL = "#ffffff"
LIFELINE_FILL = VP_BLUE
BAR_FILL = VP_BLUE


def font(bold=False, size=SIZE):
    key = (bold, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT_BOLD if bold else FONT_FILE, size)
    return _fonts[key]


def text_width(text, bold=False, size=SIZE):
    return font(bold, size).getlength(text)


class Svg:
    def __init__(self):
        self.parts = []
        self.box = [1e9, 1e9, -1e9, -1e9]

    def grow(self, x1, y1, x2, y2):
        b = self.box
        b[0], b[1], b[2], b[3] = min(b[0], x1), min(b[1], y1), max(b[2], x2), max(b[3], y2)

    def rect(self, x, y, w, h, fill="#fff", rx=0, dash=False, stroke=LINE, width=1):
        d = ' stroke-dasharray="5,3"' if dash else ""
        self.parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
                          f'fill="{fill}" stroke="{stroke}" stroke-width="{width}"{d}/>')
        self.grow(x, y, x + w, y + h)

    def ellipse(self, cx, cy, rx, ry, fill="#fff", stroke=LINE, width=1):
        self.parts.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" '
                          f'stroke="{stroke}" stroke-width="{width}"/>')
        self.grow(cx - rx, cy - ry, cx + rx, cy + ry)

    def line(self, pts, dash=False, width=1):
        d = ' stroke-dasharray="5,3"' if dash else ""
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.parts.append(f'<polyline points="{p}" fill="none" stroke="{LINE}" stroke-width="{width}"{d}/>')
        for x, y in pts:
            self.grow(x, y, x, y)

    def poly(self, pts, fill):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.parts.append(f'<polygon points="{p}" fill="{fill}" stroke="{LINE}" stroke-width="1"/>')
        for x, y in pts:
            self.grow(x, y, x, y)

    def text(self, x, y, s, anchor="start", bold=False, italic=False, size=SIZE, white_back=False, color=None):
        if s == "":
            return
        w = text_width(s, bold, size)
        left = x - (w / 2 if anchor == "middle" else w if anchor == "end" else 0)
        if white_back:
            self.parts.append(f'<rect x="{left - 2:.1f}" y="{y - size + 1:.1f}" width="{w + 4:.1f}" '
                              f'height="{size + 3}" fill="#fff" opacity="0.9"/>')
        style = (' font-weight="bold"' if bold else "") + (' font-style="italic"' if italic else "") +                 (f' fill="{color}"' if color else "")
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}"{style}>'
                          f'{escape(s)}</text>')
        self.grow(left, y - size, left + w, y + 3)

    def render(self, pad=12):
        x1, y1, x2, y2 = self.box
        x1, y1, w, h = x1 - pad, y1 - pad, x2 - x1 + 2 * pad, y2 - y1 + 2 * pad
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
                f'viewBox="{x1:.1f} {y1:.1f} {w:.1f} {h:.1f}" font-family="Arial, Helvetica, sans-serif">\n'
                f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#ffffff"/>\n'
                + "\n".join(self.parts) + "\n</svg>\n")


# ---------- geometry ----------

def clip(shape, toward):
    """The point where a line from the shape's centre toward a point leaves the shape."""
    x, y, w, h, kind = shape["x"], shape["y"], shape["w"], shape["h"], shape["kind"]
    cx, cy = x + w / 2, y + h / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    if dx == 0 and dy == 0:
        return cx, cy
    if kind in ("usecase", "initial", "final"):
        a, b = w / 2, h / 2
        t = 1 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
    elif kind == "decision":
        t = 1 / (abs(dx) / (w / 2) + abs(dy) / (h / 2))
    else:
        tx = (w / 2) / abs(dx) if dx else 1e9
        ty = (h / 2) / abs(dy) if dy else 1e9
        t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def centre(shape):
    return shape["x"] + shape["w"] / 2, shape["y"] + shape["h"] / 2


def unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1
    return dx / n, dy / n


def head(svg, tip, prev, kind):
    """Draws an end marker at tip, for a line arriving from prev; returns where the line should stop."""
    ux, uy = unit(prev, tip)
    px, py = -uy, ux
    if kind == "open":
        L, W = 10, 5
        svg.line([(tip[0] - ux * L + px * W, tip[1] - uy * L + py * W), tip,
                  (tip[0] - ux * L - px * W, tip[1] - uy * L - py * W)])
        return tip
    if kind in ("filled", "hollow"):
        L, W = 11, 5.5
        base = (tip[0] - ux * L, tip[1] - uy * L)
        svg.poly([tip, (base[0] + px * W, base[1] + py * W), (base[0] - px * W, base[1] - py * W)],
                 LINE if kind == "filled" else "#fff")
        return base
    if kind in ("diamond", "hollowdiamond"):
        L, W = 9, 5
        mid = (tip[0] - ux * L, tip[1] - uy * L)
        back = (tip[0] - ux * 2 * L, tip[1] - uy * 2 * L)
        svg.poly([tip, (mid[0] + px * W, mid[1] + py * W), back, (mid[0] - px * W, mid[1] - py * W)],
                 LINE if kind == "diamond" else "#fff")
        return back
    if kind == "crow":           # many
        L, W = 12, 6
        base = (tip[0] - ux * L, tip[1] - uy * L)
        svg.line([(tip[0] + px * W, tip[1] + py * W), base, (tip[0] - px * W, tip[1] - py * W)])
        svg.line([base, tip])
        return tip
    if kind == "bar":            # one
        L, W = 8, 6
        b = (tip[0] - ux * L, tip[1] - uy * L)
        svg.line([(b[0] + px * W, b[1] + py * W), (b[0] - px * W, b[1] - py * W)])
        return tip
    return tip


def snap(shape, inner, end):
    """
    Moves the end of a route onto the shape's border: follows the ray from the neighbouring point
    through the end until it first touches the box. Falls back to the old end when the ray misses.
    """
    x1, y1, x2, y2 = shape["x"], shape["y"], shape["x"] + shape["w"], shape["y"] + shape["h"]
    dx, dy = end[0] - inner[0], end[1] - inner[1]
    if shape["kind"] == "usecase":
        # an ellipse: solve for where the ray first meets its outline
        a, b = shape["w"] / 2, shape["h"] / 2
        cx, cy = x1 + a, y1 + b
        px, py = inner[0] - cx, inner[1] - cy
        qa = (dx / a) ** 2 + (dy / b) ** 2
        qb = 2 * (px * dx / a ** 2 + py * dy / b ** 2)
        qc = (px / a) ** 2 + (py / b) ** 2 - 1
        disc = qb * qb - 4 * qa * qc
        if qa and disc >= 0:
            ts = sorted(t for t in ((-qb - disc ** 0.5) / (2 * qa), (-qb + disc ** 0.5) / (2 * qa)) if t > 0)
            if ts:
                return inner[0] + dx * ts[0], inner[1] + dy * ts[0]
        return None
    best = None
    for t in ([(x1 - inner[0]) / dx, (x2 - inner[0]) / dx] if dx else []) + \
             ([(y1 - inner[1]) / dy, (y2 - inner[1]) / dy] if dy else []):
        if t <= 0:
            continue
        px, py = inner[0] + dx * t, inner[1] + dy * t
        if x1 - 0.5 <= px <= x2 + 0.5 and y1 - 0.5 <= py <= y2 + 0.5 and (best is None or t < best[0]):
            best = (t, (px, py))
    return best[1] if best else None


def join(shape, inner, end):
    """The route end on the border, plus a short square bend when the route runs beside the box."""
    hit = snap(shape, inner, end)
    if hit:
        return [hit]
    x1, y1, x2, y2 = shape["x"], shape["y"], shape["x"] + shape["w"], shape["y"] + shape["h"]
    ex, ey = end
    if y1 <= ey <= y2:
        return [end, (x2 if ex > x2 else x1, ey)]
    if x1 <= ex <= x2:
        return [end, (ex, y2 if ey > y2 else y1)]
    cy = (y1 + y2) / 2
    return [end, (ex, cy), (x2 if ex > x2 else x1, cy)]


def route_of(edge, shapes):
    a, b = shapes[edge["from"]], shapes[edge["to"]]
    if edge["points"]:
        # a hand-made route was measured on Visual Paradigm's box sizes, which differ a little from
        # these, so each end is slid along its segment until it meets the box it belongs to
        pts = list(edge["points"])
        start = join(a, pts[1], pts[0])
        end = join(b, pts[-2], pts[-1])
        return start[::-1] + pts[1:-1] + end
    # straight between the borders, or a small loop for an edge to itself
    if edge["from"] == edge["to"]:
        x, y, w, h = a["x"], a["y"], a["w"], a["h"]
        return [(x + w, y + h * 0.3), (x + w + 25, y + h * 0.3), (x + w + 25, y + h * 0.7), (x + w, y + h * 0.7)]
    if a["kind"] in BOXES and b["kind"] in BOXES:
        return orthogonal(a, b)
    ca, cb = centre(a), centre(b)
    return [clip(a, cb), clip(b, ca)]


BOXES = ("class", "abstract", "interface", "enum", "persistable", "table", "package", "action", "external", "process", "store")


def orthogonal(a, b):
    """A right-angled line between two boxes, as Visual Paradigm's orthogonal style draws it: straight when
    they face each other, otherwise out of the side of one and into the top or bottom of the other."""
    ax1, ay1, ax2, ay2 = a["x"], a["y"], a["x"] + a["w"], a["y"] + a["h"]
    bx1, by1, bx2, by2 = b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]
    lo, hi = max(ax1, bx1), min(ax2, bx2)
    if hi - lo > 10:                                   # one above the other
        x = (lo + hi) / 2
        return [(x, ay2), (x, by1)] if ay2 <= by1 else [(x, ay1), (x, by2)]
    lo, hi = max(ay1, by1), min(ay2, by2)
    if hi - lo > 10:                                   # side by side
        y = (lo + hi) / 2
        return [(ax2, y), (bx1, y)] if ax2 <= bx1 else [(ax1, y), (bx2, y)]
    acx, acy, bcx, bcy = (ax1 + ax2) / 2, (ay1 + ay2) / 2, (bx1 + bx2) / 2, (by1 + by2) / 2
    clamp = lambda v, lo, hi: min(max(v, lo + 12), hi - 12)
    if by1 - ay2 > 20 or ay1 - by2 > 20:               # one below the other: a Z through the gap between them
        down = by1 > ay2
        y1, y2 = (ay2, by1) if down else (ay1, by2)
        x = clamp(bcx, ax1, ax2)
        mid = (y1 + y2) / 2
        return [(x, y1), (x, mid), (clamp(x, bx1, bx2), mid), (clamp(x, bx1, bx2), y2)]
    right = bx1 > ax2                                  # side by side: a Z through the gap between them
    x1, x2 = (ax2, bx1) if right else (ax1, bx2)
    y = clamp(bcy, ay1, ay2)
    mid = (x1 + x2) / 2
    return [(x1, y), (mid, y), (mid, clamp(y, by1, by2)), (x2, clamp(y, by1, by2))]


def middle(pts):
    """Midpoint of the longest segment, a good place for an edge label."""
    best = max(range(len(pts) - 1), key=lambda i: math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
    (x1, y1), (x2, y2) = pts[best], pts[best + 1]
    return (x1 + x2) / 2, (y1 + y2) / 2, abs(x2 - x1) >= abs(y2 - y1)


def near_end(pts, at_start, dist=14, side=9):
    a, b = (pts[0], pts[1]) if at_start else (pts[-1], pts[-2])
    ux, uy = unit(a, b)
    return a[0] + ux * dist - uy * side, a[1] + uy * dist + ux * side


def edge_label(svg, pts, label, size=SIZE):
    if not label:
        return
    x, y, horizontal = middle(pts)
    if horizontal:
        svg.text(x, y - 4, label, "middle", size=size, white_back=True)
    else:
        svg.text(x + 5, y + 4, label, "start", size=size, white_back=True)


# ---------- reading ----------

def parse(path):
    nodes, edges, order = {}, [], []
    with open(path, encoding="utf-8") as f:
        lines = [l.rstrip("\n") for l in f if l.strip()]
    head_ = lines[0].split("|")
    for line in lines[1:]:
        f = line.split("|")
        f += [""] * (11 - len(f))
        if f[0] == "N":
            nodes[f[1]] = {"id": f[1], "kind": f[2], "label": f[3], "x": f[4], "y": f[5], "w": f[6], "h": f[7],
                           "body": f[8], "parent": f[9]}
            order.append(f[1])
        elif f[0] == "E":
            pts = []
            if f[9].strip():
                pts = [tuple(float(v) for v in p.split(",")) for p in f[9].split()]
            edges.append({"kind": f[1], "from": f[2], "to": f[3], "label": f[4], "m1": f[5], "m2": f[6],
                          "r1": f[7], "r2": f[8], "points": pts})
    return head_[1], head_[2], nodes, order, edges


def member(text, operation):
    """'+find(productID:int):CartItem' -> '+find(productID : int) : CartItem', as UML tools print it."""
    def colon(s):
        return " : ".join(p.strip() for p in s.split(":", 1)) if ":" in s else s
    if operation and "(" in text:
        name, rest = text.split("(", 1)
        params, _, ret = rest.rpartition(")")
        params = ", ".join(colon(p) for p in params.split(",") if p.strip())
        ret = ret.lstrip(":").strip()
        return f"{name}({params})" + (f" : {ret}" if ret else "")
    return colon(text)


# ---------- nodes ----------

ROW = 14


def size_class(n):
    attrs, _, ops = n["body"].partition("//")
    attrs = [member(a, False) for a in attrs.split(";") if a.strip()]
    ops = [member(o, True) for o in ops.split(";") if o.strip()]
    title = n["label"]
    stereo = {"interface": "«interface»", "persistable": "«ORM Persistable»"}.get(n["kind"], "")
    w = max([text_width(title, True) + 20, text_width(stereo) + 20, 60] + [text_width(t) + 12 for t in attrs + ops])
    head_h = 20 + (ROW if stereo else 0)
    h = head_h + max(len(attrs) * ROW + 6, 8) + (len(ops) * ROW + 6 if ops else 0)
    n.update(attrs=attrs, ops=ops, stereo=stereo, head_h=head_h)
    return w, h


def draw_class(svg, n):
    x, y, w, h = n["x"], n["y"], n["w"], n["h"]
    svg.rect(x, y, w, h, CLASS_FILL)
    svg.rect(x, y, w, n["head_h"], CLASS_HEAD)
    ty = y + 14
    if n["stereo"]:
        svg.text(x + w / 2, ty, n["stereo"], "middle")
        ty += ROW
    svg.text(x + w / 2, ty, n["label"], "middle", bold=True, italic=n["kind"] in ("abstract", "interface"))
    yy = y + n["head_h"]
    attr_h = max(len(n["attrs"]) * ROW + 6, 8)
    for i, a in enumerate(n["attrs"]):
        svg.text(x + 6, yy + 13 + i * ROW, a)
    if n["ops"]:
        yy += attr_h
        svg.line([(x, yy), (x + w, yy)])
        for i, o in enumerate(n["ops"]):
            svg.text(x + 6, yy + 13 + i * ROW, o)


def size_table(n):
    cols = []
    for c in n["body"].split(";"):
        if not c.strip():
            continue
        p = c.split(":")
        name, typ, flags = p[0], p[1] if len(p) > 1 else "", p[2] if len(p) > 2 else ""
        key = "PK" if "PK" in flags else "FK" if "FK" in flags else ""
        extra = ", ".join(x for x in ("unique" if "U" in flags.split(",") else "",
                                      "null" if "N" in flags.split(",") else "") if x)
        cols.append((key, name, typ, extra))
    name_w = max([text_width(c[1], c[0] == "PK") for c in cols] + [40])
    type_w = max([text_width(c[2] + (f"  ({c[3]})" if c[3] else "")) for c in cols] + [30])
    w = max(28 + name_w + 14 + type_w + 8, text_width(n["label"], True) + 20)
    n.update(cols=cols, name_w=name_w)
    return w, 22 + len(cols) * ROW + 6


def draw_table(svg, n):
    x, y, w, h = n["x"], n["y"], n["w"], n["h"]
    svg.rect(x, y, w, h, TABLE_FILL, rx=3)
    svg.rect(x, y, w, 20, TABLE_HEAD, rx=3)
    svg.text(x + w / 2, y + 14, n["label"], "middle", bold=True)
    for i, (key, name, typ, extra) in enumerate(n["cols"]):
        ty = y + 22 + 12 + i * ROW
        svg.text(x + 5, ty, key, size=9, bold=True)
        svg.text(x + 28, ty, name, bold=key == "PK")
        svg.text(x + 28 + n["name_w"] + 14, ty, typ + (f"  ({extra})" if extra else ""))


def wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if cur and text_width(t) > width:
            lines.append(cur)
            cur = w_
        else:
            cur = t
    return lines + ([cur] if cur else [])


def centred_lines(svg, cx, cy, lines, bold=False):
    top = cy - (len(lines) - 1) * 13 / 2 + 4
    for i, l in enumerate(lines):
        svg.text(cx, top + i * 13, l, "middle", bold=bold)


def place(nodes, order):
    for i in order:
        n = nodes[i]
        k = n["kind"]
        x = float(n["x"]) if n["x"] else 0
        y = float(n["y"]) if n["y"] else 0
        w = float(n["w"]) if n["w"] else None
        h = float(n["h"]) if n["h"] else None
        if k in ("class", "abstract", "interface", "enum", "persistable"):
            aw, ah = size_class(n)
            w, h = w or aw, max(h or 0, ah)
            w = max(w, aw)
        elif k == "table":
            aw, ah = size_table(n)
            w, h = max(w or 0, aw), max(h or 0, ah)
        elif k == "actor":
            w, h = w or 30, h or 62
        elif k in ("initial", "final"):
            w, h = w or 24, h or 24
        elif k == "decision":
            w, h = w or 36, h or 36
        elif k == "usecase":
            w = w or max(120, text_width(n["label"]) + 30)
            h = h or 50
        else:
            w = w or max(100, text_width(n["label"]) + 30)
            h = h or 40
        n.update(x=x, y=y, w=w, h=h)


def draw_node(svg, n):
    k, x, y, w, h = n["kind"], n["x"], n["y"], n["w"], n["h"]
    if k in ("class", "abstract", "interface", "enum", "persistable"):
        draw_class(svg, n)
    elif k == "mark":
        # a numbered red square, explained in a list under the figure
        svg.rect(x, y, 18, 18, MARK_RED, rx=2, stroke=MARK_RED)
        svg.text(x + 9, y + 13, n["label"], "middle", bold=True, color="#ffffff")
    elif k == "highlight":
        svg.rect(x, y, w, h, "none", rx=3, stroke=MARK_RED, width=2.2)
    elif k == "table":
        draw_table(svg, n)
    elif k == "package":
        tab = text_width(n["label"], True) + 16
        svg.rect(x, y - 16, tab, 16, PACKAGE_FILL)
        svg.rect(x, y, w, h, PACKAGE_FILL)
        svg.text(x + 8, y - 4, n["label"], bold=True)
    elif k == "lane":
        # an activity partition: a column with its name in a header band
        svg.rect(x, y, w, h, "#ffffff", width=1.2)
        svg.rect(x, y, w, LANE_HEADER, LANE_FILL, width=1.2)
        svg.text(x + w / 2, y + LANE_HEADER / 2 + 5, n["label"], "middle", bold=True)
    elif k == "system":
        svg.rect(x, y, w, h, "#ffffff", width=1.2)
        svg.text(x + w / 2, y + 16, n["label"], "middle", bold=True)
    elif k == "actor":
        cx = x + w / 2
        svg.ellipse(cx, y + 7, 7, 7)
        svg.line([(cx, y + 14), (cx, y + 38)])
        svg.line([(cx - 13, y + 22), (cx + 13, y + 22)])
        svg.line([(cx - 11, y + 56), (cx, y + 38), (cx + 11, y + 56)])
        svg.text(cx, y + h + 10, n["label"], "middle")
    elif k == "usecase":
        svg.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, USECASE_FILL)
        centred_lines(svg, x + w / 2, y + h / 2, wrap(n["label"], w - 24))
    elif k == "action":
        svg.rect(x, y, w, h, ACTION_FILL, rx=12)
        centred_lines(svg, x + w / 2, y + h / 2, wrap(n["label"], w - 14))
    elif k == "initial":
        svg.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, LINE)
    elif k == "final":
        svg.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, "#fff")
        svg.ellipse(x + w / 2, y + h / 2, w / 2 - 4, h / 2 - 4, LINE)
    elif k in ("decision", "merge"):
        cx, cy = x + w / 2, y + h / 2
        svg.poly([(cx, y), (x + w, cy), (cx, y + h), (x, cy)], ACTION_FILL)
        if n["label"]:
            # above and to the right of the diamond, clear of the incoming flow and of the guards
            svg.text(x + w + 3, y + 5, n["label"], "start")
    elif k in ("fork", "join"):
        svg.rect(x, y, w, h, LINE)
    elif k == "external":
        svg.rect(x, y, w, h, EXTERNAL_FILL)
        centred_lines(svg, x + w / 2, y + h / 2, wrap(n["label"], w - 12), bold=True)
    elif k == "process":
        svg.rect(x, y, w, h, PROCESS_FILL, rx=14, width=1.4)
        svg.line([(x, y + 28), (x + w, y + 28)])
        svg.text(x + w / 2, y + 18, "0", "middle")
        centred_lines(svg, x + w / 2, y + 28 + (h - 28) / 2, wrap(n["label"], w - 16), bold=True)
    elif k == "store":
        svg.rect(x, y, w, h, "#fff")
        svg.text(x + 8, y + h / 2 + 4, n["label"])
    else:
        raise SystemExit(f"Unknown node kind {k}")


# ---------- edges ----------

def draw_edge(svg, e, shapes, diagram):
    k = e["kind"]
    pts = route_of(e, shapes)
    end_start, end_tip, dash = None, None, False
    if k == "association":
        pass
    elif k == "composition":
        end_start = "diamond"
    elif k == "aggregation":
        end_start = "hollowdiamond"
    elif k == "generalization":
        end_start = "hollow"          # in VP a generalization runs from the general class
    elif k == "realization":
        end_start, dash = "hollow", True
    elif k == "dependency":
        end_tip, dash = "open", True
    elif k in ("include", "extend"):
        end_tip, dash = "open", True
    elif k in ("control", "dataflow"):
        end_tip = "open" if k == "control" else "filled"
    elif k == "fk":
        end_start, end_tip = "bar", "crow"
    else:
        raise SystemExit(f"Unknown edge kind {k}")
    pts = [tuple(p) for p in pts]
    first, last = pts[0], pts[-1]
    if end_start:
        stop = head(svg, first, pts[1], end_start)
        pts[0] = stop
    if end_tip and end_tip != "crow":
        stop = head(svg, last, pts[-2], end_tip)
        pts[-1] = stop
    elif end_tip == "crow":
        head(svg, last, pts[-2], "crow")
    svg.line(pts, dash=dash)
    pts[0], pts[-1] = first, last
    if k in ("include", "extend"):
        edge_label(svg, pts, f"«{k}»", size=10)
    elif k == "dependency":
        edge_label(svg, pts, "«use»" if e["label"] == "use" else e["label"], size=10)
    elif k == "control":
        if e["label"]:
            x, y = near_end(pts, True, 16, 10)
            svg.text(x, y + 4, f"[{e['label']}]", "middle", size=10, white_back=True)
    elif k == "fk":
        pass
    else:
        edge_label(svg, pts, e["label"], size=10)
    if k in ("association", "composition", "aggregation") or k == "fk":
        for at_start, m in ((True, e["m1"]), (False, e["m2"])):
            if m:
                x, y = near_end(pts, at_start, 16, 9)
                svg.text(x, y + 4, m, "middle", size=10)
        for at_start, role in ((True, e.get("r1", "")), (False, e.get("r2", ""))):
            if role:              # the role name sits on the other side of the line from the multiplicity
                x, y = near_end(pts, at_start, 22 + text_width(role, size=10) / 2, -10)
                svg.text(x, y + 4, role, "middle", size=10, white_back=True)


# ---------- sequence ----------

TOP, STEP, SPACING, START_X = 90, 42, 210, 70
BAR = 12


def activations(msgs):
    """Same call-stack reading as the VP plugin: a message to a lifeline on the stack returns to it."""
    stack, frames, ends, returns = [], [], [], []

    def find(i):
        for j in range(len(stack) - 1, -1, -1):
            if stack[j]["id"] == i:
                return j
        return -1

    def close(end):
        f = stack.pop()
        f["end"] = max(end, f["last"])

    for i, (a, b, _) in enumerate(msgs):
        at = find(a)
        if at < 0:
            f = {"id": a, "start": i, "last": i, "end": -1}
            stack.append(f)
            frames.append(f)
            at = len(stack) - 1
        while len(stack) - 1 > at:
            close(stack[-1]["last"])
        fr = stack[at]
        fr["last"] = i
        is_return = False
        if b == a:
            to = fr
        elif find(b) >= 0:
            t = find(b)
            while len(stack) - 1 > t:
                close(i)
            to = stack[t]
            to["last"] = i
            is_return = True
        else:
            to = {"id": b, "start": i, "last": i, "end": -1}
            stack.append(to)
            frames.append(to)
        ends.append((fr, to))
        returns.append(is_return)
    while stack:
        close(stack[-1]["last"] + 1)
    return frames, ends, returns


def draw_sequence(nodes, order, edges):
    svg = Svg()
    lines_ = [nodes[i] for i in order if nodes[i]["kind"] in ("lifeline", "seqactor")]
    msgs = [(e["from"], e["to"], e["label"]) for e in edges if e["kind"] == "message"]
    bottom = TOP + STEP * len(msgs) + 10
    cx = {}
    for i, n in enumerate(lines_):
        w = max(80, text_width(n["label"], True) + 24)
        x = START_X + SPACING * i
        c = x + w / 2
        cx[n["id"]] = c
        if n["kind"] == "seqactor":
            svg.ellipse(c, 37, 7, 7)
            svg.line([(c, 44), (c, 62)])
            svg.line([(c - 12, 50), (c + 12, 50)])
            svg.line([(c - 10, 76), (c, 62), (c + 10, 76)])
            svg.text(c, 22, n["label"], "middle", bold=True)
            line_top = 80
        else:
            svg.rect(c - w / 2, 30, w, 34, LIFELINE_FILL)
            svg.text(c, 51, n["label"], "middle", bold=True)
            line_top = 64
        svg.line([(c, line_top), (c, bottom)], dash=True)
    frames, ends, returns = activations(msgs)
    for f in frames:
        top = TOP + STEP * f["start"] - 6
        end = max(TOP + STEP * f["end"] + 10, top + 24)
        svg.rect(cx[f["id"]] - BAR / 2, top, BAR, end - top, BAR_FILL)
    for i, (a, b, label) in enumerate(msgs):
        y = TOP + STEP * i
        x1, x2 = cx[a], cx[b]
        if a == b:
            s = x1 + BAR / 2
            pts = [(s, y), (s + 36, y), (s + 36, y + 16), (s, y + 16)]
            svg.line(pts[:-1] + [(s + 10, y + 16)])
            head(svg, (s, y + 16), (s + 10, y + 16), "filled")
            svg.text(s + 42, y + 12, label)
            continue
        side = BAR / 2 if x2 > x1 else -BAR / 2
        start, tip = (x1 + side, y), (x2 - side, y)
        if returns[i]:
            svg.line([start, tip], dash=True)
            head(svg, tip, start, "open")
        else:
            stop = head(svg, tip, start, "filled")
            svg.line([start, stop])
        svg.text((x1 + x2) / 2, y - 5, label, "middle", white_back=True)
    return svg


# ---------- main ----------

def draw(spec_path):
    diagram, name, nodes, order, edges = parse(spec_path)
    if diagram == "sequence":
        return draw_sequence(nodes, order, edges)
    place(nodes, order)
    svg = Svg()
    # containers first so what sits inside them is painted on top
    containers = [i for i in order if nodes[i]["kind"] in ("package", "system", "lane")]
    for i in containers:
        draw_node(svg, nodes[i])
    for e in edges:
        draw_edge(svg, e, nodes, diagram)
    for i in order:
        if i not in containers:
            draw_node(svg, nodes[i])
    return svg


def to_png(svg_paths):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is not installed, only SVG written")
        return
    with sync_playwright() as p:
        browser = None
        for channel in ("msedge", "chrome", None):
            try:
                browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                break
            except Exception:
                continue
        page = browser.new_page(device_scale_factor=3)
        for path in svg_paths:
            with open(path, encoding="utf-8") as f:
                page.set_content(f'<html><body style="margin:0">{f.read()}</body></html>')
            page.locator("svg").screenshot(path=path[:-4] + ".png")
        browser.close()


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for spec in sys.argv[2:]:
        name = os.path.splitext(os.path.basename(spec))[0]
        path = os.path.join(out_dir, name + ".svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(draw(spec).render())
        written.append(path)
        print("svg", path)
    to_png(written)


if __name__ == "__main__":
    main()
