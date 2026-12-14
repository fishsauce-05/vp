"""
Gives every line of a use case diagram a right-angled route, the way hand-drawn diagrams in the
sample essays look, and writes the routes back into the description so Visual Paradigm and
render_svg.py draw the same lines.

usage: route_usecase.py design/uc_*.txt

Actor lines leave the actor sideways, run along a vertical trunk of their own, and enter the
use case from the side; the use case furthest away gets the trunk nearest the actor, so the
lines of one actor never cross. Include and extend lines go across the gap between two use
cases with one vertical step, or vertically when one sits below the other, and go round any
use case in the way.
"""
import sys

ACTOR_W, ACTOR_H = 30, 62
TRUNK_GAP, TRUNK_STEP = 14, 9
CLEAR = 14
BUS_GAP = 14


class Trunks:
    """The vertical runs already used, so that no two lines share one."""
    def __init__(self):
        self.used = []          # (x, low y, high y, owner)

    def free(self, x, y1, y2, step, owner=None):
        lo, hi = min(y1, y2), max(y1, y2)
        while any(abs(x - ux) < 6 and lo < uh - 1 and hi > ul + 1 and (owner is None or uo != owner)
                  for ux, ul, uh, uo in self.used):
            x += step
        self.used.append((x, lo, hi, owner))
        return x


def read(path):
    with open(path, encoding="utf-8") as f:
        return [l.rstrip("\n") for l in f if l.strip()]


def boxes(lines):
    out = {}
    for line in lines:
        f = line.split("|")
        if f[0] != "N":
            continue
        x, y = float(f[4] or 0), float(f[5] or 0)
        if f[2] == "actor":
            w, h = ACTOR_W, ACTOR_H
        else:
            w, h = float(f[6] or 0), float(f[7] or 0)
        out[f[1]] = {"id": f[1], "kind": f[2], "x": x, "y": y, "w": w, "h": h,
                     "cx": x + w / 2, "cy": y + h / 2}
    return out


def blocked(seg, shapes, skip):
    """True when a horizontal or vertical segment passes through a use case other than its ends."""
    (x1, y1), (x2, y2) = seg
    lo_x, hi_x, lo_y, hi_y = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
    for s in shapes.values():
        if s["kind"] != "usecase" or s["id"] in skip:
            continue
        if lo_x < s["x"] + s["w"] - 2 and hi_x > s["x"] + 2 and lo_y < s["y"] + s["h"] + CLEAR - 4 \
                and hi_y > s["y"] - CLEAR + 4:
            return True
    return False


def side_point(s, toward_x, dy=0.0):
    """A point on the left or right end of a use case ellipse, dy above or below its middle."""
    a, b = s["w"] / 2, s["h"] / 2
    dy = max(-b * 0.6, min(b * 0.6, dy))
    dx = a * (1 - (dy / b) ** 2) ** 0.5
    return (s["cx"] + dx, s["cy"] + dy) if toward_x > s["cx"] else (s["cx"] - dx, s["cy"] + dy)


def actor_routes(edges, shapes, trunks):
    """Routes for the lines of each actor, trunk by trunk."""
    routes = {}
    by_actor = {}
    for i, e in enumerate(edges):
        a, b = shapes[e[2]], shapes[e[3]]
        actor, case = (a, b) if a["kind"] == "actor" else (b, a)
        by_actor.setdefault(actor["id"], []).append((i, case))
    entries = {}            # how many lines already enter each use case, to spread them
    for actor_id, items in by_actor.items():
        actor = shapes[actor_id]
        right = sum(c["cx"] for _, c in items) / len(items) > actor["cx"]
        sign = 1 if right else -1
        sx = actor["x"] + (actor["w"] if right else 0)
        sy = actor["y"] + 25
        plans = []
        for i, case in items:
            n = entries.get(case["id"], 0)
            entries[case["id"]] = n + 1
            end = side_point(case, actor["cx"], (n % 2 * 2 - 1) * 8 * ((n + 1) // 2))
            turn_y, over = end[1], None
            if blocked(((sx, end[1]), end), shapes, {case["id"]}):
                # another use case stands in front: come down onto this one from above
                over = case["y"] - 18
                turn_y = over
            plans.append([i, case, end, turn_y, over])
        level = [p for p in plans if p[4] is None and actor["y"] + 8 <= p[2][1] <= actor["y"] + actor["h"] - 8]
        if level:
            sy = level[0][2][1]       # the straight line to a level use case doubles as the shared stub
        for group in (lambda p: p[3] < sy, lambda p: p[3] >= sy):
            chosen = sorted((p for p in plans if group(p)), key=lambda p: -abs(p[3] - sy))
            for k, (i, case, end, turn_y, over) in enumerate(chosen):
                tx = sx + sign * (TRUNK_GAP + k * TRUNK_STEP)
                if over is None and actor["y"] + 8 <= end[1] <= actor["y"] + actor["h"] - 8:
                    # the use case is level with the actor: one straight line
                    routes[i] = [(sx, end[1]), end]
                    continue
                tx = trunks.free(tx, sy, turn_y, sign * TRUNK_STEP)
                if over is None:
                    routes[i] = [(sx, sy), (tx, sy), (tx, end[1]), end]
                else:
                    routes[i] = [(sx, sy), (tx, sy), (tx, over), (case["cx"], over), (case["cx"], case["y"])]
    return routes


def case_route(a, b, shapes, trunks):
    """A right-angled route from use case a to use case b."""
    skip = {a["id"], b["id"]}
    if a["x"] + a["w"] <= b["x"] or b["x"] + b["w"] <= a["x"]:
        start = side_point(a, b["cx"])
        end = side_point(b, a["cx"])
        if abs(start[1] - end[1]) < 3:
            pts = [start, (end[0], start[1])]
        else:
            # the vertical run sits near the target, shared by every line into that target
            sign = 1 if start[0] > end[0] else -1
            mid = trunks.free(end[0] + sign * 22, start[1], end[1], sign * BUS_GAP, owner=b["id"])
            if (mid - start[0]) * sign > 0:
                mid = (start[0] + end[0]) / 2
            pts = [start, (mid, start[1]), (mid, end[1]), end]
        if not any(blocked((pts[j], pts[j + 1]), shapes, skip) for j in range(len(pts) - 1)):
            return pts
    else:
        # one below the other: a straight drop through the shared columns
        lo, hi = max(a["x"], b["x"]) + 10, min(a["x"] + a["w"], b["x"] + b["w"]) - 10
        x = (lo + hi) / 2 if lo < hi else (a["cx"] + b["cx"]) / 2
        down = b["cy"] > a["cy"]
        pts = [(x, a["y"] + a["h"] if down else a["y"]), (x, b["y"] if down else b["y"] + b["h"])]
        if not blocked((pts[0], pts[1]), shapes, skip):
            return pts
    # go round: try levels below, then above, and keep the first that touches no other use case
    options = []
    for down in (True, False):
        edge_a = a["y"] + a["h"] if down else a["y"]
        edge_b = b["y"] + b["h"] if down else b["y"]
        level = (max(edge_a, edge_b) + 14) if down else (min(edge_a, edge_b) - 14)
        for _ in range(30):
            pts = [(a["cx"], edge_a), (a["cx"], level), (b["cx"], level), (b["cx"], edge_b)]
            if not any(blocked((pts[j], pts[j + 1]), shapes, skip) for j in range(3)):
                options.append((abs(level - edge_a) + abs(level - edge_b), pts))
                break
            level += 14 if down else -14
    if options:
        return min(options, key=lambda o: o[0])[1]
    return [side_point(a, b["cx"]), side_point(b, a["cx"])]


def fmt(pts):
    return " ".join(f"{x:.0f},{y:.0f}" for x, y in pts)


def route_file(path):
    lines = read(path)
    if lines[0].split("|")[1] != "usecase":
        return
    shapes = boxes(lines)
    edge_rows = [i for i, l in enumerate(lines) if l.startswith("E|")]
    edges = [lines[i].split("|") for i in edge_rows]
    actor_edges = [k for k, e in enumerate(edges)
                   if shapes[e[2]]["kind"] == "actor" or shapes[e[3]]["kind"] == "actor"]
    routes = {}
    trunks = Trunks()
    for k, pts in actor_routes([edges[k] for k in actor_edges], shapes, trunks).items():
        e = edges[actor_edges[k]]
        # the route was built from the actor; the description may name the use case first
        routes[actor_edges[k]] = pts if shapes[e[2]]["kind"] == "actor" else pts[::-1]
    for k, e in enumerate(edges):
        if k not in routes:
            routes[k] = case_route(shapes[e[2]], shapes[e[3]], shapes, trunks)
    for k, row in enumerate(edge_rows):
        f = edges[k] + [""] * (10 - len(edges[k]))
        f = f[:9] + [fmt(routes[k])]
        lines[row] = "|".join(f)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("routed", path, len(edges), "lines")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for p in sys.argv[1:]:
        route_file(p)
