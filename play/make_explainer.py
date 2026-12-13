"""Marketing explainer (1200x1200 PNG; the analemmic.com home page and social posts): the day face with six
callouts. Source: a 1000 px emulator screenshot (AVD nwbig) of the day face (midnight at the top) at St. John's
(47.5615, -52.7126), 2026-12-13 09:50 local; the callout targets below are measured on that scene, so recapture the same scene after a
visual change (CLAUDE.md, screenshots at a chosen hour). Rendered at 2x and downsampled. Leaders run radially from
the element to just outside the face, then to the label, so no line crosses the dial.
  python3 play/make_explainer.py face-1000.png out.png"""
import math
import sys
from PIL import Image, ImageDraw, ImageFont

SRC, OUT = sys.argv[1], sys.argv[2]
FONTS = str(__import__("pathlib").Path(__file__).resolve().parents[1] / "face/src/main/res/font") + "/"
SS = 2
MARGIN = 36

BG = (0, 0, 0)
INK = (236, 238, 242)
MUTED = (155, 163, 175)
AMBER = (255, 194, 74)
LEAD = (205, 210, 218)
BEZEL = (38, 40, 44)


def font(size, weight="light"):
    name = {"light": "jetbrains_mono_extralight.ttf", "regular": "jetbrains_mono.ttf"}[weight]
    return ImageFont.truetype(FONTS + name, int(size * SS))


def P(angle, r):
    a = math.radians(angle)
    return (500 + 500 * r * math.sin(a), 500 - 500 * r * math.cos(a))


T = {  # element targets in screenshot coordinates (1000 px face), measured on the scene above
    "sunset": P(242.5, 0.47),      # the 1610 sunset label (16:10) inside the disc: the arrow tip lands on it
    "moon": (258, 678),
    "tide_high": (371, 211),
    "hour_tip": P(147.5, 0.90),    # just past the hand's rounded tip (09:50), so the arrow stays visible
    "center": (660, 440),          # black space right of the digits
    "night": P(37.5, 0.78),        # the black night sky at the top, between ticks
}
# Leaders leave the face radially from their element, unless listed here: the dial angle (degrees clockwise from the
# top) where the leader leaves instead, so its label can sit elsewhere and the arrow runs across to the element.
VIA = {
    "sunset": 280,                 # above 18:00 in the west, so Sun sits midway between Tides and Moon
}


class Canvas:
    def __init__(self, w, h, face_px, face_xy):
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w * SS, h * SS), BG)
        self.d = ImageDraw.Draw(self.im)
        self.fs, (self.fx, self.fy) = face_px / 1000, face_xy
        self.cx, self.cy, self.fr = self.fx + face_px / 2, self.fy + face_px / 2, face_px / 2
        b = 7
        self.d.ellipse(((self.fx - b) * SS, (self.fy - b) * SS, (self.fx + face_px + b) * SS,
                        (self.fy + face_px + b) * SS), outline=BEZEL, width=3 * SS)
        face = Image.open(SRC).convert("RGB").resize((face_px * SS, face_px * SS), Image.LANCZOS)
        mask = Image.new("L", face.size, 0)
        ImageDraw.Draw(mask).ellipse((0, 0, face.size[0] - 1, face.size[1] - 1), fill=255)
        self.im.paste(face, (int(self.fx * SS), int(self.fy * SS)), mask)

    def t(self, key):
        x, y = T[key]
        return (self.fx + x * self.fs, self.fy + y * self.fs)

    def text(self, xy, s, f, color=INK, anchor="la"):
        self.d.text((xy[0] * SS, xy[1] * SS), s, font=f, fill=color, anchor=anchor)

    def width(self, s, f):
        return self.d.textlength(s, font=f) / SS

    def fit(self, lines, size, weight, maxw):
        while size > 12 and max(self.width(s, font(size, weight)) for s in lines) > maxw:
            size -= 1
        return size

    def line(self, pts, color=LEAD, w=2):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=color, width=int(w * SS), joint="curve")

    def arrow(self, frm, to, color=LEAD, gap=9, size=11):
        """Arrowhead pointing at `to`, stopping `gap` px short, along the direction frm -> to."""
        dx, dy = to[0] - frm[0], to[1] - frm[1]
        n = math.hypot(dx, dy) or 1
        ux, uy = dx / n, dy / n
        tip = (to[0] - ux * gap, to[1] - uy * gap)
        base = (tip[0] - ux * size, tip[1] - uy * size)
        px, py = -uy * size * 0.5, ux * size * 0.5
        self.d.polygon([(tip[0] * SS, tip[1] * SS), ((base[0] + px) * SS, (base[1] + py) * SS),
                        ((base[0] - px) * SS, (base[1] - py) * SS)], fill=color)
        return base

    def callout(self, key, y, title, desc=(), side=None, col=None, tsize=28, dsize=21, tcolor=INK):
        tx, ty = self.t(key)
        ang = self.leave_angle(key)
        side = side or ("left" if tx < self.cx else "right")
        ex, ey = self.cx + (self.fr + 22) * math.sin(ang), self.cy - (self.fr + 22) * math.cos(ang)
        if col is None:
            col = (self.fx - 40) if side == "left" else (self.fx + 2 * self.fr + 40)
        maxw = (col - MARGIN) if side == "left" else (self.w - MARGIN - col)
        desc = list(desc)
        tsize = self.fit([title], tsize, "regular", maxw)
        if desc:
            dsize = self.fit(desc, dsize, "light", maxw)
        anchor = "ra" if side == "left" else "la"
        self.text((col, y), title, font(tsize, "regular"), tcolor, anchor)
        for i, s in enumerate(desc):
            self.text((col, y + tsize * 1.28 + i * dsize * 1.32), s, font(dsize), MUTED, anchor)
        ly = y + tsize * 0.58
        lx = col + (14 if side == "left" else -14)
        base = self.arrow((ex, ey), (tx, ty))
        self.line([(lx, ly), (ex, ey), base])

    def leave_angle(self, key):
        """Where the leader leaves the face (radians): radially out from the element, or at VIA[key]."""
        if key in VIA:
            return math.radians(VIA[key])
        tx, ty = self.t(key)
        return math.atan2(tx - self.cx, -(ty - self.cy))

    def exit_point(self, key):
        ang = self.leave_angle(key)
        return (self.cx + (self.fr + 22) * math.sin(ang), self.cy - (self.fr + 22) * math.cos(ang),
                math.sin(ang) < 0)

    def layout(self, items, tsize=28, dsize=21, gap=26, top=150, bottom=None):
        """items: (key, title, desc, tcolor). Labels on the side of their element, ordered by where the leader
        leaves the face, each as level with its exit point as spacing allows: leaders never cross."""
        bottom = bottom or self.h - 80
        # One title size and one description size for every callout: the largest that fits them all.
        for it in items:
            left = self.exit_point(it[0])[2]
            col = (self.fx - 40) if left else (self.fx + 2 * self.fr + 40)
            maxw = (col - MARGIN) if left else (self.w - MARGIN - col)
            tsize = self.fit([it[1]], tsize, "regular", maxw)
            if it[2]:
                dsize = self.fit(list(it[2]), dsize, "light", maxw)
        for left in (True, False):
            side = [it for it in items if self.exit_point(it[0])[2] == left]
            side.sort(key=lambda it: self.exit_point(it[0])[1])
            hs = [tsize * 1.28 + len(it[2]) * dsize * 1.32 for it in side]
            ys, prev = [], top
            for it, h in zip(side, hs):
                want = self.exit_point(it[0])[1] - tsize * 0.58
                y = max(want, prev)
                ys.append(y)
                prev = y + h + gap
            over = prev - gap - bottom
            if over > 0:   # push the stack back up, keeping order and spacing
                for i in range(len(ys) - 1, -1, -1):
                    ys[i] -= over
                    if i and ys[i] - hs[i - 1] - gap >= ys[i - 1]:
                        break
                    over = max(0, ys[i - 1] + hs[i - 1] + gap - ys[i]) if i else 0
            for it, y in zip(side, ys):
                self.callout(it[0], y, it[1], it[2], side="left" if left else "right", tsize=tsize, dsize=dsize,
                             tcolor=it[3] if len(it) > 3 else INK)

    def badge(self, xy, n, r=18, push=0):
        x, y = xy
        if push:
            ang = math.atan2(x - self.cx, -(y - self.cy))
            nx, ny = x + push * math.sin(ang), y - push * math.cos(ang)
            self.line([(x, y), (nx, ny)], color=AMBER, w=2)
            self.d.ellipse(((x - 4) * SS, (y - 4) * SS, (x + 4) * SS, (y + 4) * SS), fill=AMBER)
            x, y = nx, ny
        self.d.ellipse(((x - r - 3) * SS, (y - r - 3) * SS, (x + r + 3) * SS, (y + r + 3) * SS), fill=BG)
        self.d.ellipse(((x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS), fill=AMBER)
        self.text((x, y + 1), str(n), font(r * 1.2, "regular"), BG, "mm")

    def title(self, s, sub=None, y=46, size=46):
        size = self.fit([s], size, "light", self.w - 2 * MARGIN)
        self.text((self.w / 2, y), s, font(size), INK, "mt")
        if sub:
            self.text((self.w / 2, y + size * 1.4), sub, font(size * 0.5), MUTED, "mt")

    def footer(self, s="Nightwatch for Wear OS  ·  analemmic.com/nightwatch", size=22):
        self.text((self.w / 2, self.h - 34), s, font(size), MUTED, "mb")

    def save(self, path):
        self.im.resize((self.w, self.h), Image.LANCZOS).save(path)


def explainer():
    c = Canvas(1200, 1200, 520, (340, 350))
    c.title("Sun, moon, and tides at a glance", y=56, size=44)
    c.layout([("sunset", "Sun", ["twilight, sunrise,", "sunset, solar noon"], AMBER),
              ("moon", "Moon", ["rise, set,", "and phase"], AMBER),
              ("tide_high", "Tides", ["high outside,", "low inside"], AMBER),
              ("hour_tip", "Clock", ["24-hour hand", "and minute hand"], AMBER),
              ("center", "Time travel", ["tap the center", "to browse days"], AMBER),
              ("night", "Night vision", ["all red after dark"], AMBER)],
             tsize=42, dsize=24, top=170, bottom=1120)
    c.footer()
    return c


explainer().save(OUT)
