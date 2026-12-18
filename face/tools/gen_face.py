#!/usr/bin/env python3
"""Generate the nightwatch WFF face (res/raw/watchface.xml, moon and tide sprites) and the companion's FaceSpec.kt.

Run from anywhere:  python3 face/tools/gen_face.py      Smoke test:  python3 face/tools/test_gen_face.py
Geometry follows CLAUDE.md "Visual spec" (radii as fractions of R, the face radius); why things are this way: DECISIONS.md.

Data flow: the astro/ companion publishes 7 RANGED_VALUE complications (one per slot, see SLOTS). The data block decodes
each into WFF <Reference>s once; every element reads [REFERENCE.<name>]. The wire format (CODEC) is shared with the
companion through the generated FaceSpec.kt, so encoder and decoder can't drift.
"""
import math
import os
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
RES = HERE.parent / "src" / "main" / "res"
ASTRO = HERE.parent.parent / "astro" / "src" / "main"
ASTRO_PKG = "com.analemmic.nightwatch.astro"

# ---- orientation ----------------------------------------------------------------------------------------------------
# Owner 2026-12-13: midnight at the top, like classic 24-hour watches (noon at the top until then). Two kinds of angle:
#   clock angle: a local time T as 15 * (T - 12), noon = 0. Everything the companion computes and sends is in these.
#   dial angle:  where that time sits on screen, clockwise from the top = clock angle + DIAL_ROT.
# The face turns clock angles into dial angles in one place each (data block, hands, tides, time labels, easter eggs),
# always as an expression, so DIAL_ROT can later become a face setting (an expression on [CONFIGURATION.x]) without
# touching the drawing code. The date, the hand breaks, and the editor's preview split stay screen-fixed (the top / the
# halves) whatever the orientation. NW_NOON_TOP=1: test builds only.
MIDNIGHT_TOP = os.environ.get("NW_NOON_TOP") != "1"
DIAL_ROT = "180" if MIDNIGHT_TOP else "0"


def dial(clock):
    """Expression: clock angle -> dial angle (ABSENT stays ABSENT)."""
    return f"((({clock}) < -500) ? ({clock}) : (({clock}) + {DIAL_ROT}))"


def dial_of_hours(hours):
    """Expression: local time in hours (may exceed 24) -> dial angle."""
    return f"(({hours}) * 15 - 180 + {DIAL_ROT})"


# ---- geometry --------------------------------------------------------------------------------------------------------
W = 450            # WFF canvas (scaled to the device)
C = W / 2          # center
R = W / 2          # face radius
DISC = 0.60        # center disc radius: as large as fits inside the sunrise/sunset labels
HAND_START = DISC + 0.065   # hands begin just outside the moon ring
HOUR_HAND_END, HOUR_HAND_W = 0.90, 9   # owner 2026-12-04: reaches almost to the ticks, more prominent
MINUTE_HAND_W, HAND_OUTLINE = 3, 1.5   # owner 2026-12-06: thin full-length minute hand; both hands outlined in black
HAND_OUT_END = 0.955     # near the top, the outer piece of the hour hand (broken around the date) ends here
MOON_RING_W = 2          # the moon ring's stroke; the sun ring matches it
# Owner 2026-12-06: the rim ring is the sun (sunrise to sunset), twice the moon ring's stroke so the two read apart
# at night in one red. Sunrise/sunset are bold black cuts, twilight edges hairline cuts (solar noon's NOON_W between).
SUN_RING_W = 4
SUN_RING_R = R - SUN_RING_W / 2 - 1.5   # on the rim, inside the screen's edge so it isn't clipped
SUN_LINE_W = 5           # sunrise/sunset lines
TWIL_W = 1.5             # twilight edges
TICK_OUT_R = SUN_RING_R + SUN_RING_W / 2   # ticks start at the sun ring's outer edge, so none pokes out past it
CIVIL_RING_LEVEL, NAUT_RING_LEVEL = 0.65, 0.30   # the sun ring through civil / nautical twilight: same width, dimmer
# Ambient's sunrise/sunset dash in the time label's place, as long as the 4-digit label. Owner 2026-12-13: as bold and
# bright as the sun ring (it was dimmer and 2 px, and vanished), to tie the two together.
AMB_DASH = 43
FONT = "jetbrains_mono_thin"      # weight-100 instance of JetBrains Mono (OFL): every text on the face
FONT_LABEL = "jetbrains_mono_extralight"   # weight-200 instance: the small time labels (thin read too faint)
FONT_REGULAR = "jetbrains_mono"   # only the tiny NO DATA note (thin would vanish at that size)
TICK_MINOR_R, TICK_MAJOR_R = 0.935, 0.915   # inner ends of the hour ticks (owner 2026-12-06: longer, clear of the sun ring)

# Sunrise/sunset (and season) times sit inside the center disc, on black, on their line's axis where it meets the
# disc (owner 2026-11-25: the framed tags out in the sky were busy). 4 digits at size 18 are 43 long, centered at
# LABEL_R: from ~80 (clear of the big time digits for lines within ~50 deg of 06/18) to ~123 (inside the low-tide dots).
LABEL_SIZE, LABEL_R = 18, DISC * R - 34
LABEL_BW, LABEL_BH = 52, 24

TIDE_DOT_R, TIDE_OFF = 2.6, 7          # tide dots: radius; center this far outside (high) / inside (low) the ring
MOON_R = 0.045 * R                     # moon marker radius
MOON_DAYS = 29                         # one sprite per started day of the moon's age
SYNODIC = 29.530589
TIME_SIZE = (DISC - 0.045 - 0.065) * R / 1.02   # center digits: fill the disc, clear of the moon marker
TIME_DY = 0.45 * TIME_SIZE
# Date (owner 2026-11-25: off the crowded bottom): curved at the top, centered at radius DATE_R between the moon and sun arcs. Solar noon
# breaks around it when it falls within the date's span (NOON_BREAK_DEG), pieces below and above the text.
DATE_SIZE = 28           # owner 2026-12-06: larger once the full-length hands no longer pass under it
DATE_R = (DISC * R + MOON_RING_W / 2 + SUN_RING_R - SUN_RING_W / 2) / 2   # centered between the moon and sun arcs
DATE_GAP = 10
NOON_BREAK_IN = DATE_R - 0.75 * DATE_SIZE / 2 - DATE_GAP    # the lower piece ends here...
NOON_BREAK_OUT = DATE_R + 0.75 * DATE_SIZE / 2 + DATE_GAP   # ...the upper one starts here
NOON_BREAK_DEG = math.degrees((5 * 0.6 * DATE_SIZE / 2 + DATE_GAP) / DATE_R)   # half the date's span, plus the gap

# ---- colors ---------------------------------------------------------------------------------------------------------
RED = "#c41a10"
RED_DIM = "#82140c"
RED_BRIGHT = "#ff2a1a"   # night time labels: small thin digits need full intensity to read
NOON_W = 3               # solar noon line width (owner 2026-11-25: 2 px was too faint)
NIGHT_NOON = "#9d150d"   # RED at 0.8: one step up from RED_DIM, still below the sunrise/sunset lines
WHITE = "#ffffff"
AMBER = "#ff9f0a"        # equinox/solstice line, both palettes
# Pi Day easter egg (03.14, local date; owner 2026-11-27): a tiny amber pi caps an amber line at 01:59 (24-hour
# clock, committed to the bit). No time label: it would sit against the big digits.
# Only where the date reads MM.DD (03.14): as 14.03 it isn't pi. pi_day_expr() adds that condition.
PI_DAY = "1" if os.environ.get("NW_FORCE_PI_DAY") == "1" else "(([MONTH] == 3) && ([DAY] == 14))"
PI_LINE_HOURS = 1 + 59 / 60     # 01:59
PI_SIZE = 24
# Easter-egg symbols (pi, and the equinox/solstice signs) cap their amber line at the exact moment, at the date's
# radius (owner 2026-12-06: clear of the sun ring and the ticks), drawn over the hour hand so the line always shows.
EGG_R = DATE_R / R              # symbol center radius (x R) = the date's
EGG_LINE_R = EGG_R - 17 / R     # amber line outer end (x R): just short of the symbol
# Equinoxes and solstices (owner 2026-11-27): the traditional astronomical sign of the event, amber line at the exact
# moment, no time label; cross-quarters too (owner 2026-12-18: sun at 15 deg of a fixed sign, its sign). Glyphs: Noto
# Sans Symbols subset (OFL), by local month (each event's local date is always in its month).
FONT_SYMBOLS = "noto_sans_symbols_seasons"
SEASON_SIZE = 22
SEASON_GLYPHS = {3: "\u2648", 6: "\u264b", 9: "\u264e", 12: "\u2651",    # Aries, Cancer, Libra, Capricorn
                 2: "\u2652", 5: "\u2649", 8: "\u264c", 11: "\u264f"}    # Aquarius, Taurus, Leo, Scorpio
SEASON_MONTH = os.environ.get("NW_FORCE_SEASON_MONTH") or "[MONTH]"     # test builds: force the sign shown
OFF_WHITE = "#d9cfc4"    # day ambient hands and moon sprite
NIGHT_INK = "#7d7873"    # muted warm gray: the night palette's hands and moon sprite


def dim(color, level):
    """Opaque color at `level` brightness. Never alpha: thin translucent strokes dither into dots in ambient."""
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * level):02x}" for i in (1, 3, 5))


AMB_LEVEL = 200 / 255
OFF_WHITE_AMB = dim(OFF_WHITE, AMB_LEVEL)

# tick (owner 2026-12-13): one color for all 24 ticks, over black or the sky fills, interactive and ambient alike
# (black ticks inside the sky vanished against the sun ring). Near-white by day: pure white stays the hands'.
# Night date (owner 2026-12-13): the time labels' bright red (same thin font); main red was too faint in ambient even
# at DATE_SIZE 28, and the old warmer #ff5038 was off-palette.
# NIGHT: red night vision. DAY: from true sunrise to sunset (is_day). Ambient uses the same palette, pre-dimmed.
# fills: astronomical, nautical, civil, day; whisk: sunrise/sunset, civil, nautical, astronomical.
NIGHT = dict(name="night", fills=["#260504", "#300705", "#3a0906", "#440a06"],
             whisk=[dim(RED, lv) for lv in (1.0, 0.85, 0.7, 0.55)],
             tick=RED, noon=NIGHT_NOON, label=RED_BRIGHT, moon=RED, tide=RED,
             digits=RED, date=RED_BRIGHT, nodata=RED_DIM, scrub_date=RED,   # scrub_date: the scrubber's date (red like the digits)
             hand=NIGHT_INK, moon_sprite=RED)   # owner 2026-12-05: a red moon at night
NIGHT_AMB = NIGHT
DAY = dict(name="day", fills=["#0b0f24", "#0f1733", "#142145", "#1b2d5c"],
           whisk=["#ffc24a", "#ff8a3d", "#e0507a", "#8a64d6"],
           tick="#e6e9ee", noon="#a8823a", label="#ffc24a",
           moon="#d6dce6", tide="#3fc6e0", digits="#e8edf4", date="#aeb7c4", nodata="#7c8594", scrub_date=WHITE,
           hand=WHITE, moon_sprite=WHITE)
DAY_AMB = {k: [dim(c, AMB_LEVEL) for c in v] if isinstance(v, list) else dim(v, AMB_LEVEL) if str(v).startswith("#") else v
           for k, v in DAY.items()}
DAY_AMB.update(hand=OFF_WHITE_AMB, moon_sprite=OFF_WHITE_AMB, tick=DAY["tick"])


class Pal:
    """The palette a builder draws with: interactive colors and their ambient twins."""
    def __init__(self, on, amb):
        self.on, self.amb, self.name = on, amb, on["name"]


PALETTES = [Pal(NIGHT, NIGHT_AMB), Pal(DAY, DAY_AMB)]

# ---- wire format (shared with the companion via FaceSpec.kt) -----------------------------------------------------------
# Each slot is a RANGED_VALUE (min, value, max). Two non-negative integers ride in min/max as min = -OFFSET - lo,
# max = OFFSET + hi (exact in a float up to 2^24), so min <= value <= max holds for any value in [-OFFSET, OFFSET].
# An edge (a clock angle in [-180, 540]) is enc = round((angle + 180) * EDGE_SCALE), + EDGE_REAL if it's a real event
# (not just the noon-window boundary of a polar day); EDGE_NONE = no such edge. Anything not shaped like this (e.g. the
# system's placeholder data while the face reloads behind the lock screen) is treated as ABSENT: a plain clock.
CODEC = dict(OFFSET=1000, EDGE_SCALE=4, EDGE_REAL=3000, EDGE_NONE=6500, PAIR=1440, AGE_SCALE=100)
ABSENT = -999          # "nothing here" for a value; the face hides anything below -500
OFFSET = CODEC["OFFSET"]
MIN, MAX, VAL = "[COMPLICATION.RANGED_VALUE_MIN]", "[COMPLICATION.RANGED_VALUE_MAX]", "[COMPLICATION.RANGED_VALUE_VALUE]"
LO, HI = f"(-{MIN} - {OFFSET})", f"({MAX} - {OFFSET})"
VALID = f"(({MIN}) <= -{OFFSET} && ({MIN}) >= -2100000 && ({VAL}) >= -{OFFSET} && ({VAL}) <= {OFFSET})"


def checked(expr, fallback=ABSENT):
    return f"({VALID}) ? ({expr}) : {fallback}"


def edge(enc):
    """Packed edge -> dial angle, or ABSENT."""
    return f"(({enc}) > {CODEC['EDGE_NONE'] - 500} || ({enc}) < 0) ? {ABSENT} : " \
           f"((({enc}) % {CODEC['EDGE_REAL']}) / {CODEC['EDGE_SCALE']} - 180 + {DIAL_ROT})"


def edges(lo_name, hi_name):
    """A band's two edges, each with its real-event flag (<name>Real: 1 real, 0 boundary only)."""
    return {lo_name: checked(edge(LO)), lo_name + "Real": checked(f"floor({LO} / {CODEC['EDGE_REAL']})", 0),
            hi_name: checked(edge(HI)), hi_name + "Real": checked(f"floor({HI} / {CODEC['EDGE_REAL']})", 0)}


# slotId, companion class, {Reference: expression}; angle References hold dial angles (turned here, once). The runtime
# binds sources by slot POSITION and remembers it: after changing this list, `adb uninstall com.analemmic.nightwatch.face` and install fresh. Slot 8 (WFF's max) is spare.
P = CODEC["PAIR"]
SLOTS = [
    (1, "SunSource",      {**edges("sunRise", "sunSet"), "solarNoon": checked(dial(VAL))}),
    (2, "CivilSource",    edges("sunCivilDawn", "sunCivilDusk")),
    (3, "NauticalSource", edges("sunNauticalDawn", "sunNauticalDusk")),
    (4, "AstroSource",    edges("sunAstroDawn", "sunAstroDusk")),
    (5, "MoonSource",     {**edges("moonRise", "moonSet"), "moonTransit": checked(dial(VAL))}),
    # Up to 5 high/low waters (minutes after local midnight), alternating; meta = count * 2 + (first is high).
    (6, "TideSource",     {"tide0": checked(f"floor({LO} / {P})", 0), "tide1": checked(f"{LO} % {P}", 0),
                           "tide2": checked(f"floor({HI} / {P})", 0), "tide3": checked(f"{HI} % {P}", 0),
                           "tideMeta": checked(VAL, 0)}),
    # min: tide 5 + PAIR * (date is day-first); value: equinox/solstice; max: moon age * AGE_SCALE (> 30 days: none).
    (7, "ExtrasSource",   {"tide4": checked(f"{LO} % {P}", 0),
                           "dateDayFirst": checked(f"floor({LO} / {P})", -1),
                           "seasonEvent": checked(dial(VAL)),
                           "moonAge": checked(f"({HI} / {CODEC['AGE_SCALE']} <= 30) ? {HI} / {CODEC['AGE_SCALE']} : -1", -1)}),
]

# Face editor setting (owner 2026-11-25): palette auto (sunrise..sunset), always day, or always night. The center tap
# opens the scrubber through a per-option activity alias, which is how the companion learns the setting.
PALETTE_CFG = "palette"
PALETTE_MODES = [("auto", "Auto", "ScrubberAuto"), ("day", "Day", "ScrubberDay"), ("night", "Night", "ScrubberNight")]


# ---- XML helpers -----------------------------------------------------------------------------------------------------
def a(v):
    """Escape an attribute value (expressions contain < > & and quotes)."""
    return escape(str(v), {'"': "&quot;"})


def f(x):
    return f"{x:.3f}".rstrip("0").rstrip(".")


def n(x):
    """Part/Group x, y, width, height must be integers (runtime: 'fail to parseInt')."""
    return str(int(round(x)))


def ref(name):
    return f"[REFERENCE.{name}]"


def ambient(alpha):
    return f'<Variant mode="AMBIENT" target="alpha" value="{alpha}" />'


def present(names):
    return " || ".join(f"({ref(k)} < -500)" for k in names)


def visible(names, alpha=255):
    """alpha, or 0 while any named value is ABSENT."""
    return f"({present(names)}) ? 0 : {alpha}"


def shown(names, alpha=255):
    """Like visible(), and also 0 when a named band edge isn't a real event (lines/ticks/labels only on real ones)."""
    cond = [present(names)] + [f"({ref(k + 'Real')} < 0.5)" for k in names if k in EDGE_NAMES]
    return f"({' || '.join(cond)}) ? 0 : {alpha}"


EDGE_NAMES = {k for _, _, fields in SLOTS for k in fields if k + "Real" in fields}


def group(name, body, alpha=None, variant=None, alpha_expr=None, angle_expr=None, pivot=False):
    attrs = (f' alpha="{alpha}"' if alpha is not None else "") + (' pivotX="0.5" pivotY="0.5"' if pivot else "")
    tf = (f'\n      <Transform target="angle" value="{a(angle_expr)}" />' if angle_expr else "") + \
         (f'\n      <Transform target="alpha" value="{a(alpha_expr)}" />' if alpha_expr else "") + \
         (f"\n      {variant}" if variant else "")
    return f'    <Group name="{name}" x="0" y="0" width="{W}" height="{W}"{attrs}>{tf}\n{body}\n    </Group>'


def full_part_draw(name, inner, angle_expr=None, alpha=255, static_angle=None, alpha_expr=None, ambient_alpha=None):
    """A PartDraw covering the whole face, pivoting about the center."""
    attrs = f'x="0" y="0" width="{W}" height="{W}" pivotX="0.5" pivotY="0.5" name="{name}" alpha="{alpha}"'
    if static_angle is not None:
        attrs += f' angle="{f(static_angle)}"'
    tf = f'\n      <Transform target="angle" value="{a(angle_expr)}" />' if angle_expr else ""
    if alpha_expr:
        tf += f'\n      <Transform target="alpha" value="{a(alpha_expr)}" />'
    if ambient_alpha is not None:
        tf += f'\n      {ambient(ambient_alpha)}'
    return f'    <PartDraw {attrs}>{tf}\n      {inner}\n    </PartDraw>'


def radial_line(r0, r1, color, thickness, cap="BUTT"):
    """Vertical line from radius r0 to r1 above the center (rotate the parent to place it)."""
    return (f'<Line startX="{f(C)}" startY="{f(C - r0)}" endX="{f(C)}" endY="{f(C - r1)}">'
            f'<Stroke color="{color}" thickness="{f(thickness)}" cap="{cap}" /></Line>')


def text_part(name, x, y, w, h, size, color, expr, angle_expr=None, template="%s", alpha_expr=None,
              ambient_alpha=None, alpha=None, font=FONT):
    """expr: one expression or a list (one per %s in template)."""
    exprs = expr if isinstance(expr, list) else [expr]
    params = "".join(f'<Parameter expression="{a(e)}" />' for e in exprs)
    tf = f'\n        <Transform target="angle" value="{a(angle_expr)}" />' if angle_expr else ""
    if alpha_expr:
        tf += f'\n        <Transform target="alpha" value="{a(alpha_expr)}" />'
    if ambient_alpha is not None:
        tf += f'\n        {ambient(ambient_alpha)}'
    return (f'      <PartText x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" pivotX="0.5" pivotY="0.5" '
            f'name="{name}"' + (f' alpha="{alpha}"' if alpha is not None else "") + f'>{tf}\n'
            f'        <Text align="CENTER">\n          <Font family="{font}" size="{f(size)}" color="{color}">\n'
            f'            <Template>{template}{params}</Template>\n          </Font>\n        </Text>\n      </PartText>')


def mode_twins(p, name, make, key):
    """make(color, suffix) -> XML. One copy if the color is the same in ambient; else an interactive copy and an
    ambient-only copy (Variants on wrapper groups, so the parts keep their own alpha transforms)."""
    c, ca = p.on[key], p.amb[key]
    if c == ca:
        return make(c, "")
    return (group(f"{name}_{p.name}_on", make(c, ""), variant=ambient(0)) + "\n"
            + group(f"{name}_{p.name}_amb", make(ca, "_a"), alpha=0, variant=ambient(255)))


def wrap180(x):
    return f"((({x}) % 360) + 540) % 360 - 180"


def hhmm_from_angle(theta):
    """Expression: dial angle -> 4-digit local time with no colon (0610, 1645)."""
    m = f"round(((({theta}) - {DIAL_ROT})/15+12)*60)"
    mm = f"(({m} % 1440) + 1440) % 1440"
    return f'numberFormat("0000", floor(({mm})/60)*100 + ({mm}) % 60)'


def is_day():
    """1 for the day palette: by the editor setting, else (auto) while the hour hand is between today's sunrise and
    sunset lines (polar day: always; no data: never)."""
    hand = dial_of_hours("[HOUR_0_23_MINUTE]")
    r, st = ref("sunRise"), ref("sunSet")
    cfg = f"[CONFIGURATION.{PALETTE_CFG}]"
    auto = f"(({r} < -500) || ({st} < -500)) ? 0 : (((({hand} - {r}) % 360 + 360) % 360 <= {st} - {r}) ? 1 : 0)"
    return f'({cfg} == "day") ? 1 : (({cfg} == "night") ? 0 : ({auto}))'


def user_configurations():
    opts = "".join(f'\n      <ListOption id="{i}" displayName="cfg_{i}" screenReaderText="cfg_{i}" />'
                   for i, _, _ in PALETTE_MODES)
    return (f'  <UserConfigurations>\n    <ListConfiguration id="{PALETTE_CFG}" displayName="cfg_{PALETTE_CFG}" '
            f'screenReaderText="cfg_{PALETTE_CFG}" defaultValue="auto">{opts}\n    </ListConfiguration>\n'
            f'  </UserConfigurations>')


def center_tap():
    """A transparent disc-sized part whose tap opens the scrubber, through the alias of the selected palette option."""
    rd = DISC * R
    box = f'x="{n(C - rd)}" y="{n(C - rd)}" width="{n(2 * rd)}" height="{n(2 * rd)}"'
    opts = "".join(
        f'\n      <ListOption id="{i}">\n        <PartDraw {box} name="tap_{i}">'
        f'<Launch target="{ASTRO_PKG}/{ASTRO_PKG}.{alias}" />'
        f'<Rectangle x="0" y="0" width="{n(2 * rd)}" height="{n(2 * rd)}"><Fill color="#00000000" /></Rectangle>'
        f'</PartDraw>\n      </ListOption>' for i, _, alias in PALETTE_MODES)
    return (f"    <!-- Center tap -> day scrubber (told the palette setting by which alias opens it). -->\n"
            f'    <ListConfiguration id="{PALETTE_CFG}">{opts}\n    </ListConfiguration>')


# ---- data block ------------------------------------------------------------------------------------------------------
def data_block():
    """One hidden complication slot per companion source; each exports its decoded numbers as References
    (ABSENT by default, i.e. while the slot is empty or not yet delivered)."""
    out = ["    <!-- DATA BLOCK: hidden complication slots fed by the astro/ companion app. -->"]
    for slot_id, cls, fields in SLOTS:
        exports = "".join(
            f'\n        <PartDraw x="0" y="0" width="1" height="1" name="src_{k}">'
            f'<Transform target="angle" value="{a(expr)}" />'
            f'<Reference name="{k}" source="angle" defaultValue="{ABSENT}" />'
            f'<Rectangle x="0" y="0" width="1" height="1"><Fill color="#00000000" /></Rectangle></PartDraw>'
            for k, expr in fields.items())
        out.append(
            f'    <ComplicationSlot slotId="{slot_id}" name="astro{slot_id}" displayName="slot_{cls}" '
            f'x="0" y="0" width="1" height="1" supportedTypes="RANGED_VALUE EMPTY" isCustomizable="FALSE">\n'
            f'      <DefaultProviderPolicy defaultSystemProvider="EMPTY" defaultSystemProviderType="EMPTY" '
            f'primaryProvider="{ASTRO_PKG}/{ASTRO_PKG}.{cls}" primaryProviderType="RANGED_VALUE" />\n'
            f'      <BoundingBox x="0" y="0" width="1" height="1" />\n'
            f'      <Complication type="RANGED_VALUE">{exports}\n      </Complication>\n'
            f'      <Complication type="EMPTY"><PartDraw x="0" y="0" width="1" height="1" name="empty{slot_id}">'
            f'<Rectangle x="0" y="0" width="1" height="1"><Fill color="#00000000" /></Rectangle></PartDraw></Complication>\n'
            f'    </ComplicationSlot>')
    return "\n".join(out)


# ---- scene pieces (each takes the palette it draws with) ----------------------------------------------------------------
SKY_BANDS = [("astro", "sunAstroDawn", "sunAstroDusk"), ("nautical", "sunNauticalDawn", "sunNauticalDusk"),
             ("civil", "sunCivilDawn", "sunCivilDusk"), ("day", "sunRise", "sunSet")]


def sky_fills(p):
    """Five sky zones: nested annular sectors from the disc rim to the edge, widest/darkest first, interactive only.
    Each is hidden when its band is ABSENT (the sun never gets that high)."""
    r_in = DISC * R   # to TICK_OUT_R (the sun ring's outer edge), so no sliver of sky shows outside the ring
    rm, th = (r_in + TICK_OUT_R) / 2, TICK_OUT_R - r_in
    out = ["    <!-- Sky fills (interactive only): astro < nautical < civil < day (sunrise to sunset). -->"]
    for (name, dawn, dusk), color in zip(SKY_BANDS, p.on["fills"]):
        out.append(f'    <PartDraw x="0" y="0" width="{W}" height="{W}" name="fill_{name}">\n'
                   f'      <Transform target="alpha" value="{a(visible([dawn, dusk]))}" />\n'
                   f'      {ambient(0)}\n'
                   f'      <Arc centerX="{f(C)}" centerY="{f(C)}" width="{f(2 * rm)}" height="{f(2 * rm)}" '
                   f'startAngle="0" endAngle="1">\n'
                   f'        <Transform target="startAngle" value="{a(ref(dawn))}" />\n'
                   f'        <Transform target="endAngle" value="{a(ref(dusk))}" />\n'
                   f'        <Stroke color="{color}" thickness="{f(th)}" cap="BUTT" />\n'
                   f'      </Arc>\n'
                   f'    </PartDraw>')
    return "\n".join(out)


def ticks(p):
    """24 hour ticks, 00/06/12/18 major (longer, wider), all in the palette's tick color over black or fill, in both
    modes. Symmetric, so the same in either orientation."""
    return "    <!-- Hour ticks. -->\n" + "\n".join(
        full_part_draw(f"tick_{i:02d}", radial_line(TICK_OUT_R, (TICK_MAJOR_R if i % 6 == 0 else TICK_MINOR_R) * R,
                                                    p.on["tick"], 7 if i % 6 == 0 else 4), static_angle=15 * i)
        for i in range(24))


def noon_line(p):
    """Solar noon: a black NOON_W line cut through the sky fill from the disc rim to the edge, like sunrise/sunset (owner 2026-12-04: fewer
    lit lines), no label; broken around the date when it falls within the date's span at the top. Interactive only: none
    in ambient."""
    th = ref("solarNoon")
    near = f"(abs({wrap180(th)}) < {f(NOON_BREAK_DEG)})"

    def make(c, sfx):
        parts = [("", DISC * R, R, f"({near}) ? 0 : ({shown(['solarNoon'])})"),
                 ("_in", DISC * R, NOON_BREAK_IN, f"({near}) ? ({shown(['solarNoon'])}) : 0"),
                 ("_out", NOON_BREAK_OUT, R, f"({near}) ? ({shown(['solarNoon'])}) : 0")]
        return "\n".join(full_part_draw(f"line_solarNoon{k}{sfx}", radial_line(r0, r1, c, NOON_W), angle_expr=th,
                                        alpha_expr=al) for k, r0, r1, al in parts)
    return "    <!-- Solar noon (interactive only). -->\n" + group(f"noon_{p.name}_on", make("#000000", ""), variant=ambient(0))


def whiskers(p):
    """Sunrise and sunset lines (the twilights show as fills): bold black SUN_LINE_W cuts through the sky like solar noon
    (owner 2026-12-05: the sun ring carries the color), from the center (under the disc) to the edge. Interactive
    only: none in ambient."""
    lines = "\n".join(full_part_draw(f"line_{key}", radial_line(0, R, "#000000", SUN_LINE_W), angle_expr=ref(key),
                                     alpha_expr=shown([key])) for key in ("sunSet", "sunRise"))
    return "    <!-- Sunrise / sunset lines (interactive only). -->\n" + group(f"whisk_{p.name}_on", lines, variant=ambient(0))


def twilight_lines(p):
    """Black NOON_W cuts at each twilight edge (civil, nautical, astronomical dawn and dusk), like solar noon, so the
    fills read as distinct bands (owner 2026-12-05). Interactive only: no fills in ambient."""
    keys = [k for _, dawn, dusk in SKY_BANDS[:3] for k in (dawn, dusk)]
    lines = "\n".join(full_part_draw(f"line_{key}", radial_line(DISC * R, R, "#000000", TWIL_W), angle_expr=ref(key),
                                     alpha_expr=shown([key])) for key in keys)
    return "    <!-- Twilight edges (interactive only). -->\n" + group(f"twil_{p.name}_on", lines, variant=ambient(0))


def sun_ring(p):
    """The sun on the rim (owner 2026-12-05: replaces the minute sweep), like the moon's arc on the disc: sunrise
    clockwise to sunset in the sun color (amber by day, red at night; SUN_RING_W, twice the moon's), continuing through
    civil and nautical twilight at the same width, dimmer each step (owner 2026-12-06: CIVIL/NAUT_RING_LEVEL), so
    twilight shows in ambient too. Black cuts at sunrise/sunset (SUN_LINE_W) and at the civil/nautical seams (TWIL_W)
    run through it in both modes. A polar day draws the full ring; with no twilight at all, nothing."""
    def arc(name, dawn, dusk, color):
        end = f"{ref(dusk)} + (({ref(dusk)} < {ref(dawn)}) ? 360 : 0)"
        return (f'    <PartDraw x="0" y="0" width="{W}" height="{W}" name="{name}">\n'
                f'      <Transform target="alpha" value="{a(visible([dawn, dusk]))}" />\n'
                f'      <Arc centerX="{f(C)}" centerY="{f(C)}" width="{f(2 * SUN_RING_R)}" height="{f(2 * SUN_RING_R)}" '
                f'startAngle="0" endAngle="1">\n'
                f'        <Transform target="startAngle" value="{a(ref(dawn))}" />\n'
                f'        <Transform target="endAngle" value="{a(end)}" />\n'
                f'        <Stroke color="{color}" thickness="{f(SUN_RING_W)}" cap="BUTT" />\n'
                f'      </Arc>\n    </PartDraw>')

    def make(color, sfx):   # nested bands, widest first, so each brighter one covers the dimmer one beneath
        return "\n".join([arc(f"ring_naut{sfx}", "sunNauticalDawn", "sunNauticalDusk", dim(color, NAUT_RING_LEVEL)),
                          arc(f"ring_civil{sfx}", "sunCivilDawn", "sunCivilDusk", dim(color, CIVIL_RING_LEVEL)),
                          arc(f"sun_arc{sfx}", "sunRise", "sunSet", color)])
    cuts = "\n".join(full_part_draw(f"ringcut_{k}", radial_line(SUN_RING_R - SUN_RING_W / 2 - 1, R, "#000000", w),
                                    angle_expr=ref(k), alpha_expr=shown([k]))
                     for k, w in [("sunRise", SUN_LINE_W), ("sunSet", SUN_LINE_W),
                                  ("sunCivilDawn", TWIL_W), ("sunCivilDusk", TWIL_W)])
    return ("    <!-- Sun ring: day, civil, nautical; cuts through it. -->\n"
            + group(f"sunring_{p.name}_on", make(p.on["whisk"][0], ""), variant=ambient(0)) + "\n"
            + group(f"sunring_{p.name}_amb", make(p.amb["whisk"][0], "_a"), alpha=0, variant=ambient(255)) + "\n"
            + cuts)


def time_label(p, name, theta, color, alpha_expr):
    """HHMM inside the disc on the line's axis at `theta`, reading left-to-right on both halves."""
    flip = f"(sin(rad({theta})) < 0) ? 90 : -90"
    return text_part(name, C - LABEL_BW / 2, C - LABEL_R - LABEL_BH / 2, LABEL_BW, LABEL_BH,
                     LABEL_SIZE, color, hhmm_from_angle(theta), angle_expr=flip, alpha_expr=alpha_expr, font=FONT_LABEL)


def season_today():
    """True on the local day of an equinox, solstice, or cross-quarter (the companion sends its clock angle)."""
    return f"({ref('seasonEvent')} > -500)"


def season_marker(p):
    """On the local day of an equinox, solstice, or cross-quarter: an amber line at the exact moment, capped at EGG_R by the event's
    astronomical sign (upright; chosen by the local month). No time label. Interactive only."""
    th = ref("seasonEvent")
    box = SEASON_SIZE + 6
    signs = "\n".join(
        text_part(f"season_sign_{m}", C - box / 2, C - EGG_R * R - box / 2, box, box, SEASON_SIZE, AMBER, [],
                  template=g, angle_expr=f"-({th})", alpha_expr=f"({SEASON_MONTH} == {m}) ? 255 : 0",
                  font=FONT_SYMBOLS)
        for m, g in SEASON_GLYPHS.items())
    return ("    <!-- Equinox/solstice/cross-quarter (only on that day): line at the moment, capped by its sign. -->\n"
            + group("season", full_part_draw("line_season", radial_line(0, EGG_LINE_R * R, AMBER, 3), angle_expr=th)
                    + "\n" + group("season_sign", signs, angle_expr=th, pivot=True),
                    alpha_expr=f"({season_today()}) ? 255 : 0", variant=ambient(0)))


def pi_day_expr():
    """Pi Day: March 14 local date, and the user's date order is MM.DD."""
    return f"(({PI_DAY}) && ({month_first_expr()}))"


def pi_day(p):
    """Pi Day (03.14): an amber line at 01:59 capped at EGG_R by a tiny amber pi (upright), like the equinox/solstice
    line; no time label. Interactive only."""
    th = dial_of_hours(f(PI_LINE_HOURS))
    box = PI_SIZE + 4
    pi = text_part("pi", C - box / 2, C - EGG_R * R - box / 2, box, box, PI_SIZE, AMBER, [], template="\u03c0",
                   angle_expr=f"-{th}", font=FONT_LABEL)
    return ("    <!-- Pi Day (03.14): line at 01:59, capped by pi. -->\n"
            + group("pi_day", full_part_draw("line_pi", radial_line(0, EGG_LINE_R * R, AMBER, 3), angle_expr=th)
                    + "\n" + group("pi_sign", pi, angle_expr=th, pivot=True),
                    alpha_expr=f"({pi_day_expr()}) ? 255 : 0", variant=ambient(0)))


def sun_labels(p):
    """Sunrise/sunset times inside the disc on their lines' axes (interactive). Ambient (owner 2026-12-06): a short
    dash as bold and bright as the sun ring in each time's place, so sunrise and sunset still read without the numbers
    or the lines."""
    out = ["    <!-- Time labels. -->"]
    for key in ("sunSet", "sunRise"):
        th = ref(key)
        label = time_label(p, f"t_{key}", th, p.on["label"], shown([key]))
        out.append(group(f"label_{key}", label, angle_expr=th, pivot=True, variant=ambient(0)))
        dash = full_part_draw(f"dash_{key}", radial_line(LABEL_R - AMB_DASH / 2, LABEL_R + AMB_DASH / 2,
                                                         p.amb["whisk"][0], SUN_RING_W),
                              angle_expr=th, alpha_expr=shown([key]))
        out.append(group(f"dash_{key}_amb", dash, alpha=0, variant=ambient(255)))
    return "\n".join(out)


def hands(p):
    """24h hour hand reaching nearly to the ticks (white by day, off-white in ambient, muted gray at night), and a thin
    full-length minute hand over it in the same color (owner 2026-12-06); both outlined in black (HAND_OUTLINE). Each
    breaks around the date within NOON_BREAK_DEG of the top."""
    hour = dial_of_hours("[HOUR_0_23_MINUTE]")
    minute = "[MINUTE]*6"
    near = f"(abs({wrap180(hour)}) < {f(NOON_BREAK_DEG)})"   # about 57 minutes either side of the top
    near_m = f"(abs({wrap180(minute)}) < {f(NOON_BREAK_DEG)})"
    cap = HOUR_HAND_W / 2

    def make(pal, sfx):
        # Parts carry only their own alpha expressions; the ambient switch sits on the wrapping group (mode_twins),
        # because a part's ambient Variant would override them.
        parts = []
        # Near the top the hand would cross the date: break it there like the noon line (round caps sit outside the gap).
        for k, r0, r1, al in [("", HAND_START * R, HOUR_HAND_END * R, f"({near}) ? 0 : 255"),
                              ("_in", HAND_START * R, NOON_BREAK_IN - cap, f"({near}) ? 255 : 0"),
                              ("_out", NOON_BREAK_OUT + cap, HAND_OUT_END * R - cap, f"({near}) ? 255 : 0")]:
            if r1 > r0:   # near 12 a big date can leave no room for a piece
                parts.append(full_part_draw(f"hand_hour_edge{k}{sfx}", radial_line(r0, r1, "#000000",
                             HOUR_HAND_W + 2 * HAND_OUTLINE, cap="ROUND"), angle_expr=hour, alpha_expr=al))
                parts.append(full_part_draw(f"hand_hour{k}{sfx}", radial_line(r0, r1, pal["hand"], HOUR_HAND_W, cap="ROUND"),
                                            angle_expr=hour, alpha_expr=al))
        # Minute hand over the hour hand: same length and color, thin, with a black outline (a wider black line under
        # it) so it reads where the two cross; breaks around the date near :00 like the hour hand near 12.
        mcap = MINUTE_HAND_W / 2 + HAND_OUTLINE
        for k, r0, r1, al in [("", HAND_START * R, HOUR_HAND_END * R, f"({near_m}) ? 0 : 255"),
                              ("_in", HAND_START * R, NOON_BREAK_IN - mcap, f"({near_m}) ? 255 : 0"),
                              ("_out", NOON_BREAK_OUT + mcap, HAND_OUT_END * R - mcap, f"({near_m}) ? 255 : 0")]:
            if r1 > r0:
                parts.append(full_part_draw(f"hand_min_edge{k}{sfx}", radial_line(r0, r1, "#000000",
                             MINUTE_HAND_W + 2 * HAND_OUTLINE, cap="ROUND"), angle_expr=minute, alpha_expr=al))
                parts.append(full_part_draw(f"hand_min{k}{sfx}", radial_line(r0, r1, pal["hand"], MINUTE_HAND_W, cap="ROUND"),
                                            angle_expr=minute, alpha_expr=al))
        return "\n".join(parts)
    return ("    <!-- Hour and minute hands. -->\n"
            + group(f"hands_{p.name}_on", make(p.on, ""), variant=ambient(0)) + "\n"
            + group(f"hands_{p.name}_amb", make(p.amb, "_a"), alpha=0, variant=ambient(255)))


def center_disc(p):
    """Black disc over the line roots. No rim: the moon's arc alone marks the ring."""
    rd = DISC * R
    return ("    <!-- Center disc. -->\n"
            f'    <PartDraw x="0" y="0" width="{W}" height="{W}" name="disc">\n'
            f'      <Ellipse x="{f(C - rd)}" y="{f(C - rd)}" width="{f(2 * rd)}" height="{f(2 * rd)}"><Fill color="#000000" /></Ellipse>\n'
            f'    </PartDraw>')


def moon_ring(p):
    """When the moon is up: a thin arc from moonrise clockwise to moonset on the disc's edge. Nothing else."""
    def make(color, sfx):
        rd = DISC * R
        rise, set_ = ref("moonRise"), ref("moonSet")
        end = f"{set_} + (({set_} < {rise}) ? 360 : 0)"
        return (f'    <PartDraw x="0" y="0" width="{W}" height="{W}" name="moon_arc{sfx}">\n'
                f'      <Transform target="alpha" value="{a(visible(["moonRise", "moonSet"]))}" />\n'
                f'      <Arc centerX="{f(C)}" centerY="{f(C)}" width="{f(2 * rd)}" height="{f(2 * rd)}" '
                f'startAngle="0" endAngle="1">\n'
                f'        <Transform target="startAngle" value="{a(rise)}" />\n'
                f'        <Transform target="endAngle" value="{a(end)}" />\n'
                f'        <Stroke color="{color}" thickness="{f(MOON_RING_W)}" cap="BUTT" />\n'
                f'      </Arc>\n'
                f'    </PartDraw>')
    return "    <!-- Moon arc. -->\n" + mode_twins(p, "moonring", make, "moon")


def tide_marks(p):
    """A dot at each high (just outside the moon ring) and low water (just inside), at its clock position."""
    def make(color, sfx):
        rd = DISC * R
        meta = ref("tideMeta")
        out = []
        for i in range(5):
            for high in (True, False):
                want = (1 if i % 2 == 0 else 0) if high else (0 if i % 2 == 0 else 1)   # highs and lows alternate
                cy = C - rd - TIDE_OFF if high else C - rd + TIDE_OFF
                dot = (f'    <PartDraw x="0" y="0" width="{W}" height="{W}" name="tide{i}_{"hi" if high else "lo"}{sfx}">'
                       f'<Ellipse x="{f(C - TIDE_DOT_R)}" y="{f(cy - TIDE_DOT_R)}" width="{f(2 * TIDE_DOT_R)}" '
                       f'height="{f(2 * TIDE_DOT_R)}"><Fill color="{color}" /></Ellipse></PartDraw>')
                out.append(group(f"tide{i}_{'hi' if high else 'lo'}_g{sfx}", dot,
                                 angle_expr=dial_of_hours(f"{ref(f'tide{i}')} / 60"),
                                 alpha_expr=f"(floor({meta} / 2) > {i} && ({meta} % 2) == {want}) ? 255 : 0",
                                 pivot=True))
        return "\n".join(out)
    return "    <!-- Tides. -->\n" + mode_twins(p, "tides", make, "tide")


def moon_res(color, day):
    return f"moon_{color[1:].lower()}_{day:02d}"


def moon_marker(p):
    """Moon phase sprite on the disc rim at the moon's transit; sprite by the companion's moon age (fallback: the
    device's MOON_PHASE_POSITION, a float on this watch). White; off-white in ambient."""
    rd, rm = DISC * R, MOON_R
    th = ref("moonTransit")
    age = ref("moonAge")
    exprs = "\n".join(f'          <Expression name="p{d}">clamp(floor(({age} &gt;= 0) ? {age} : [MOON_PHASE_POSITION]), '
                      f'0, {MOON_DAYS - 1}) == {d}</Expression>' for d in range(MOON_DAYS))

    def sprites(color):
        compares = "\n".join(
            f'          <Compare expression="p{d}">'
            f'<PartImage x="0" y="0" width="{n(2 * rm)}" height="{n(2 * rm)}"><Image resource="{moon_res(color, d)}" /></PartImage>'
            f'</Compare>' for d in range(MOON_DAYS))
        return f'        <Condition>\n          <Expressions>\n{exprs}\n          </Expressions>\n{compares}\n        </Condition>\n'

    size = f'x="0" y="0" width="{n(2 * rm)}" height="{n(2 * rm)}"'
    both = (f'        <Group name="moon_on" {size} alpha="255">\n        {ambient(0)}\n' + sprites(p.on["moon_sprite"]) + '        </Group>\n'
            f'        <Group name="moon_amb" {size} alpha="0">\n        {ambient(255)}\n' + sprites(p.amb["moon_sprite"]) + '        </Group>\n')
    # Outer group rotates the marker onto the rim; the inner group counter-rotates so the lit side stays screen-fixed.
    return ("    <!-- Moon marker. -->\n"
            f'    <Group name="moon_marker" x="0" y="0" width="{W}" height="{W}" pivotX="0.5" pivotY="0.5">\n'
            f'      <Transform target="angle" value="{a(th)}" />\n'
            f'      <Transform target="alpha" value="{a(visible(["moonTransit"]))}" />\n'
            f'      <Group name="moon_sprite" x="{n(C - rm)}" y="{n(C - rd - rm)}" width="{n(2 * rm)}" '
            f'height="{n(2 * rm)}" pivotX="0.5" pivotY="0.5">\n'
            f'        <Transform target="angle" value="{a("-" + th)}" />\n'
            + both +
            f'      </Group>\n'
            f'    </Group>')


def time_text(p):
    """HH over MM filling the disc, thin weight; solid in ambient too (thin strokes light few pixels)."""
    bh, bw = TIME_SIZE * 1.1, TIME_SIZE * 1.5

    def make(color, sfx):
        return "\n".join(text_part(f"time_{name}{sfx}", C - bw / 2, C + sgn * TIME_DY - bh / 2, bw, bh, TIME_SIZE, color,
                                   src)
                         for name, src, sgn in [("hh", "[HOUR_0_23_Z]", -1), ("mm", "[MINUTE_Z]", 1)])
    return "    <!-- Time. -->\n" + mode_twins(p, "time", make, "digits")


def curved_text(name, size, color, exprs, template, font=FONT_LABEL):
    """Text curved along a circle of radius DATE_R, centered at the top, reading clockwise."""
    params = "".join(f'<Parameter expression="{a(e)}" />' for e in exprs)
    return (f'      <PartText x="0" y="0" width="{W}" height="{W}" name="{name}">\n'
            f'        <TextCircular centerX="{f(C)}" centerY="{f(C)}" width="{f(2 * DATE_R)}" height="{f(2 * DATE_R)}" '
            f'startAngle="-60" endAngle="60" align="CENTER" direction="CLOCKWISE">\n'
            f'          <Font family="{font}" size="{f(size)}" color="{color}">\n'
            f'            <Template>{template}{params}</Template>\n          </Font>\n'
            f'        </TextCircular>\n      </PartText>')


def month_first_expr():
    """True when the user's date order is MM.DD (from the companion; before data arrives, en_US -> MM.DD)."""
    d = ref("dateDayFirst")
    return f'(({d} > -0.5) ? ({d} < 0.5) : ([LANGUAGE_LOCALE_NAME] == "en_US"))'


def date_text(p):
    """MM.DD or DD.MM by the user's date order (from the companion); before data arrives, en_US -> MM.DD."""
    def make(color, sfx):
        us = curved_text(f"date_us{sfx}", DATE_SIZE, color, ["[MONTH_Z]", "[DAY_Z]"], "%s.%s")
        other = curved_text(f"date_intl{sfx}", DATE_SIZE, color, ["[DAY_Z]", "[MONTH_Z]"], "%s.%s")
        month_first = month_first_expr()
        return (f'    <Group name="date{sfx}" x="0" y="0" width="{W}" height="{W}">\n'
                "      <Condition>\n        <Expressions>\n"
                f'          <Expression name="monthFirst"><![CDATA[{month_first}]]></Expression>\n'
                "        </Expressions>\n"
                f'        <Compare expression="monthFirst">\n{us}\n        </Compare>\n'
                f'        <Default>\n{other}\n        </Default>\n'
                "      </Condition>\n    </Group>")
    return "    <!-- Date. -->\n" + mode_twins(p, "date", make, "date")


def no_data_badge(p):
    """Only while the companion hasn't delivered (no location yet, slots empty, or placeholder data). Keyed on the
    moon age, which the companion always sends (the transit is absent on days the moon never rises)."""
    return ("    <!-- NO DATA. -->\n"
            + text_part("no_data", C - 60, C + 0.88 * R - 8, 120, 16, 11, p.on["nodata"], '"NO DATA"',
                        alpha_expr=f'({ref("moonAge")} < 0) ? 255 : 0', font=FONT_REGULAR))


# The face editor previews each palette option at PREVIEW_TIME; at 07:40 Auto would look exactly like Day, so the
# Auto preview splits: night on the left, day on the right (owner 2026-11-25). The editor is recognized by its frozen
# clock at PREVIEW_TIME, including an odd second (a real Auto face shows the split for that one second a day).
PREVIEW_HMS = (7, 40, 37)   # = PreviewSky in the companion (07:40)


def preview_split():
    h, m, sec = PREVIEW_HMS
    return (f'([CONFIGURATION.{PALETTE_CFG}] == "auto") && ([HOUR_0_23] == {h}) && ([MINUTE] == {m}) '
            f'&& ([SECOND] == {sec})')


def half_mask(name, left, alpha_expr=None):
    x = 0 if left else C
    tf = f'<Transform target="alpha" value="{a(alpha_expr)}" />' if alpha_expr else ""
    return (f'    <PartDraw x="{n(x)}" y="0" width="{n(C)}" height="{W}" name="{name}" renderMode="MASK">{tf}'
            f'<Rectangle x="0" y="0" width="{n(C)}" height="{W}"><Fill color="#ffffff" /></Rectangle></PartDraw>')


def palette_layers(segments):
    """Every element once per palette, in two groups: the night copy shows at night, the day copy by day. Each group
    is masked to the full face, or to its half while the editor previews Auto (preview_split)."""
    out = []
    for p in PALETTES:
        day = p.name == "day"
        show = f"({preview_split()}) ? 255 : ((({is_day()}) > 0.5) ? {255 if day else 0} : {0 if day else 255})"
        masks = [half_mask(f"mask_{p.name}_own", left=not day),
                 half_mask(f"mask_{p.name}_other", left=day, alpha_expr=f"({preview_split()}) ? 0 : 255")]
        body = "\n\n".join(f"    <!-- {name} -->\n" + "\n\n".join(b(p) for b in builders) for name, builders in segments)
        out.append(group(f"palette_{p.name}", body + "\n" + "\n".join(masks), alpha_expr=show))
    return "\n\n".join(out)


def watchface_xml():
    body = "\n\n".join([
        data_block(),
        palette_layers([("sky", [sky_fills, ticks, twilight_lines, noon_line, whiskers]),
                        ("hands", [sun_ring, hands, season_marker, pi_day]),   # eggs over the hand (owner 2026-12-06)
                        ("ring", [center_disc, moon_ring, tide_marks, sun_labels]),
                        ("moon", [moon_marker]),
                        ("text", [time_text, date_text, no_data_badge])]),
        center_tap(),
    ])
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!-- GENERATED by face/tools/gen_face.py. Do not edit by hand. -->
<WatchFace width="{W}" height="{W}">
  <Metadata key="CLOCK_TYPE" value="ANALOG" />
{user_configurations()}
  <Metadata key="PREVIEW_TIME" value="{PREVIEW_HMS[0]:02d}:{PREVIEW_HMS[1]:02d}:{PREVIEW_HMS[2]:02d}" />  <!-- = PreviewSky in the companion -->
  <Scene backgroundColor="#000000">
{body}
  </Scene>
</WatchFace>
"""


# ---- sprites ---------------------------------------------------------------------------------------------------------
def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def moon_sprite(day, color, px=64, ss=4):
    """Black disc, thin outline, lit part in `color`. Waxing lit on the right, waning on the left."""
    size = px * ss
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pix = img.load()
    rr = size / 2 - 0.5
    outline = size * 0.06
    phi = 2 * math.pi * ((day + 0.5) / SYNODIC % 1.0)   # middle of the day of the moon's age
    k = math.cos(phi)
    for y in range(size):
        dy = (y + 0.5 - size / 2) / rr
        if abs(dy) > 1:
            continue
        hw = math.sqrt(1 - dy * dy)
        for x in range(size):
            dx = (x + 0.5 - size / 2) / rr
            d = math.hypot(dx, dy)
            if d > 1:
                continue
            lit = dx >= k * hw if phi < math.pi else dx <= -k * hw
            pix[x, y] = (*color, 255) if (lit or d > 1 - outline / rr) else (0, 0, 0, 255)
    return img.resize((px, px), Image.LANCZOS)


# ---- companion constants (FaceSpec.kt) -----------------------------------------------------------------------------------
def kotlin_spec():
    """Geometry, palettes and the wire format for the companion (data sources, scrubber, table)."""
    def col(c):
        return f"0xFF{c[1:].upper()}.toInt()"

    def pal(name, pl):
        return (f"    val {name} = Palette(\n"
                f"        fills = intArrayOf({', '.join(col(c) for c in pl['fills'])}),\n"
                f"        whiskers = intArrayOf({', '.join(col(c) for c in pl['whisk'])}),\n"
                f"        tick = {col(pl['tick'])}, noon = {col(pl['noon'])},\n"
                f"        label = {col(pl['label'])}, moon = {col(pl['moon'])}, tide = {col(pl['tide'])},\n"
                f"        digits = {col(pl['digits'])}, date = {col(pl['date'])}, scrubDate = {col(pl['scrub_date'])},\n"
                f"        moonSprite = {col(pl['moon_sprite'])},\n"
                f"    )\n")
    codec = "".join(f"    const val {k} = {v}\n" for k, v in CODEC.items())
    sprites = ", ".join(f"{ASTRO_PKG}.R.drawable.moon_{d:02d}" for d in range(MOON_DAYS))   # R alone = the radius here
    return f"""package com.analemmic.nightwatch.astro

// GENERATED by face/tools/gen_face.py (kotlin_spec). Do not edit by hand: change the face generator instead.
// Canvas units: the face is {W} x {W}, center {f(C)}, radius {f(R)}.

/** One of the face's palettes (interactive mode). fills: astronomical, nautical, civil, day; whiskers: sunrise/sunset,
 *  civil, nautical, astronomical. */
class Palette(
    val fills: IntArray, val whiskers: IntArray, val tick: Int, val noon: Int,
    val label: Int, val moon: Int, val tide: Int, val digits: Int, val date: Int, val scrubDate: Int,
    val moonSprite: Int,
)

/** The slots' wire format (see SlotCodec and gen_face.py CODEC). */
object Codec {{
{codec}}}

object FaceSpec {{
    const val W = {f(W)}f
    /** Dial angle = clock angle (local time T -> 15 * (T - 12)) + DIAL_ROT: {"midnight" if MIDNIGHT_TOP else "noon"} at the top. */
    const val DIAL_ROT = {DIAL_ROT}f
    const val C = {f(C)}f
    const val R = {f(R)}f
    const val DISC = {f(DISC)}f
    const val TICK_OUT_R = {f(TICK_OUT_R)}f
    const val TICK_MINOR_R = {f(TICK_MINOR_R)}f
    const val TICK_MAJOR_R = {f(TICK_MAJOR_R)}f
    const val WHITE = {col(WHITE)}
    const val AMBER = {col(AMBER)}
    /** Night (red, night vision) and day (sunrise -> sunset) palettes. */
{pal("NIGHT", NIGHT)}{pal("DAY", DAY)}    const val LABEL_SIZE = {f(LABEL_SIZE)}f
    /** Time labels sit inside the disc, centered at this radius on their line's axis. */
    const val LABEL_R = {f(LABEL_R)}f
    /** Pi Day (03.14) easter egg: amber line at PI_LINE_HOURS, capped by pi. */
    const val PI_LINE_HOURS = {f(PI_LINE_HOURS)}f
    const val PI_SIZE = {f(PI_SIZE)}f
    /** Easter-egg symbols sit at EGG_R (x R, the date's radius); their amber line ends at EGG_LINE_R. */
    const val EGG_R = {f(EGG_R)}f
    const val EGG_LINE_R = {f(EGG_LINE_R)}f
    const val SEASON_SIZE = {f(SEASON_SIZE)}f
    const val TIDE_DOT_R = {f(TIDE_DOT_R)}f
    const val TIDE_OFF = {f(TIDE_OFF)}f
    const val MOON_R = {f(MOON_R)}f
    /** The face's moon phase sprites (white), one per started day of the moon's age. */
    val MOON_SPRITES = intArrayOf({sprites})
    /** Center time digits (the scrubber shows the date here): font size and line offset from the center. */
    const val TIME_SIZE = {f(TIME_SIZE)}f
    const val TIME_DY = {f(TIME_DY)}f
    /** Bottom date (the scrubber shows the year here). */
    const val DATE_SIZE = {f(DATE_SIZE)}f
    /** The date (scrubber: the year) curves along this radius at the top; solar noon breaks around it within NOON_BREAK_DEG. */
    const val DATE_R = {f(DATE_R)}f
    const val NOON_BREAK_IN = {f(NOON_BREAK_IN)}f
    const val NOON_BREAK_OUT = {f(NOON_BREAK_OUT)}f
    const val NOON_BREAK_DEG = {f(NOON_BREAK_DEG)}f
    const val NOON_W = {f(NOON_W)}f
    /** The sun's rim arc (sunrise to sunset); sunrise/sunset lines; twilight edges (all black cuts but the ring). */
    const val SUN_RING_W = {f(SUN_RING_W)}f
    const val SUN_RING_R = {f(SUN_RING_R)}f
    const val SUN_LINE_W = {f(SUN_LINE_W)}f
    const val TWIL_W = {f(TWIL_W)}f
    /** The sun ring through civil and nautical twilight: the sun color at these brightness levels. */
    const val CIVIL_RING_LEVEL = {f(CIVIL_RING_LEVEL)}f
    const val NAUT_RING_LEVEL = {f(NAUT_RING_LEVEL)}f
}}
"""


def strings_xml():
    rows = [f'    <string name="slot_{cls}">Astro: {cls.removesuffix("Source").lower()}</string>' for _, cls, _ in SLOTS]
    rows += [f'    <string name="cfg_{PALETTE_CFG}">Palette</string>']
    rows += [f'    <string name="cfg_{i}">{label}</string>' for i, label, _ in PALETTE_MODES]
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!-- GENERATED by face/tools/gen_face.py. Do not edit by hand. -->\n'
            '<resources>\n    <string name="watch_face_name">Nightwatch</string>\n' + "\n".join(rows) + "\n</resources>\n")


def main():
    (RES / "raw" / "watchface.xml").write_text(watchface_xml())
    (RES / "values" / "strings.xml").write_text(strings_xml())
    face_dr, astro_dr = RES / "drawable-nodpi", ASTRO / "res" / "drawable-nodpi"
    face_dr.mkdir(parents=True, exist_ok=True)
    astro_dr.mkdir(parents=True, exist_ok=True)
    for old in face_dr.glob("moon_*.png"):
        old.unlink()
    sprite_colors = sorted({pl["moon_sprite"] for pl in (NIGHT, NIGHT_AMB, DAY, DAY_AMB)})
    for day in range(MOON_DAYS):
        for c in sprite_colors:
            moon_sprite(day, rgb(c)).save(face_dr / f"{moon_res(c, day)}.png")
        moon_sprite(day, rgb(WHITE)).save(astro_dr / f"moon_{day:02d}.png")   # the scrubber tints these by palette
    for old in face_dr.glob("tide_*.png"):   # tides are drawn dots now
        old.unlink()
    kt = ASTRO / "kotlin" / "com" / "analemmic" / "nightwatch" / "astro" / "FaceSpec.kt"
    kt.write_text(kotlin_spec())
    (ASTRO / "res" / "font").mkdir(parents=True, exist_ok=True)
    for ttf in ("jetbrains_mono.ttf", "jetbrains_mono_thin.ttf", "jetbrains_mono_extralight.ttf", f"{FONT_SYMBOLS}.ttf"):
        (ASTRO / "res" / "font" / ttf).write_bytes((RES / "font" / ttf).read_bytes())
    # preview.png (the picker thumbnail) is NOT generated: it is an emulator screenshot (CLAUDE.md "Screenshots").
    print(f"wrote watchface.xml, {len(sprite_colors) * MOON_DAYS} moon sprites, FaceSpec.kt")


if __name__ == "__main__":
    main()
