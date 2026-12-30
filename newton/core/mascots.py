"""Mascot presets: original characters described as SVG path data on a 128x128 canvas.

One description feeds both the desktop mascot (QML) and the app window (SVG), so
they always match. A look is shape x colour x eyes; no Qt here.
"""

import math

COLORS = {
    "default": "#1f8a7e", "ocean": "#2f6db5", "plum": "#7a4f8f", "coral": "#b9503a",
    "graphite": "#55554f", "sky": "#2a86ad", "leaf": "#4b8a3f", "sun": "#b97d10",
    "rose": "#b4486c", "ink": "#232327",
}
ROLES = {"spark": "#f2b134", "ink": "#fff9ee", "dark": "#1b1d1c", "brown": "#6b4a2f",
         "leaf": "#5aa845", "pink": "#f29ca6", "glow": "#7fe7da"}
EYES = {"auto": "Preset", "pill": "Capsule", "round": "Round", "happy": "Smiling"}


def _part(d, fill=None, stroke=None, width=0.0, wiggle=None):
    return {"d": d, "fill": fill, "stroke": stroke, "width": width, "wiggle": wiggle}


def _ring(start: float, end: float) -> str:
    """Part of a tilted ellipse around the planet (angles in half turns)."""
    tilt = math.radians(-14)
    points = []
    for i in range(33):
        t = math.pi * (start + (end - start) * i / 32)
        x, y = 52 * math.cos(t), 14 * math.sin(t)
        points.append((64 + x * math.cos(tilt) - y * math.sin(tilt),
                       79 + x * math.sin(tilt) + y * math.cos(tilt)))
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def _preset(name, about, color, body, *, eyes, mouth=None, behind=(), front=(),
            size=(8, 14), style="pill", eye_color="ink", dot=False, morph=False,
            smile=None):
    return {"name": name, "about": about, "color": color, "body": body,
            "behind": list(behind), "front": list(front), "eyes": eyes, "size": size,
            "style": style, "eye_color": eye_color, "mouth": mouth, "smile": smile,
            "dot": dot, "morph": morph}


PRESETS = {
    "classic": _preset(
        "Newton", "The page pebble with a folded corner", "default",
        "M47 30 H74 L98 54 C101 66 104 77 104 89 C104 104 89 111 64 111 C39 111 24 104 24 89 "
        "C24 72 27 55 30 45 C33 35 38 30 47 30 Z",
        front=[_part("M74 30 L98 54 H81 C77 54 74 51 74 47 Z", fill="spark", wiggle=[74, 54])],
        eyes=[[49, 69.5], [75, 69.5]], size=(8, 15), mouth=[62, 88], dot=True),
    "blob": _preset(
        "Blob", "One soft shape that changes with its mood", "rose",
        "M27 74 C27 53.6 43.6 37 64 37 C84.4 37 101 53.6 101 74 C101 94.4 84.4 111 64 111 "
        "C43.6 111 27 94.4 27 74 Z",
        eyes=[[52, 70], [76, 70]], size=(9, 21), morph=True),
    "apple": _preset(
        "Apple", "The one that fell on Newton", "coral",
        "M64 46 C72 36 99 35 104 60 C109 86 93 111 77 111 C72 111 69 108 64 108 "
        "C59 108 56 111 51 111 C35 111 19 86 24 60 C29 35 56 36 64 46 Z",
        front=[
            _part("M61.5 46 C61 37 64 29 70 23 L74.5 26.5 C70 31 67.5 37 67.5 46 Z", fill="brown"),
            _part("M70 32 C76 19 90 17 98 21 C93 34 80 39 70 32 Z", fill="leaf", wiggle=[70, 32]),
            _part("M35 63 C36 55 41 50 48 48", stroke="ink", width=3),
        ],
        eyes=[[52, 73], [76, 73]], mouth=[64, 89]),
    "cat": _preset(
        "Mochi", "A round cat with good posture", "graphite",
        "M28 56 L31 28 C32 23 36 22 40 25 L52 37 C60 34 68 34 76 37 L88 25 C92 22 96 23 97 28 "
        "L100 56 C104 66 105 77 104 88 C102 104 86 111 64 111 C42 111 26 104 24 88 "
        "C23 77 24 66 28 56 Z",
        front=[
            _part("M35 32 L46 41 L34 49 Z", fill="pink"),
            _part("M93 32 L82 41 L94 49 Z", fill="pink"),
            _part("M19 79 L37 82 M19 92 L37 89 M109 79 L91 82 M109 92 L91 89", stroke="ink", width=2),
        ],
        eyes=[[50, 69], [78, 69]], size=(9, 13), mouth=[64, 84],
        smile="M57 84 Q60.5 89 64 84 Q67.5 89 71 84"),
    "ghost": _preset(
        "Wisp", "A friendly ghost who haunts your revision", "sky",
        "M64 22 C42 22 28 40 28 64 L28 106 C28 111 33 113 36 109 C39 104 44 104 47 109 "
        "C50 113 56 113 59 109 C62 104 66 104 69 109 C72 113 78 113 81 109 C84 104 89 104 92 109 "
        "C95 113 100 111 100 106 L100 64 C100 40 86 22 64 22 Z",
        front=[
            _part("M37 76 C37 73.8 39.7 72 43 72 C46.3 72 49 73.8 49 76 C49 78.2 46.3 80 43 80 "
                  "C39.7 80 37 78.2 37 76 Z", fill="pink"),
            _part("M79 76 C79 73.8 81.7 72 85 72 C88.3 72 91 73.8 91 76 C91 78.2 88.3 80 85 80 "
                  "C81.7 80 79 78.2 79 76 Z", fill="pink"),
        ],
        eyes=[[53, 58], [75, 58]], size=(9, 17), mouth=[64, 81]),
    "robot": _preset(
        "Bit", "A small robot with a visor", "ocean",
        "M42 40 H86 C97 40 104 47 104 58 V94 C104 105 97 111 86 111 H42 C31 111 24 105 24 94 "
        "V58 C24 47 31 40 42 40 Z",
        behind=[
            _part("M62 22 H66 V42 H62 Z", fill="body"),
            _part("M58 20 C58 16.7 60.7 14 64 14 C67.3 14 70 16.7 70 20 C70 23.3 67.3 26 64 26 "
                  "C60.7 26 58 23.3 58 20 Z", fill="spark", wiggle=[64, 40]),
            _part("M18 66 H26 V88 H18 Z M102 66 H110 V88 H102 Z", fill="body"),
        ],
        front=[_part("M38 53 H90 C94.4 53 98 56.6 98 61 V74 C98 78.4 94.4 82 90 82 H38 "
                     "C33.6 82 30 78.4 30 74 V61 C30 56.6 33.6 53 38 53 Z", fill="dark")],
        eyes=[[50, 67.5], [78, 67.5]], size=(11, 11), style="square", eye_color="glow",
        mouth=[64, 95], smile="M55 95 H73"),
    "planet": _preset(
        "Orbit", "A little planet, held together by gravity", "plum",
        "M29 72 C29 52.7 44.7 37 64 37 C83.3 37 99 52.7 99 72 C99 91.3 83.3 107 64 107 "
        "C44.7 107 29 91.3 29 72 Z",
        behind=[_part(_ring(1, 2), stroke="spark", width=5)],
        front=[_part(_ring(0, 1), stroke="spark", width=5)],
        eyes=[[52, 62], [76, 62]], mouth=[64, 76]),
    "sprout": _preset(
        "Sprout", "Grows a little every study day", "sun",
        "M64 46 C90 46 104 66 104 85 C104 102 88 111 64 111 C40 111 24 102 24 85 "
        "C24 66 38 46 64 46 Z",
        behind=[
            _part("M62 49 C62 41 62 35 63 29 L67 29 C66 36 66 41 66 49 Z", fill="leaf"),
            _part("M64 31 C58 17 42 15 34 20 C40 35 55 39 64 31 Z", fill="leaf", wiggle=[64, 31]),
            _part("M66 31 C72 17 88 15 96 20 C90 35 75 39 66 31 Z", fill="leaf", wiggle=[66, 31]),
        ],
        eyes=[[52, 74], [76, 74]], size=(9, 12), mouth=[64, 90]),
}


def look(preset: str = "classic", color: str = "default", eyes: str = "auto") -> dict:
    """Everything needed to draw one mascot. Unknown names fall back to the defaults."""
    preset = preset if preset in PRESETS else "classic"
    data = PRESETS[preset]
    body = COLORS.get(color, COLORS[data["color"]])
    paint = {**ROLES, "body": body, None: "transparent"}

    def resolve(parts):
        return [{**p, "fill": paint[p["fill"]], "stroke": paint[p["stroke"]]} for p in parts]

    style = eyes if eyes in EYES and eyes != "auto" else data["style"]
    width, height = data["size"]
    mouth_x, mouth_y = data["mouth"] or (64, 90)
    return {
        "id": preset,
        "body": data["body"],
        "bodyColor": body,
        "behind": resolve(data["behind"]),
        "front": resolve(data["front"]),
        "eyes": {
            "style": style, "color": ROLES[data["eye_color"]], "centers": data["eyes"],
            "w": width, "h": width if style in ("round", "square") else height,
            "arcs": [f"M{x - 6} {y + 3} Q{x} {y - 7} {x + 6} {y + 3}" for x, y in data["eyes"]],
        },
        "mouth": {
            "shown": data["mouth"] is not None, "x": mouth_x, "y": mouth_y, "color": ROLES["ink"],
            "smile": data["smile"] or
                     f"M{mouth_x - 6} {mouth_y - 1} Q{mouth_x} {mouth_y + 3} {mouth_x + 6} {mouth_y - 1}",
            "open": f"M{mouth_x - 9} {mouth_y - 3} H{mouth_x + 9} C{mouth_x + 9} {mouth_y + 3} "
                    f"{mouth_x + 5} {mouth_y + 8} {mouth_x} {mouth_y + 8} C{mouth_x - 5} {mouth_y + 8} "
                    f"{mouth_x - 9} {mouth_y + 3} {mouth_x - 9} {mouth_y - 3} Z",
        },
        "dot": data["dot"],
        "morph": data["morph"],
        "spark": ROLES["spark"],
    }


def svg(value: dict) -> str:
    """A still, idle picture of a look."""
    def path(d, fill="none", stroke="none", width=0):
        fill = "none" if fill == "transparent" else fill
        stroke = "none" if stroke == "transparent" else stroke
        return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" '
                'stroke-linecap="round" stroke-linejoin="round"/>')

    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">',
           '<rect x="30" y="113" width="68" height="10" rx="5" fill="#000" opacity="0.18"/>']
    out += [path(p["d"], p["fill"], p["stroke"], p["width"]) for p in value["behind"]]
    out.append(path(value["body"], value["bodyColor"]))
    out += [path(p["d"], p["fill"], p["stroke"], p["width"]) for p in value["front"]]
    eyes = value["eyes"]
    if eyes["style"] == "happy":
        out += [path(d, stroke=eyes["color"], width=4) for d in eyes["arcs"]]
    else:
        radius = 3 if eyes["style"] == "square" else eyes["w"] / 2
        out += [f'<rect x="{x - eyes["w"] / 2}" y="{y - eyes["h"] / 2}" width="{eyes["w"]}" '
                f'height="{eyes["h"]}" rx="{radius}" fill="{eyes["color"]}"/>'
                for x, y in eyes["centers"]]
    if value["mouth"]["shown"]:
        out.append(path(value["mouth"]["smile"], stroke=value["mouth"]["color"], width=3))
    if value["dot"]:
        out.append(f'<circle cx="110" cy="24" r="7" fill="{value["spark"]}" '
                   f'stroke="{value["bodyColor"]}" stroke-width="3"/>')
    out.append("</svg>")
    return "".join(out)
