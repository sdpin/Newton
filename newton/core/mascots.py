"""Mascots: eight original characters drawn as SVG on a 128x128 canvas.

The desktop mascot and the application window show the same drawings: one still
frame per mood, with movement added on top by whoever shows it. Only paths with
solid or gradient fills are used, so Qt's SVG renderer and the browser agree.
Style: volumes lit from the top left, glossy eyes and a soft contact shadow.
No Qt here.
"""

import math
import re
from collections.abc import Callable
from dataclasses import dataclass

STATES = ("idle", "blink", "hover", "listening", "thinking", "talking", "happy", "sleeping")
COLORS = {  # "default" means the colours the character was designed in
    "default": "#24b5a4", "ocean": "#4a95f0", "plum": "#9a6cf0", "coral": "#fa6a55",
    "graphite": "#9aa0b4", "sky": "#45bde6", "leaf": "#63c257", "sun": "#ffc33d",
    "rose": "#fb6f9c", "ink": "#7d80a8",
}
EYES = {"auto": "Preset", "pill": "Capsule", "round": "Round", "happy": "Smiling"}
INK = "#1d1730"
SPARK = "#ffd34d"
GROUND = 118  # where the contact shadow sits
# Squash, stretch and tilt of the whole figure in each state: (x scale, y scale, degrees).
POSES = {"thinking": (1, 1, -5), "talking": (1.02, 0.98, 0), "happy": (0.96, 1.04, 0),
         "listening": (0.98, 1.02, 0), "sleeping": (1.06, 0.9, 0)}


# --- colour and geometry -----------------------------------------------------------

def mix(a: str, b: str, amount: float) -> str:
    first = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    second = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(first, second))


def tones(base: str, deep: str) -> dict:
    """Highlight to outline for one material."""
    return {"hi": mix(base, "#ffffff", 0.48), "base": base, "lo": mix(base, deep, 0.38),
            "lower": mix(base, deep, 0.62), "edge": mix(base, deep, 0.72), "deep": deep}


def _poly(points, close=True) -> str:
    return "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in points) + (" Z" if close else "")


def _ellipse(cx, cy, rx, ry=None, degrees=0) -> str:
    ry = rx if ry is None else ry
    k = 0.5523  # cubic approximation of a quarter circle
    cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))

    def p(x, y):
        return f"{cx + x * cos - y * sin:.2f} {cy + x * sin + y * cos:.2f}"

    return (f"M{p(rx, 0)} C{p(rx, k * ry)} {p(k * rx, ry)} {p(0, ry)} "
            f"C{p(-k * rx, ry)} {p(-rx, k * ry)} {p(-rx, 0)} C{p(-rx, -k * ry)} {p(-k * rx, -ry)} {p(0, -ry)} "
            f"C{p(k * rx, -ry)} {p(rx, -k * ry)} {p(rx, 0)} Z")


def _sample(d: str, steps=30) -> list:
    """Points along a path made of M, L, C and Z."""
    tokens = re.findall(r"[MLCZ]|-?\d+\.?\d*", d)
    index, points, current, command = 0, [], (0.0, 0.0), ""

    def take():
        nonlocal index
        value = (float(tokens[index]), float(tokens[index + 1]))
        index += 2
        return value

    while index < len(tokens):
        if tokens[index] in "MLCZ":
            command = tokens[index]
            index += 1
        if command == "M":
            current = take()
            points.append(current)
        elif command == "L":
            end = take()
            points += [tuple(current[j] + (end[j] - current[j]) * t / steps for j in (0, 1))
                       for t in range(1, steps + 1)]
            current = end
        elif command == "C":
            a, b, end = take(), take(), take()
            for i in range(1, steps + 1):
                t, u = i / steps, 1 - i / steps
                points.append(tuple(u ** 3 * current[j] + 3 * u * u * t * a[j] + 3 * u * t * t * b[j]
                                    + t ** 3 * end[j] for j in (0, 1)))
            current = end
    return points


def _crescent(d: str, angle: float, span: float, inset: float, width: float) -> str:
    """A tapered sliver inside an outline: rim light and gloss without blur or clipping."""
    points = _sample(d)
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2

    def off(p):
        return (math.degrees(math.atan2(p[1] - cy, p[0] - cx)) - angle + 180) % 360 - 180

    chosen = sorted((p for p in points if abs(off(p)) <= span / 2), key=off)
    chosen = chosen[::max(1, len(chosen) // 28)]
    outer, inner = [], []
    for i, p in enumerate(chosen):
        before, after = chosen[max(0, i - 2)], chosen[min(len(chosen) - 1, i + 2)]
        tx, ty = after[0] - before[0], after[1] - before[1]
        length = math.hypot(tx, ty) or 1
        nx, ny = -ty / length, tx / length
        if nx * (cx - p[0]) + ny * (cy - p[1]) < 0:
            nx, ny = -nx, -ny
        thick = width * max(0.0, math.sin(math.pi * i / (len(chosen) - 1))) ** 0.8
        outer.append((p[0] + nx * inset, p[1] + ny * inset))
        inner.append((p[0] + nx * (inset + thick), p[1] + ny * (inset + thick)))
    return _poly(outer + inner[::-1])


class _Canvas:
    """Collects paths and gradients. The pose is baked into the coordinates."""

    def __init__(self):
        self.defs, self.paths = [], []
        self.sx = self.sy = 1
        self.dy = self.degrees = 0

    def point(self, x, y):
        x, y = 64 + (x - 64) * self.sx, 112 + (y - 112) * self.sy + self.dy
        cos, sin = math.cos(math.radians(self.degrees)), math.sin(math.radians(self.degrees))
        return 64 + (x - 64) * cos - (y - 96) * sin, 96 + (x - 64) * sin + (y - 96) * cos

    def _gradient(self, tag, attributes, stops):
        name = f"g{len(self.defs) + 1}"
        body = "".join(f'<stop offset="{s[0]}" stop-color="{s[1]}" stop-opacity="{s[2] if len(s) > 2 else 1}"/>'
                       for s in stops)
        self.defs.append(f'<{tag} id="{name}" gradientUnits="userSpaceOnUse" {attributes}>{body}</{tag}>')
        return f"url(#{name})"

    def linear(self, x1, y1, x2, y2, *stops):
        (x1, y1), (x2, y2) = self.point(x1, y1), self.point(x2, y2)
        return self._gradient("linearGradient", f'x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"', stops)

    def radial(self, cx, cy, r, *stops):
        cx, cy = self.point(cx, cy)
        return self._gradient("radialGradient",
                              f'cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fx="{cx:.1f}" fy="{cy:.1f}"', stops)

    def path(self, d, fill="none", stroke="none", width=0, opacity=1, fixed=False):
        """`fixed` paths ignore the pose: effects that float beside the character."""
        if not fixed:
            d = re.sub(r"(-?\d+\.?\d*) (-?\d+\.?\d*)",
                       lambda m: "%.2f %.2f" % self.point(float(m[1]), float(m[2])), d)
        extra = (f' stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"'
                 if stroke != "none" else "")
        alpha = f' opacity="{opacity}"' if opacity != 1 else ""
        self.paths.append(f'<path d="{d}" fill="{fill}"{extra}{alpha}/>')

    def svg(self) -> str:
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">'
                f'<defs>{"".join(self.defs)}</defs>{"".join(self.paths)}</svg>')


# --- shared parts --------------------------------------------------------------------

def _volume(a, d, t, box):
    """A body shape with its light and outline."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    a.path(d, a.radial(x0 + w * 0.34, y0 + h * 0.24, max(w, h) * 0.92,
                       (0, t["hi"]), (0.42, t["base"]), (0.76, t["lo"]), (1, t["lower"])))
    a.path(d, stroke=t["edge"], width=1.5, opacity=0.82)


def _shine(a, d, t, box, gloss=(-132, 58), spot=(0.35, 0.3)):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    for span, width, opacity in ((132, 10, 0.1), (116, 6.4, 0.14), (94, 2.8, 0.36)):
        a.path(_crescent(d, 40, span, 1.2, width), mix(t["base"], "#ffffff", 0.66), opacity=opacity)
    cx, cy = x0 + w * spot[0], y0 + h * spot[1]
    a.path(_ellipse(cx, cy, w * 0.19),
           a.radial(cx, cy, w * 0.19, (0, "#ffffff", 0.5), (0.45, "#ffffff", 0.22), (1, "#ffffff", 0)))
    if gloss:
        a.path(_crescent(d, gloss[0], gloss[1], 4.6, 3.2), "#ffffff", opacity=0.55)


def _nub(a, x, y, rx, ry, degrees, t):
    """A small round part: hand, foot, knob."""
    a.path(_ellipse(x, y, rx, ry, degrees),
           a.radial(x - rx * 0.4, y - ry * 0.5, max(rx, ry) * 2, (0, t["hi"]), (0.4, t["base"]), (1, t["lower"])),
           stroke=t["edge"], width=1.2)


def _eye(a, x, y, w, h, glow, look):
    lx, ly = look
    x, y = x + lx, y + ly
    a.path(_ellipse(x, y, w / 2, h / 2),
           a.linear(x, y - h / 2, x, y + h / 2, (0, INK), (0.55, INK), (1, mix(INK, glow, 0.55))))
    a.path(_ellipse(x, y + h * 0.26, w * 0.29, h * 0.14), mix(glow, "#ffffff", 0.35), opacity=0.55)
    a.path(_ellipse(x - w * 0.15 + lx * 0.5, y - h * 0.2 + ly * 0.4, w * 0.24, h * 0.2), "#ffffff")
    a.path(_ellipse(x + w * 0.2 + lx * 0.3, y + h * 0.17, w * 0.095), "#ffffff", opacity=0.95)


def _star(a, x, y, r):
    q = r * 0.22
    d = (f"M{x} {y - r} C{x + q} {y - q} {x + q} {y - q} {x + r} {y} C{x + q} {y + q} {x + q} {y + q} {x} {y + r} "
         f"C{x - q} {y + q} {x - q} {y + q} {x - r} {y} C{x - q} {y - q} {x - q} {y - q} {x} {y - r} Z")
    a.path(d, SPARK, stroke="#c47a0a", width=1.2, fixed=True)


# --- faces -------------------------------------------------------------------------

def _closed_eye(a, x, y, state, ink):
    if state == "happy":
        a.path(f"M{x - 6.5} {y + 3} C{x - 4} {y - 6} {x + 4} {y - 6} {x + 6.5} {y + 3}", stroke=ink, width=4)
    else:
        sag = 6 if state == "sleeping" else 3.5
        a.path(f"M{x - 6.5} {y} C{x - 4} {y + sag} {x + 4} {y + sag} {x + 6.5} {y}", stroke=ink, width=3.4)


def _mouth(a, c, state, ink):
    mx, my = c.mouth
    dark, tongue = "#4a1830", "#ff7b8e"
    kind = c.idle_mouth
    if state in ("happy", "hover"):
        deep = 11 if state == "happy" else 8
        a.path(f"M{mx - 8} {my - 2} C{mx - 3} {my} {mx + 3} {my} {mx + 8} {my - 2} "
               f"C{mx + 8} {my + deep - 4} {mx + 4} {my + deep} {mx} {my + deep} "
               f"C{mx - 4} {my + deep} {mx - 8} {my + deep - 4} {mx - 8} {my - 2} Z", dark, stroke=ink, width=1.6)
        a.path(f"M{mx - 4.5} {my + deep - 3} C{mx - 3} {my + deep - 7} {mx + 3} {my + deep - 7} {mx + 4.5} {my + deep - 3} "
               f"C{mx + 2} {my + deep - 0.4} {mx - 2} {my + deep - 0.4} {mx - 4.5} {my + deep - 3} Z", tongue)
    elif state == "talking":
        a.path(_ellipse(mx, my + 3, 5.2, 6), dark, stroke=ink, width=1.6)
        a.path(_ellipse(mx, my + 6, 3.4, 2.3), tongue)
    elif state == "thinking":
        a.path(f"M{mx - 2} {my + 2} C{mx + 1} {my + 3} {mx + 4} {my + 1} {mx + 6} {my - 1}", stroke=ink, width=2.6)
    elif state == "sleeping":
        a.path(_ellipse(mx, my + 3, 2.3, 2.7), dark, stroke=ink, width=1.3)
    elif state == "listening" or kind == "o":
        a.path(_ellipse(mx, my + 2, 3.3, 3.8), dark, stroke=ink, width=1.5)
        a.path(_ellipse(mx, my + 4, 2, 1.2), tongue)
    elif kind == "blep":
        a.path(f"M{mx} {my + 3} C{mx} {my + 10.5} {mx + 7} {my + 10} {mx + 6.5} {my + 2} Z",
               "#ff8095", stroke=ink, width=1.4)
        a.path(f"M{mx - 6} {my} C{mx - 2} {my + 4.6} {mx + 4} {my + 4.6} {mx + 7} {my}", stroke=ink, width=2.6)
    elif kind == "grin":
        a.path(f"M{mx - 6.5} {my - 1} C{mx - 2} {my + 0.6} {mx + 2} {my + 0.6} {mx + 6.5} {my - 1} "
               f"C{mx + 5.5} {my + 8} {mx - 5.5} {my + 8} {mx - 6.5} {my - 1} Z", dark, stroke=ink, width=1.5)
        a.path(f"M{mx - 3} {my + 4.6} C{mx - 1} {my + 2.8} {mx + 1} {my + 2.8} {mx + 3} {my + 4.6} "
               f"C{mx + 1} {my + 6.4} {mx - 1} {my + 6.4} {mx - 3} {my + 4.6} Z", tongue)
    elif kind == "cat":
        a.path(f"M{mx - 7} {my} C{mx - 6} {my + 4.5} {mx - 1} {my + 4.5} {mx} {my} "
               f"C{mx + 1} {my + 4.5} {mx + 6} {my + 4.5} {mx + 7} {my}", stroke=ink, width=2.3)
    else:
        a.path(f"M{mx - 5.5} {my} C{mx - 3} {my + 4.6} {mx + 3} {my + 4.6} {mx + 5.5} {my}", stroke=ink, width=2.6)


def _face(a, c, t, state, eyes):
    left, right, y = c.eyes
    w, h = c.eye_size
    if eyes == "pill":
        w, h = w * 0.74, h * 1.08
    elif eyes == "round":
        w = h = 15.5
    if state == "listening":
        w, h = w * 1.1, h * 1.1
    ink = mix(t["deep"], INK, 0.6)
    blush = 0.95 if state == "happy" else 0.72
    for x in (left - 9, right + 9):
        cy = y + h * 0.62
        a.path(_ellipse(x, cy, 8), a.radial(x, cy, 8, (0, c.blush, blush), (0.55, c.blush, blush * 0.6), (1, c.blush, 0)))
    smiling = eyes == "happy" and state not in ("sleeping", "blink")
    for x in (left, right):
        if state in ("happy", "sleeping", "blink") or smiling:
            _closed_eye(a, x, y, "happy" if smiling else state, ink)
        else:
            _eye(a, x, y, w, h, t["base"], (2, -2.6) if state == "thinking" else (0, 0))
    if c.brows and state in ("idle", "blink", "thinking", "talking", "listening"):
        for side, x in ((-1, left), (1, right)):
            up = 3 if side == 1 and state == "thinking" else 0
            a.path(f"M{x - 4} {y - 13 - up} C{x - 1.5} {y - 15.5 - up} {x + 1.5} {y - 15.5 - up} {x + 4} {y - 13 - up}",
                   stroke=ink, width=2.2, opacity=0.75)
    _mouth(a, c, state, ink)


def _screen_face(a, c, t, state, eyes):
    """The robot's face is drawn in light on its visor."""
    cy, cyan = 66, "#6ff7ea"
    rx, ry = {"pill": (4.6, 8.6), "round": (7.4, 7.4)}.get(eyes, (6.4, 8))
    if state == "listening":
        rx, ry = rx * 1.12, ry * 1.12
    for x in (50, 78):
        if state == "happy" or (eyes == "happy" and state not in ("sleeping", "blink")):
            a.path(f"M{x - 7} {cy + 3} C{x - 4} {cy - 7} {x + 4} {cy - 7} {x + 7} {cy + 3}", stroke=cyan, width=4.4)
        elif state in ("sleeping", "blink"):
            a.path(f"M{x - 6} {cy + 2} L{x + 6} {cy + 2}", stroke=cyan, width=3.2, opacity=0.75)
        else:
            lx, ly = (2.5, -3) if state == "thinking" else (0, 0)
            a.path(_ellipse(x + lx, cy + ly, 11), a.radial(x + lx, cy + ly, 11, (0, cyan, 0.5), (1, cyan, 0)))
            a.path(_ellipse(x + lx, cy + ly, rx, ry),
                   a.linear(x, cy - 8, x, cy + 8, (0, "#d8fffb"), (1, "#2fd4e8")))
            a.path(_ellipse(x + lx - 2, cy + ly - 3.4, 2.3, 2.6), "#ffffff")
    for x in (40, 88):
        a.path(_ellipse(x, 80, 4.6, 2.6), "#ff6f9d", opacity=0.75)
    if state in ("happy", "hover"):
        a.path("M56 77 L72 77 C71 85 68 87 64 87 C60 87 57 85 56 77 Z", cyan)
    elif state == "talking":
        a.path(_ellipse(64, 81, 5, 4.6), cyan)
    elif state == "listening":
        a.path(_ellipse(64, 81, 3, 3.4), cyan)
    elif state == "thinking":
        a.path("M62 82 L71 80", stroke=cyan, width=2.8)
    elif state == "sleeping":
        a.path(_ellipse(64, 81, 2.4), cyan, opacity=0.7)
    else:
        a.path("M58 79 C60 84 68 84 70 79", stroke=cyan, width=2.8)


# --- characters ----------------------------------------------------------------------
# Each takes the canvas, its character, the body tones, the state and whether it was recoloured.

def _newton(a, c, t, state, recoloured):
    d = ("M46 27 L74 27 C78 27 80 28 83 31 L100 48 C103 51 104 53 104 57 L106 84 C107 102 92 110 64 110 "
         "C36 110 21 102 22 84 L24 52 C25 36 32 27 46 27 Z")
    box = (22, 27, 106, 110)
    _volume(a, d, t, box)
    _shine(a, d, t, box)
    a.path("M72 30 L72 46 C72 56 77 60 86 60 L103 60 L103 56 L88 56 C79 56 75 52 75 43 Z", t["deep"], opacity=0.28)
    a.path("M75 27.5 L75 43 C75 52 79 56 88 56 L103 56 C103 53 102 50 100 48 L83 31 C80 28.5 78 27.5 75 27.5 Z",
           a.linear(77, 55, 98, 32, (0, "#fff0b3"), (0.45, "#ffc94a"), (1, "#f09a1a")), stroke="#c9780c", width=1.2)
    a.path("M78 33 L78 43 C78 49 81 52.5 86 53", stroke="#ffffff", width=2, opacity=0.75)
    if state in ("idle", "blink", "talking"):
        _star(a, *a.point(112, 30), 7)


def _blob(a, c, t, state, recoloured):
    d = ("M62 33 C68 33 68 23 80 24 C85 25 84 31 79 31 C76 31 75 33 77 36 C95 43 105 62 106 82 "
         "C108 102 92 110 64 110 C36 110 20 102 22 82 C24 54 40 34 62 33 Z")
    box = (22, 31, 107, 110)
    _volume(a, d, t, box)
    a.path(_ellipse(70, 93, 17), a.radial(70, 95, 17, (0, "#ffc9a8", 0.6), (0.55, "#ffc9a8", 0.25), (1, "#ffc9a8", 0)))
    for x, y, r in ((86, 92, 2.8), (81, 100, 1.5), (92, 83, 1.2)):
        a.path(_ellipse(x, y, r), "#ffffff", opacity=0.3)
    _shine(a, d, t, box, gloss=(-134, 60), spot=(0.37, 0.36))


def _apple(a, c, t, state, recoloured):
    d = ("M64 44 C72 34 100 34 105 59 C110 85 94 110 78 110 C72 110 69 107 64 107 C59 107 56 110 50 110 "
         "C34 110 18 85 23 59 C28 34 56 34 64 44 Z")
    box = (23, 36, 105, 110)
    _volume(a, d, t, box)
    a.path(_ellipse(64, 44, 13, 4.5), t["deep"], opacity=0.22)
    _shine(a, d, t, box, gloss=(-138, 52))
    a.path("M61 46 C60 34 63 26 70 20 C73 18 77 22 74 25 C69 30 67 36 68 46 C66 48 63 48 61 46 Z",
           a.linear(60, 22, 74, 44, (0, "#b98455"), (1, "#6a4127")), stroke="#553220", width=1)
    leaf = tones("#62c45a", "#14523a")
    a.path("M70 33 C74 19 88 13 104 19 C99 34 84 42 70 33 Z",
           a.linear(78, 16, 92, 38, (0, "#b4ee7e"), (0.5, leaf["base"]), (1, leaf["lo"])),
           stroke=leaf["edge"], width=1.2)
    a.path("M73 32 C81 29 89 25 98 22", stroke="#e4ffc2", width=1.6, opacity=0.8)


def _cat(a, c, t, state, recoloured):
    patch = tones(mix(t["base"], "#14082e", 0.22), t["deep"]) if recoloured else tones("#f0a45c", "#8a3f22")
    a.path("M96 108 C116 110 126 96 121 82 C119 74 108 75 110 83 C114 94 108 100 94 97 Z",
           a.radial(108, 82, 36, (0, patch["hi"]), (0.45, patch["base"]), (1, patch["lo"])),
           stroke=patch["edge"], width=1.2)
    d = ("M26 60 C25 48 26 35 30 26 C32 21 37 21 41 24 L54 36 C61 34 67 34 74 36 L87 24 C91 21 96 21 98 26 "
         "C102 35 103 48 102 60 C106 68 108 77 108 86 C108 104 90 110 64 110 C38 110 20 104 20 86 "
         "C20 77 22 68 26 60 Z")
    box = (20, 24, 108, 110)
    _volume(a, d, t, box)
    a.path("M74 36 L87 24 C91 21 96 21 98 26 C101 33 102.5 42 102.3 53 C90 57 77 50 74 36 Z",
           a.linear(80, 26, 100, 54, (0, patch["hi"]), (0.5, patch["base"]), (1, patch["lo"])))
    for ear, x1, x2 in (("M33 29 C35 28 37 28 39 30 L48 39 C42 41 36 45 32 50 C31 43 31 35 33 29 Z", 35, 42),
                        ("M95 29 C93 28 91 28 89 30 L80 39 C86 41 92 45 96 50 C97 43 97 35 95 29 Z", 93, 86)):
        a.path(ear, a.linear(x1, 28, x2, 48, (0, "#ff8fa3"), (1, "#ffc2c4")))
    _shine(a, d, t, box, gloss=None)
    a.path(_ellipse(36, 56, 3.2, 6.5, 35), "#ffffff", opacity=0.85)
    for y1, y2 in ((81, 83), (90, 88)):
        a.path(f"M22 {y1} L33 {y2}", stroke=t["edge"], width=1.6, opacity=0.8)
        a.path(f"M106 {y1} L95 {y2}", stroke=t["edge"], width=1.6, opacity=0.8)


def _ghost(a, c, t, state, recoloured):
    d = ("M64 20 C42 20 28 39 28 64 C28 78 27 87 21 96 C18 101 23 104 28 102 C33 100 37 101 39 105 "
         "C43 111 51 111 55 105 C58 101 63 101 67 105 C72 112 80 111 84 104 C87 99 93 101 98 104 "
         "C104 107 109 103 105 97 C101 90 100 80 100 64 C100 39 86 20 64 20 Z")
    box = (26, 20, 102, 108)
    _volume(a, d, t, box)
    _shine(a, d, t, box, gloss=(-134, 68))


def _robot(a, c, t, state, recoloured):
    a.path("M62 40 L62 24 L66 24 L66 40 Z", a.linear(62, 0, 66, 0, (0, "#d8e4ff"), (1, "#6f7fb0")))
    a.path(_ellipse(64, 20, 14), a.radial(64, 20, 14, (0, "#ffd36b", 0.65), (1, "#ffd36b", 0)))
    _nub(a, 64, 20, 7.5, 7.5, 0, tones("#ffb53d", "#8a3d10"))
    a.path(_ellipse(61.5, 17.5, 2.2), "#ffffff", opacity=0.9)
    ears = tones(mix(t["base"], t["deep"], 0.3), t["deep"]) if recoloured else tones("#6c8df5", "#1d2a75")
    for x in (21, 107):
        _nub(a, x, 73, 7, 12, 0, ears)
    d = ("M46 36 L82 36 C98 36 106 47 106 62 L106 86 C106 102 96 110 80 110 L48 110 C32 110 22 102 22 86 "
         "L22 62 C22 47 30 36 46 36 Z")
    box = (22, 36, 106, 110)
    _volume(a, d, t, box)
    _shine(a, d, t, box, gloss=(-132, 48))
    a.path("M45 49 L83 49 C93 49 98 55 98 64 L98 76 C98 86 92 91 82 91 L46 91 C36 91 30 86 30 76 L30 64 "
           "C30 55 35 49 45 49 Z",
           a.linear(64, 49, 64, 91, (0, "#121535"), (1, "#2c3472")), stroke="#8ea2e8", width=2)
    a.path("M36 62 C36 56 40 54 47 54 L60 54 C49 57 41 62 36 70 Z", "#ffffff", opacity=0.17)
    a.path(_ellipse(64, 100, 5.5, 3), "#5ff2df", opacity=0.95)
    a.path(_ellipse(64, 99.2, 2.6, 1.1), "#ffffff", opacity=0.8)


def _ring(a, front):
    tilt, cx, cy = math.radians(-13), 64, 87

    def points(rx, ry):
        out = []
        for i in range(49):
            q = math.pi * ((0 if front else 1) + i / 48)
            x, y = rx * math.cos(q), ry * math.sin(q)
            out.append((cx + x * math.cos(tilt) - y * math.sin(tilt), cy + x * math.sin(tilt) + y * math.cos(tilt)))
        return out

    d = _poly(points(58, 17) + points(45, 9.5)[::-1])
    a.path(d, a.linear(10, 100, 118, 72, (0, "#ffe38a"), (0.4, "#ffc247"), (0.75, "#ff9a56"), (1, "#f2689a")),
           stroke="#b5631c", width=1)
    a.path(_poly(points(54, 14.6), False), stroke="#fff6cf", width=1.6, opacity=0.85 if front else 0.4)
    if not front:
        a.path(d, "#6a3db8", opacity=0.2)


def _planet(a, c, t, state, recoloured):
    _ring(a, False)
    d = _ellipse(64, 66, 39)
    box = (25, 27, 103, 105)
    _volume(a, d, t, box)
    a.path("M29 49 C45 57 81 55 98 47 C99 49 100 51 101 53 C83 63 46 65 27 55 C27.5 53 28 51 29 49 Z",
           "#ffb6e4", opacity=0.34)
    a.path("M46 31 C58 37 75 37 86 32 C88 33 90 35 92 37 C78 45 54 45 39 36 C41 34 43 32 46 31 Z",
           "#ffd9f2", opacity=0.28)
    _shine(a, d, t, box, gloss=(-134, 60))


def _planet_front(a, state):
    _ring(a, True)
    if state in ("idle", "blink", "talking"):
        _nub(a, 112, 36, 6, 6, 0, tones("#ffd66b", "#a2541b"))


def _sprout(a, c, t, state, recoloured):
    green = tones("#5cc95f", "#0f5340")
    droop = {"sleeping": 10, "happy": -4, "listening": -3}.get(state, 0)
    a.path("M61 48 C61 40 60 34 62 28 L68 28 C66 34 67 40 68 48 Z", green["lo"], stroke=green["edge"], width=1)
    for side in (-1, 1):
        x = [64 + side * v for v in (0, 4, 6, 8, 13, 14, 22, 24, 25, 32, 33, 39)]
        x0, x4, x6, x8, x13, x14, x22, x24, x25, x32, x33, x39 = x
        a.path(f"M{x0} 31 C{x6} {13 + droop * 0.6} {x25} {10 + droop} {x39} {17 + droop * 1.6} "
               f"C{x33} {33 + droop} {x14} {40 + droop * 0.3} {x0} 31 Z",
               a.linear(x8, 14 + droop, x24, 38 + droop, (0, "#c2f57c"), (0.45, green["base"]), (1, green["lo"])),
               stroke=green["edge"], width=1.2)
        a.path(f"M{x4} 30 C{x13} {27 + droop * 0.4} {x22} {22 + droop} {x32} {19 + droop * 1.4}",
               stroke="#eaffc4", width=1.6, opacity=0.75)
    d = ("M64 43 C76 43 86 50 94 59 C102 69 107 78 107 88 C107 104 88 110 64 110 C40 110 21 104 21 88 "
         "C21 78 26 69 34 59 C42 50 52 43 64 43 Z")
    box = (21, 43, 107, 110)
    _volume(a, d, t, box)
    _shine(a, d, t, box, spot=(0.42, 0.34))


@dataclass(frozen=True)
class Character:
    name: str
    about: str
    draw: Callable
    base: str
    deep: str
    eyes: tuple = (48, 80, 72)        # left x, right x, y
    eye_size: tuple = (14, 17.5)
    mouth: tuple = (64, 82)
    hands: tuple = (23, 105, 88)      # left x, right x, y
    feet: tuple | None = (48, 80, 109)
    limbs: tuple | None = None        # own base and deep colour for hands and feet
    lift: int = 0                     # negative for characters that float
    blush: str = "#ff5f7e"
    idle_mouth: str = "smile"
    brows: bool = False
    face: Callable = _face
    front: Callable | None = None     # drawn over the face


PRESETS = {
    "classic": Character("Newton", "The page pebble with a folded corner", _newton, "#24b5a4", "#0a3563", brows=True),
    "blob": Character("Blob", "One soft shape that squashes with its mood", _blob, "#fb6f9c", "#6e1670",
                      eyes=(49, 79, 71), feet=None, lift=4, blush="#ff2f6e"),
    "apple": Character("Apple", "The one that fell on Newton", _apple, "#fa5a4f", "#74103f",
                       eyes=(49, 79, 73), mouth=(64, 83), hands=(24, 104, 86), blush="#ffa0a8", idle_mouth="blep"),
    "cat": Character("Mochi", "A round cat with good posture", _cat, "#ffecd2", "#9a5446",
                     eyes=(46, 82, 70), mouth=(64, 81), hands=(24, 104, 92), idle_mouth="cat"),
    "ghost": Character("Wisp", "A friendly ghost who haunts your revision", _ghost, "#dfe6ff", "#4c49b0",
                       eyes=(51, 77, 60), eye_size=(13.5, 18), mouth=(64, 72), hands=(27, 101, 76), feet=None,
                       lift=-5, idle_mouth="o"),
    "robot": Character("Bit", "A small robot with a visor", _robot, "#cfdcff", "#33399a", mouth=(64, 80),
                       hands=(23, 105, 96), feet=(47, 81, 110), limbs=("#8fa9ff", "#27307f"), face=_screen_face),
    "planet": Character("Orbit", "A little planet, held together by gravity", _planet, "#9a6cf0", "#2b1170",
                        eyes=(50, 78, 62), eye_size=(13, 16.5), mouth=(64, 73), hands=(26, 102, 72), feet=None,
                        lift=-4, front=_planet_front),
    "sprout": Character("Sprout", "Grows a little every study day", _sprout, "#ffc33d", "#9c3d17",
                        eyes=(48, 80, 75), mouth=(64, 85), hands=(23, 105, 90), blush="#ff5a4d", idle_mouth="grin"),
}


# --- drawing -------------------------------------------------------------------------

def base_color(preset: str, color: str) -> str:
    """The body colour a choice results in."""
    if color != "default" and color in COLORS:
        return COLORS[color]
    return PRESETS.get(preset, PRESETS["classic"]).base


def _shadow(a, c, t, state):
    size = 0.8 if state == "happy" else 1.1 if state == "sleeping" else 1
    if c.lift < 0:
        size *= 0.82
    ink = mix(t["deep"], "#000000", 0.6)
    for i in range(16):  # stacked faint ellipses make a soft edge without a blur
        f = 1 - i * 0.049
        a.path(_ellipse(64, GROUND, 41 * size * f, 7.6 * size * f), ink, opacity=0.028)


def _hands(a, c, t, state):
    left, right, y = c.hands
    l_pose, r_pose = (left + 2, y, 26), (right - 2, y, -26)
    if state == "happy":
        l_pose, r_pose = (left - 1, y - 20, -42), (right + 1, y - 20, 42)
    elif state == "hover":
        r_pose = (right + 1, y - 20, 42)
    elif state == "talking":
        r_pose = (right + 1, y - 13, 52)
    elif state == "listening":
        r_pose = (right - 1, y - 10, 58)
    elif state == "thinking":
        r_pose = (c.mouth[0] + 17, c.mouth[1] + 14, 55)
    elif state == "sleeping":
        l_pose, r_pose = (left + 5, y + 10, 62), (right - 5, y + 10, -62)
    for x, hy, degrees in (l_pose, r_pose):
        _nub(a, x, hy, 5.8, 8.2, degrees, t)


def _effects(a, t, state):
    """Things that float beside the character, so a still frame reads at a glance."""
    if state == "happy":
        for x, y, r in ((14, 36, 9), (115, 28, 7), (113, 50, 4)):
            _star(a, x, y, r)
    elif state == "thinking":
        for x, y, r in ((103, 34, 3), (110, 24, 4.4), (117, 11, 6.2)):
            a.path(_ellipse(x, y, r), "#ffffff", stroke=t["lower"], width=1.6, fixed=True)
    elif state == "sleeping":
        colour = mix(t["deep"], INK, 0.15)
        for x, y, s in ((98, 34, 7), (108, 17, 10)):
            d = f"M{x} {y} L{x + s} {y} L{x} {y + s} L{x + s} {y + s}"
            a.path(d, stroke="#ffffff", width=5.4, fixed=True)
            a.path(d, stroke=colour, width=2.7, fixed=True)


def svg(preset: str = "classic", color: str = "default", eyes: str = "auto", state: str = "idle",
        ground: bool = True) -> str:
    """One frame. Unknown names fall back to the defaults; `ground` adds the shadow."""
    preset = preset if preset in PRESETS else "classic"
    state = state if state in STATES else "idle"
    eyes = eyes if eyes in EYES else "auto"
    c = PRESETS[preset]
    recoloured = color != "default" and color in COLORS
    base = base_color(preset, color)
    t = tones(base, mix(base, "#14082e", 0.62) if recoloured else c.deep)
    limbs = tones(*c.limbs) if c.limbs and not recoloured else t

    a = _Canvas()
    if ground:
        _shadow(a, c, t, state)
    a.sx, a.sy, a.degrees = POSES.get(state, (1, 1, 0))
    jump = -6 if state == "happy" else 0
    a.dy = jump + (c.lift * 0.3 if state == "sleeping" else c.lift)
    if c.feet:
        left, right, y = c.feet
        for x, tilt in ((left, 8), (right, -8)):
            happy = state == "happy"
            _nub(a, x, y + (1 if happy else 0), 10, 6.4, tilt if happy else 0, limbs)
    c.draw(a, c, t, state, recoloured)
    c.face(a, c, t, state, eyes)
    if c.front:
        c.front(a, state)
    _hands(a, c, limbs, state)
    a.sx = a.sy = 1
    a.degrees = a.dy = 0
    _effects(a, t, state)
    return a.svg()


def shadow(preset: str = "classic", color: str = "default") -> str:
    """The contact shadow alone, so it can stay on the ground while the figure hops."""
    preset = preset if preset in PRESETS else "classic"
    base = base_color(preset, color)
    a = _Canvas()
    _shadow(a, PRESETS[preset], tones(base, mix(base, "#14082e", 0.62)), "idle")
    return a.svg()


def frames(preset: str = "classic", color: str = "default", eyes: str = "auto") -> dict:
    """Every frame the desktop mascot needs, plus its shadow."""
    out = {state: svg(preset, color, eyes, state, ground=False) for state in STATES}
    out["shadow"] = shadow(preset, color)
    return out
