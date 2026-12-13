"""Doc explainer (the in-depth one, every element but the easter eggs): a left-to-right banner, watch face -> day
browser -> day table, with navigation arcs. Base images: 1000 px emulator shots (AVD nwbig) of one scene, named
face.png, browser.png, table.png in SRC_DIR: St. John's (47.5615, -52.7126), 2026-12-13 14:09 local, midnight at the
top (zone trick: CLAUDE.md, screenshots at a chosen hour). The callout targets below are measured on that scene, so
recapture the same scene after a visual change.
  python3 play/make_doc_explainer.py SRC_DIR OUT.png"""
import math
import os
import sys
from PIL import Image, ImageDraw, ImageFont

D = sys.argv[1].rstrip("/") + "/"
FONTS = str(__import__("pathlib").Path(__file__).resolve().parents[1] / "face/src/main/res/font") + "/"
OUT = sys.argv[2]
SS = 2

BG, INK, MUTED, LEAD, BEZEL, AMBER = (0, 0, 0), (236, 238, 242), (150, 158, 170), (190, 196, 206), (40, 42, 46), (255, 194, 74)
TSIZE, DSIZE = 21, 16           # callout title / description
GAP = 16                        # vertical space between stacked callouts

DIAL = 600
GUTTER = 500                    # space between dials (labels live here)
SIDE = 420                      # label column outside the first and last dial
DY = 250                        # dial top
W = SIDE + 3 * DIAL + 2 * GUTTER + SIDE + 40
H = DY + DIAL + 230
XS = [SIDE + 40, SIDE + 40 + DIAL + GUTTER, SIDE + 40 + 2 * (DIAL + GUTTER)]


def font(size, weight="light"):
    name = {"light": "jetbrains_mono_extralight.ttf", "regular": "jetbrains_mono.ttf"}[weight]
    return ImageFont.truetype(FONTS + name, int(size * SS))


def P(angle, r):
    """Point on a 1000 px dial: dial angle (0 = top, clockwise; midnight is at 0), radius as a fraction of R."""
    a = math.radians(angle)
    return (500 + 500 * r * math.sin(a), 500 - 500 * r * math.cos(a))


im = Image.new("RGB", (W * SS, H * SS), BG)
d = ImageDraw.Draw(im)


def text(xy, s, f, color=INK, anchor="la"):
    d.text((xy[0] * SS, xy[1] * SS), s, font=f, fill=color, anchor=anchor)


def width(s, f):
    return d.textlength(s, font=f) / SS


def line(pts, color=LEAD, w=1.6):
    d.line([(x * SS, y * SS) for x, y in pts], fill=color, width=int(w * SS), joint="curve")


def arrow(frm, to, gap=6, size=9, color=LEAD):
    dx, dy = to[0] - frm[0], to[1] - frm[1]
    n = math.hypot(dx, dy) or 1
    ux, uy = dx / n, dy / n
    tip = (to[0] - ux * gap, to[1] - uy * gap)
    base = (tip[0] - ux * size, tip[1] - uy * size)
    px, py = -uy * size * 0.5, ux * size * 0.5
    d.polygon([(tip[0] * SS, tip[1] * SS), ((base[0] + px) * SS, (base[1] + py) * SS),
               ((base[0] - px) * SS, (base[1] - py) * SS)], fill=color)
    return base


class Dial:
    def __init__(self, src, x, y=DY, flat=False):
        self.flat = flat               # leaders leave sideways at the target's height (a list, not a dial)
        self.x, self.y, self.s = x, y, DIAL / 1000
        self.cx, self.cy, self.r = x + DIAL / 2, y + DIAL / 2, DIAL / 2
        b = 6
        d.ellipse(((x - b) * SS, (y - b) * SS, (x + DIAL + b) * SS, (y + DIAL + b) * SS), outline=BEZEL, width=3 * SS)
        face = Image.open(D + src).convert("RGB").resize((DIAL * SS, DIAL * SS), Image.LANCZOS)
        mask = Image.new("L", face.size, 0)
        ImageDraw.Draw(mask).ellipse((0, 0, face.size[0] - 1, face.size[1] - 1), fill=255)
        im.paste(face, (x * SS, y * SS), mask)

    def at(self, p):
        return (self.x + p[0] * self.s, self.y + p[1] * self.s)

    def exit(self, p, via=None):
        """Where a leader to p leaves the dial: radially outward (or at clock angle `via`), just past the bezel."""
        tx, ty = self.at(p)
        if via is not None:
            a = math.radians(via)
            return (self.cx + (self.r + 18) * math.sin(a), self.cy - (self.r + 18) * math.cos(a))
        if self.flat:
            dy = ty - self.cy
            return (self.cx + math.sqrt(max(0.0, (self.r + 18) ** 2 - dy * dy)), ty)
        ang = math.atan2(tx - self.cx, -(ty - self.cy))
        return (self.cx + (self.r + 18) * math.sin(ang), self.cy - (self.r + 18) * math.cos(ang))


def block_h(desc):
    return TSIZE * 1.3 + len(desc) * DSIZE * 1.35


def stack(items, top, bottom):
    items.sort(key=lambda it: it["want"])
    prev = top
    for it in items:
        it["y"] = max(it["want"] - TSIZE * 0.6, prev)
        prev = it["y"] + block_h(it["desc"]) + GAP
    over = prev - GAP - bottom
    if over > 0:
        for it in items:
            it["y"] -= over


def column(items, col, side, follow=None, ring=70, between=None, top=DY - 30):
    """side 'left': text right-aligned at col (dial to its right); 'right': left-aligned at col (dial to its left).
    follow: a Dial whose curve the labels follow instead (their near edge sits `ring` px outside its rim)."""
    anchor = "ra" if side == "left" else "la"
    for it in items:
        vias = it.get("via_each") or [it.get("via")] * len(it["targets"])
        it["exits"] = [(dl, dl.exit(p, v), dl.at(p)) for (dl, p), v in zip(it["targets"], vias)]
        it["want"] = sum(e[1][1] for e in it["exits"]) / len(it["exits"])
    stack(items, top, DY + DIAL + 30)
    if between:   # left-justified block, centered between two x positions
        bw = max(max([width(it["title"], font(TSIZE, "regular"))] + [width(s, font(DSIZE)) for s in it["desc"]])
                 for it in items)
        col = (between[0] + between[1]) / 2 - bw / 2
    for it in items:
        y = it["y"]
        if follow:
            dy = y + TSIZE * 0.62 - follow.cy
            reach = math.sqrt(max(0.0, (follow.r + ring) ** 2 - dy * dy))
            col = follow.cx - reach if side == "left" else follow.cx + reach
        text((col, y), it["title"], font(TSIZE, "regular"), it.get("color", INK), anchor)
        for i, s in enumerate(it["desc"]):
            text((col, y + TSIZE * 1.3 + i * DSIZE * 1.35), s, font(DSIZE), MUTED, anchor)
        ly = y + TSIZE * 0.62
        w = max([width(it["title"], font(TSIZE, "regular"))] + [width(s, font(DSIZE)) for s in it["desc"]])
        near = col + (12 if side == "left" else -12)            # the label edge facing its dial
        tw = width(it["title"], font(TSIZE, "regular"))
        far = col + (-tw - 12 if side == "left" else tw + 12)    # the title's other end (for a second dial beyond)
        for dl, ex, tgt in it["exits"]:
            toward_left = ex[0] < col
            start = (near if (side == "right") == toward_left else far, ly)
            base = arrow(ex, tgt)
            line([start, ex, base])


def bezier(p0, p1, p2, p3, n=80):
    return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
             (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1])
            for t in (k / n for k in range(n + 1))]


def rim(dl, angle, r):
    """Canvas point on dial dl at clock angle, r as a fraction of its radius."""
    a = math.radians(angle)
    return (dl.cx + dl.r * r * math.sin(a), dl.cy - dl.r * r * math.cos(a))


ARC_LIFT, ARC_REACH = 70, 170   # how far the navigation arcs bow past the dials, and how wide


def nav(a, b, label, above):
    """Navigation arc in light gray. Above: from the edge of a's center disc over the top to b's upper-left rim (a
    tap). Below: from a's lower-left rim under to b's lower-right rim (a swipe right)."""
    # Mirror images of each other: the same control offsets above and below the dials.
    if above:
        p0 = rim(a, 35, 0.62)
        p3 = rim(b, -35, 1.02)
        y = DY - ARC_LIFT
        pts = bezier(p0, (p0[0] + ARC_REACH, y), (p3[0] - ARC_REACH, y), p3)
    else:
        p0 = rim(a, -145, 1.02)
        p3 = rim(b, 145, 1.02)
        y = DY + DIAL + ARC_LIFT
        pts = bezier(p0, (p0[0] - ARC_REACH, y), (p3[0] + ARC_REACH, y), p3)
    base = arrow(pts[-6], pts[-1], gap=2, size=13, color=MUTED)
    pts = [p for p in pts if (p[0] - base[0]) * (pts[-1][0] - base[0]) + (p[1] - base[1]) * (pts[-1][1] - base[1]) <= 0]
    line(pts + [base], color=MUTED, w=2)
    if above:
        apex = min(pts, key=lambda p: p[1])
        text((apex[0], apex[1] - 10), label, font(21), MUTED, "mb")
    else:
        low = max(pts, key=lambda p: p[1])
        text((low[0], low[1] + 10), label, font(21), MUTED, "mt")


# ---- Dials and headings ------------------------------------------------------------------------------------------
F = Dial("face.png", XS[0])
B = Dial("browser.png", XS[1])
T = Dial("table.png", XS[2], flat=True)

for dl, title in [(F, "Watch face"), (B, "Day browser"), (T, "Event table")]:
    text((dl.cx, 80), title, font(30, "regular"), AMBER, "ms")

nav(F, B, "tap center", above=True)
nav(B, T, "tap center", above=True)
nav(T, B, "swipe right", above=False)
nav(B, F, "swipe right", above=False)

# ---- Callouts: a title and one short line ------------------------------------------------------------------------
# Scene times on the dial (15 * (T - 12) + 180): sunrise 07:41 = 115.25, sunset 16:10 = 242.5, solar noon 11:55 =
# 178.75, hour hand 14:09 = 212.25 (left, so its label sits clear of the swipe arc), minute hand :09 = 54; nautical
# twilight about 96-106 (dawn), 251-261 (dusk). Hand arrows aim just past the tips (0.94) so they stay visible.
# Callouts never cross each other or the navigation arcs.
column([
    dict(targets=[(F, (440, 100))], title="Date", desc=["today"]),
    dict(targets=[(F, (385, 470))], title="Time", desc=["hours over minutes"]),
    dict(targets=[(F, (371, 211))], title="High tide", desc=["outside the moon arc"]),
    dict(targets=[(F, P(303, 0.6))], title="Moon up", desc=["moonrise to moonset"]),
    dict(targets=[(F, (258, 678))], title="Moon phase", desc=["at its highest"]),
    dict(targets=[(F, P(212.25, 0.94))], title="24-hour hand", desc=["midnight at the top"]),
], XS[0] - 40, "left", follow=F)

# Solar noon: centered right below the dial, pointing straight up at the noon line.
noon = F.at(P(178.75, 0.97))
text((F.cx, DY + DIAL + 58), "Solar noon", font(TSIZE, "regular"), INK, "ms")
text((F.cx, DY + DIAL + 80), "highest sun", font(DSIZE), MUTED, "ms")
base = arrow((noon[0], DY + DIAL + 36), noon)
line([(noon[0], DY + DIAL + 36), base])

column([
    dict(targets=[(F, P(54, 0.94))], title="Minute hand", desc=["thin, full length"]),
    dict(targets=[(F, (719, 318))], via=75, title="Low tide", desc=["inside the moon arc"]),   # under the minute hand
    dict(targets=[(F, P(90, 0.96))], title="Hour ticks", desc=["bold every 6 hours"]),
    dict(targets=[(F, P(101, 0.93)), (B, P(256, 0.93))], title="Twilight", desc=["civil, nautical, astronomical"]),
    dict(targets=[(F, P(115.25, 0.86)), (B, P(242.5, 0.86))], title="Sunrise / Sunset", desc=["dark line and time"], color=AMBER),
    dict(targets=[(F, P(130, 0.985)), (B, P(220, 0.985))], title="Sun up", desc=["sunrise to sunset"], color=AMBER),
], XS[0] + DIAL + 40, "right", between=(XS[0] + DIAL + 6, XS[1] - 6), top=DY + 40)   # below the tap arc

column([
    dict(targets=[(B, (620, 600))], title="Date", desc=["the day shown"]),
    dict(targets=[(B, P(90, 1.0))], title="Spin the crown", desc=["changes the day"], color=AMBER),
], XS[1] + DIAL + 40, "right")

ROW0, PITCH = 256, 86            # first row's center y, row pitch (table source px)
column([
    dict(targets=[(T, (625, 156))], title="Date", desc=["from the day browser"]),
    dict(targets=[(T, (565, ROW0))], title="Tide height", desc=["above chart datum"]),
    dict(targets=[(T, (600, ROW0 + 2 * PITCH))], title="Every event", desc=["in time order"]),
    dict(targets=[(T, (655, ROW0 + 8 * PITCH))], title="Moon phase", desc=["at its highest"]),
], XS[2] + DIAL + 40, "right")

text((W / 2, H - 26), "Nightwatch for Wear OS  ·  analemmic.com/nightwatch", font(18), MUTED, "mb")
im.resize((W, H), Image.LANCZOS).save(OUT)
print(OUT, W, H)
