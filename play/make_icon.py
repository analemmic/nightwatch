"""Play listing icon for the Nightwatch face (512x512 PNG): a schematic 24-hour dial in the night palette (owner
2026-12-06: dark mode, it's called Nightwatch), oriented like the face. Sky band between sunrise and sunset with a twilight margin, cut
by black sunrise/sunset lines and hairline twilight edges; the bold sun arc on the rim; hour ticks at 00/06/12/18; the
center disc; the thin moon arc with the red moon; the 24-hour hand. Run from the repo root: python3 play/make_icon.py"""
import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "face" / "tools"))
from gen_face import DIAL_ROT  # noqa: E402  the face's orientation (180: midnight at the top)

B = 2048; C = B / 2; R = B * 0.40          # drawn 4x, downsampled for smooth edges
SR, SS, HAND = 7.0, 17.0, 21.0             # sunrise, sunset, hour hand (clock hours)
MOONRISE, MOONSET, MOON = 20.5, 30.5, 1.5  # moon arc (wraps past midnight) and its transit
TW = 1.3                                   # twilight margin (hours)
DISC = 0.55                                # center disc (x R)
NIGHT, TWILIGHT, DAY = "#160403", "#3a0b08", "#5e120c"
SUN, RED, HAND_C = "#ff2a1a", "#c41a10", "#9d9893"

def deg(t): return 15 * (t - 12) + float(DIAL_ROT) - 90   # clock hour -> PIL angle (as on the face)
def pt(t, r): a = math.radians(deg(t)); return (C + r * math.cos(a), C + r * math.sin(a))

im = Image.new("RGB", (B, B), "#000000"); d = ImageDraw.Draw(im)
def disc(r, col, at=(C, C)): x, y = at; d.ellipse([x - r, y - r, x + r, y + r], fill=col)
def sector(t0, t1, col): d.pieslice([C - R, C - R, C + R, C + R], deg(t0), deg(t1), fill=col)
def arc(r, t0, t1, w, col): d.arc([C - r, C - r, C + r, C + r], deg(t0), deg(t1), fill=col, width=int(w))
def line(t, r0, r1, w, col, cap=True):
    (x0, y0), (x1, y1) = pt(t, r0), pt(t, r1)
    d.line([x0, y0, x1, y1], fill=col, width=int(w))
    if cap: disc(w / 2, col, (x0, y0)); disc(w / 2, col, (x1, y1))

disc(R, NIGHT); sector(SR - TW, SS + TW, TWILIGHT); sector(SR, SS, DAY)
for t in (SR - TW, SS + TW): line(t, R * DISC, R, B * 0.008, "#000000", cap=False)   # twilight edges
for t in (SR, SS): line(t, 0, R, B * 0.022, "#000000", cap=False)                    # sunrise, sunset
for h in (0, 6, 12, 18): line(h, R * 0.80, R * 0.93, B * 0.024, RED)
disc(R * DISC, "#000000")
arc(R * DISC, MOONRISE, MOONSET, B * 0.012, RED)
arc(R - B * 0.015, SR, SS, B * 0.03, SUN)                                            # the sun on the rim
disc(B * 0.042, RED, pt(MOON, R * DISC))
line(HAND, R * 0.62, R * 0.86, B * 0.05, HAND_C)
im.resize((512, 512), Image.LANCZOS).save("play/nightwatch-icon-512.png", optimize=True)
