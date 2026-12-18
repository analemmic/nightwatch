# Why Nightwatch is the way it is

Goals, values, and constraints, so changes don't undo something on purpose. The current spec is CLAUDE.md and the code.

## Goals
- **The whole day at a glance.** A 24-hour dial with midnight at the top shows where you are between sunrise and sunset,
  how much light is left, when the moon is up, and when the tide turns.
- **Show what people see on the ground.** True sunrise and sunset (upper limb plus refraction, as weather apps), each
  twilight level on its own, events where they happen on the clock rather than where they are in the sky.
- **Enough is enough.** The face is at its sweet spot. New detail goes in the day table, not on the dial.

## Values
- **Night vision first.** At night everything is red or a muted warm gray on black; nothing is white. By day the
  face is colorful and legible, with each twilight level told apart by hue.
- **Calm.** Thin type, quiet lines, stepped fills. No gradients, wave curves, starfields, or translucency (thin
  translucent strokes dither in ambient; dimmer steps are opaque, pre-dimmed colors).
- **The hands stand out.** Only the hands are bright white by day; nothing else may be mistaken for them.
- **Sleek over explanatory.** No on-face indicators for guesses, sources, or modes. Easter eggs are unadvertised and
  carry no time labels (nothing may crowd the big digits): an amber line at the moment, capped on the rim by an amber
  symbol where a tick would be. Equinoxes and solstices get their astronomical signs, and the cross-quarters
  (2026-12-18) the fixed sign the sun is halfway through, named by month ("Feb x-quarter") to stay hemisphere-agnostic; Pi Day (only where dates read
  MM.DD) gets a pi at 01:59. The day table names them, with the same symbols.
- **Private and offline.** Everything is computed on the watch; no data leaves it. No network, accounts, or analytics.
- **Honest numbers.** Predictions are approximate and labeled "not for navigation". Fast paths are tested against
  slow reference implementations; accuracy claims are measured, never guessed.
- **Pen name.** The project publishes as Analemmic. No real name in the repo, builds, or public history.

## Platform constraints
- **Watch Face Format.** Required for faces on current Wear OS. WFF is XML only: no code, no location, no sun data.
- **A companion app feeds the face** through hidden RANGED_VALUE complication slots, the only way to get computed
  numbers into a WFF face. Data is packed by one codec whose constants gen_face.py owns and generates for both sides.
  Every slot must look like our encoding, because the system sometimes feeds placeholder values while the face
  reloads; anything else is treated as absent.
- **The scrubber redraws the face in Kotlin.** WFF renders only as the watch face, and the face's crown belongs to
  the system. The scrubber mirrors gen_face.py through the generated FaceSpec to stay in step.
- **Always-on runs on the main CPU.** The low-power chip rejects every WFF layout on this watch's firmware, and WFF
  can only offload 12-hour hands (the chip supports 24-hour; the runtime doesn't). The 24-hour hour hand is
  non-negotiable on the interactive face. Re-test after system updates: notes/ambient-offload.md.

## Design rules
- **The sun is an arc on the rim, the moon an arc on the disc**, each from rise to set (2026-12-06). The sun's is
  twice as thick, so the two read apart at night in one red, and it continues through civil and nautical twilight at
  the same width, dimmer each step (brightness, not width or dots: distinct beats visible). Ambient keeps both arcs, so
  twilight shows there too.
- **Sunrise and sunset are bold black cuts; twilight edges are hairline cuts.** Twilight shows as fills, the cuts
  separate them; solar noon's line sits between in weight. All black, so no lit lines; none in ambient, where a short
  dash in each time's place marks sunrise and sunset. Exact times are in the day table.
- **Times sit inside the disc** at the root of their line, on black, so the sky stays clean.
- **Midnight at the top** (2026-12-13), like classic 24-hour watches; noon at the bottom. Noon at the top came first;
  the orientation is one constant (DIAL_ROT), kept switchable so it can become a setting.
- **The date curves along the rim at the top.** The bottom belongs to the system's media and notification icons.
- **Solar noon is a thin black cut through the sky fill** to the edge, interactive only: it anchors the dial's
  symmetry without adding a lit line, and breaks around the date.
- **Few lines, for glanceability.** One long, bold 24-hour hand, and a thin (3 px) full-length minute hand over it,
  both outlined in black (2026-12-06: once the sun ring and black cuts cleared the dial; a short minute hand, a rim ball, and a
  minute sweep came and went before). Both break around the date, which sits between the moon and sun arcs.
- **The moon is a thin arc while it's up**, with its phase drawn at the transit; no phase on a day it never rises
  (high latitudes), on the face and in the day table alike. **Tides are dots**: high outside the
  moon ring, low inside.
- **Ticks are one color** per palette (red at night, near-white by day), over black or the sky fills, in both modes
  (2026-12-13: black ticks inside the sky vanished against the sun ring).
- **Date order follows the user's preference**, not a locale list.

## Behavior
- **The night runs noon to noon.** After noon the face shows tonight's dusk and tomorrow's dawn; before noon, last
  night's dusk and today's dawn. Polar cases follow from each level independently: full rings, no lines, one-sided days.
- **Tides from an on-device harmonic model** (TICON-4): offline and worldwide. Nearest gauge or nothing. Heights read
  like local tide tables: MLLW for US gauges, LAT elsewhere; feet or meters by locale.
- **Location never blocks.** A recent fix, else the saved one, else the time zone's main city, answered instantly;
  fresh fixes arrive in the background. A wrong-gauge tide from a time-zone guess is acceptable.
- **One setting: Palette (Auto, Day, or Night).** Auto is the point; the override is for night vision at noon or
  legibility at night. Everything else is fixed in code.
- **The scrubber always opens on today**, with a haptic notch there, and its palette follows what your eyes need
  right now, not the date shown.
- **Fast enough to scrub.** A day must compute in a frame or two on the watch.
- **Light on battery.** Nothing runs in the background beyond the 15-minute complication requests.
