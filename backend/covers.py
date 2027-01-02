"""Pictures of the demo library, drawn by code: record covers, artists and podcasts. The same name always gives the same picture."""
import base64
import math
import zlib

import numpy as np

SIZE = 400


def circle(x, y, r, fill):
    return f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="{fill}"/>'


def ring(x, y, r, stroke, width):
    return f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="none" stroke="{stroke}" stroke-width="{width}"/>'


def box(x, y, w, h, fill, r=0):
    return f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" rx="{r}" fill="{fill}"/>'


def shape(path, fill):
    return f'<path d="{path}" fill="{fill}"/>'


def line(path, stroke, width):
    return f'<path d="{path}" fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round"/>'


def paper_boat(_):
    rain = "".join(line(f"M{x} {y}l-22 58", "#8fb3c7", 5) for x, y in ((70, 40), (150, 84), (232, 30), (318, 76), (384, 22), (40, 150), (356, 168)))
    return (box(0, 0, 400, 400, "#3f7391") + rain + shape("M0 286q50-26 100 0t100 0t100 0t100 0v114H0z", "#2b5570")
            + shape("M200 112l78 138H122z", "#f7efe2") + shape("M200 112l78 138H200z", "#dccbb0")
            + shape("M66 236l68 74h132l68-74-134 26z", "#fffaf0") + shape("M200 262l134-26-68 74h-66z", "#e8d9bf")
            + shape("M0 322q50-22 100 0t100 0t100 0t100 0v78H0z", "#1f4259"))


def night_bus(bits):
    windows = "".join(box(28 + i * 72, 150, 56, 78, color, 8) for i, color in enumerate(("#ffc247", "#ff5d8f", "#ffc247", "#7a5cff", "#ff5d8f")))
    heights = bits.randint(16, 104, 20)
    sound = "".join(box(14 + i * 19, 126 - h, 11, h, "#6a4be0", 5) for i, h in enumerate(heights))
    return (box(0, 0, 400, 400, "#1d1046") + sound + box(0, 136, 400, 144, "#33208a") + windows + box(0, 244, 400, 8, "#ff5d8f")
            + box(0, 280, 400, 120, "#120a2e") + circle(88, 284, 32, "#0b061d") + circle(88, 284, 14, "#8f7bff") + circle(312, 284, 32, "#0b061d")
            + circle(312, 284, 14, "#8f7bff") + "".join(box(24 + i * 128, 350, 70, 7, "#ffc247", 3) for i in range(3)))


def orchard(_):
    blocks = ((0, 0, "#c2573a"), (1, 0, "#e9dcc6"), (2, 0, "#7c2f3e"), (0, 1, "#e9dcc6"), (1, 1, "#7c2f3e"), (2, 1, "#c2573a"), (0, 2, "#7c2f3e"), (1, 2, "#c2573a"), (2, 2, "#e9dcc6"))
    fruit = {"#c2573a": ("#f4bd4b", "#f9dc96"), "#e9dcc6": ("#7c2f3e", "#a8465a"), "#7c2f3e": ("#f08a5d", "#f7b795")}
    side = 400 / 3
    return "".join(box(x * side, y * side, side + 1, side + 1, color) + circle((x + .5) * side, (y + .56) * side, 40, fruit[color][0])
                   + shape(f"M{(x + .5) * side:.0f} {(y + .56) * side - 40:.0f}a40 40 0 0 1 0 80z", fruit[color][1])
                   + line(f"M{(x + .5) * side:.0f} {(y + .56) * side - 38:.0f}q2-16 16-22", "#2b1a1d", 6) for x, y, color in blocks)


def satellites(_):
    orbits = "".join(f'<ellipse cx="200" cy="214" rx="{r}" ry="{r * .36:.0f}" fill="none" stroke="#7fd0d6" stroke-width="3" transform="rotate(-24 200 214)"/>' for r in (128, 168, 210))
    stars = "".join(circle(x, y, r, "#d8f3f1") for x, y, r in ((52, 60, 4), (118, 30, 3), (330, 52, 5), (366, 128, 3), (40, 330, 3), (300, 356, 4), (212, 44, 3)))
    return (box(0, 0, 400, 400, "#0c3b46") + stars + circle(200, 214, 84, "#f2a65a") + shape("M200 130a84 84 0 0 1 0 168a108 108 0 0 0 0-168z", "#d9783f")
            + orbits + shape("M141 154a84 84 0 0 1 118 0l-118 52z", "#f2a65a") + circle(330, 128, 15, "#ffffff") + circle(66, 236, 11, "#ff7f6b") + circle(262, 330, 9, "#ffffff"))


def engines(_):
    spokes = "".join(line(f"M200 190L{200 + 138 * math.cos(a):.0f} {190 + 138 * math.sin(a):.0f}", "#fbe7bd", 7) for a in (i * math.pi / 4 for i in range(8)))
    cabins = "".join(circle(200 + 138 * math.cos(a), 190 + 138 * math.sin(a), 27, ("#ffb52e", "#1c1a24")[i % 2]) + circle(200 + 138 * math.cos(a), 190 + 138 * math.sin(a), 10, "#fbe7bd")
                     for i, a in enumerate(i * math.pi / 4 for i in range(8)))
    return (box(0, 0, 400, 400, "#d1332e") + shape("M200 190L108 400h184z", "#1c1a24") + ring(200, 190, 138, "#fbe7bd", 9) + ring(200, 190, 84, "#fbe7bd", 5) + spokes
            + cabins + circle(200, 190, 34, "#1c1a24") + circle(200, 190, 13, "#ffb52e") + box(0, 372, 400, 28, "#8f1d23"))


def trains(_):
    sleepers = "".join(box(200 - w / 2, y, w, h, "#e9cfd6") for y, w, h in ((206, 60, 5), (222, 84, 7), (244, 118, 9), (274, 164, 12), (314, 226, 16), (368, 308, 22)))
    return (box(0, 0, 400, 400, "#7d3a5c") + circle(200, 184, 92, "#f3a683") + box(0, 184, 400, 216, "#4d2440") + sleepers
            + shape("M192 184h6L104 400H70z", "#f7d7c4") + shape("M202 184h6l122 216h-34z", "#f7d7c4") + "".join(box(0, y, 400, 5, "#7d3a5c") for y in (150, 164, 176)))


def shoreline(_):
    waves = "".join(shape(f"M0 {y}q50-{a} 100 0t100 0t100 0t100 0v{400 - y}H0z", color) for y, a, color in
                    ((214, 30, "#2f8f9d"), (254, 26, "#1f6f80"), (296, 34, "#f0d9b5"), (326, 22, "#e0bd8a")))
    return box(0, 0, 400, 400, "#f08a6c") + circle(270, 150, 74, "#ffe0b0") + waves


def bubbles(bits):
    spots = "".join(circle(x, y, r, color) for x, y, r, color in zip(bits.randint(20, 380, 26), np.linspace(380, 20, 26), np.linspace(58, 7, 26), ["#ff9f1c", "#ffd166", "#ef476f"] * 9))
    return box(0, 0, 400, 400, "#7a1e3a") + spots


def reception(_):
    arcs = "".join(ring(0, 400, r, color, 34) for r, color in ((92, "#ffd6e0"), (156, "#c9b6ff"), (220, "#ffd6e0"), (284, "#8f79e8"), (348, "#5a45b8"), (412, "#ffd6e0")))
    return box(0, 0, 400, 400, "#3b2a86") + arcs + circle(0, 400, 46, "#ff8fab")


def ripples(_):
    return box(0, 0, 400, 400, "#155e75") + "".join(ring(200, 170, r, "#a5e8f2", w) for r, w in ((66, 10), (104, 7), (142, 5), (180, 3))) + \
        box(168, 110, 64, 120, "#fff4e0", 32) + line("M144 182v12a56 56 0 0 0 112 0v-12M200 250v44M164 296h72", "#fff4e0", 10)


def lost_record(_):
    grooves = "".join(ring(200, 200, r, "#4a4038", 3) for r in (150, 134, 118, 102, 86))
    return (box(0, 0, 400, 400, "#c98a2b") + circle(200, 200, 166, "#1f1a17") + grooves + circle(200, 200, 58, "#f0e2c4") + circle(200, 200, 10, "#1f1a17")
            + shape("M200 200L290 20h110v130z", "#c98a2b") + "".join(circle(x, y, 5, "#f0e2c4") for x, y in ((284, 96), (322, 82), (318, 128), (356, 108))))


def waves(_):
    bands = ((88, 1, 52, "#ffd166"), (200, 3, 44, "#ef6f6c"), (312, 9, 34, "#7fd8be"))  # height, waves, swing
    return box(0, 0, 400, 400, "#14213d") + "".join(
        line("M" + "L".join(f"{x} {y + swing * math.sin(x / 400 * count * 2 * math.pi):.0f}" for x in range(24, 377, 4)), color, 13) for y, count, swing, color in bands)


PALETTES = [("#264a8a", "#f4c95d", "#e4572e", "#f7f0e0"), ("#8a2f4f", "#f6ae6b", "#ffe3c2", "#43192f"), ("#0f5b66", "#f4e3b2", "#e76f51", "#0a3540"),
            ("#5b3fa0", "#ffb4a2", "#ffe5d9", "#2c1c5c"), ("#b5482f", "#f3d9b1", "#2f3e63", "#6f2415")]


def poster(bits):
    """For any other record: quarter circles on a grid of four by four."""
    ground, *colors = PALETTES[bits.randint(len(PALETTES))]
    corners = ("M{0} {1}h100a100 100 0 0 1-100 100z", "M{2} {1}v100a100 100 0 0 1-100-100z", "M{0} {3}v-100a100 100 0 0 1 100 100z", "M{2} {3}h-100a100 100 0 0 1 100-100z")
    tiles = "".join(shape(corners[bits.randint(4)].format(x, y, x + 100, y + 100), colors[bits.randint(3)]) for y in range(0, 400, 100) for x in range(0, 400, 100))
    return box(0, 0, 400, 400, ground) + tiles


LOOKS = [("#e2583e", "#2b1b3d", "#f6c28b", "#fbe3c0"), ("#3d6fb4", "#12233f", "#f2a65a", "#ffe2c4"), ("#e0a02f", "#5a1f33", "#c96f4a", "#fff0d0"),
         ("#8457c4", "#23123f", "#f4a7b9", "#fde2e4"), ("#23898a", "#0c2f3a", "#e98a5b", "#ffe8d1")]


def figure(x, scale, coat, hair, skin, style):
    """A head and shoulders without a face, lit from the right."""
    at = lambda dx: x + dx * scale
    down = lambda dy: 400 - (400 - dy) * scale
    head = circle(at(0), down(168), 62 * scale, skin)
    cuts = (shape(f"M{at(-70):.0f} {down(178):.0f}a{70 * scale:.0f} {78 * scale:.0f} 0 0 1 {140 * scale:.0f} 0q-{38 * scale:.0f}-{44 * scale:.0f}-{140 * scale:.0f} 0z", hair),
            shape(f"M{at(-76):.0f} {down(290):.0f}V{down(168):.0f}a{76 * scale:.0f} {76 * scale:.0f} 0 0 1 {152 * scale:.0f} 0V{down(290):.0f}h-{40 * scale:.0f}V{down(170):.0f}q-{50 * scale:.0f} 0-{72 * scale:.0f}-{34 * scale:.0f}V{down(290):.0f}z", hair),
            circle(at(0), down(88), 34 * scale, hair) + shape(f"M{at(-66):.0f} {down(172):.0f}a{66 * scale:.0f} {72 * scale:.0f} 0 0 1 {132 * scale:.0f} 0q-{66 * scale:.0f}-{58 * scale:.0f}-{132 * scale:.0f} 0z", hair))
    return (box(at(-24), down(200), 48 * scale, 70 * scale, skin) + shape(f"M{at(-130):.0f} 400q{8 * scale:.0f}-{138 * scale:.0f} {130 * scale:.0f}-{142 * scale:.0f}q{122 * scale:.0f} {4 * scale:.0f} {130 * scale:.0f} {142 * scale:.0f}z", coat)
            + head + cuts[style % 3])


PEOPLE = {  # name: colours, then the hair of everyone in the picture
    "Nila Varrow": (0, 1), "Harbour Static": (1, 0, 2), "Osmo Quarter": (2, 0), "Low Orbit Choir": (4, 1, 0, 2, 1), "Tin Comet Parade": (3, 0, 1, 0),
    "Mirela Voss": (4, 2), "Saltglass": (2, 2, 0, 1), "Kettle Moon Union": (1, 1, 2, 0), "Juniper Radio": (3, 2), "Three Functions": (0, 2, 0, 1)}


def portrait(name):
    look, *hair = PEOPLE.get(name, (0, 0))
    ground, dark, warm, light = LOOKS[look]
    picture = box(0, 0, 400, 400, ground) + circle(200, 196, 158, light)
    if len(hair) == 1:
        alone = figure(200, 1, dark, dark, warm, hair[0])
        ears = "" if name in PEOPLE else line("M126 176a74 78 0 0 1 148 0", ground, 12) + box(112, 160, 28, 54, ground, 12) + box(260, 160, 28, 54, ground, 12)
        return picture + alone + ears
    places = np.linspace(60, 340, len(hair)) if len(hair) > 2 else (128, 272)
    clothes = ((ground, dark, warm), (dark, ground, warm))  # neighbours differ in coat and hair
    order = sorted(range(len(hair)), key=lambda i: i % 2)  # every second one stands in front
    return picture + "".join(figure(places[i], .74 if i % 2 else .66, *clothes[i % 2], hair[i]) for i in order)


RECORDS = {"Paper Weather": paper_boat, "Night Bus Frequencies": night_bus, "Concrete Orchard": orchard, "Slow Satellites": satellites, "Carnival of Small Engines": engines,
           "Trains I Missed": trains, "Shoreline Credit": shoreline, "Boil Over": bubbles, "Soft Reception": reception,
           "Made of Numbers": waves, "Reverb for Beginners": ripples, "Songs That Never Were": lost_record}


def drawing(name, person=False, records=()):
    """records: four covers in one picture, as playlists have."""
    if person:
        return portrait(name)
    if records:
        return "".join(f'<svg x="{i % 2 * 200}" y="{i // 2 * 200}" width="200" height="200" viewBox="0 0 400 400">{drawing(one)}</svg>' for i, one in enumerate(records[:4]))
    return RECORDS.get(name, poster)(np.random.RandomState(zlib.crc32(name.encode())))


def cover(name, **what):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{SIZE}" height="{SIZE}" viewBox="0 0 {SIZE} {SIZE}">{drawing(name, **what)}</svg>'
    return [{"url": "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode(), "width": SIZE, "height": SIZE}]
