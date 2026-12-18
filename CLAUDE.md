# Nightwatch: Wear OS 24-hour sun, moon, and tide watch face + companion app

Published as **Analemmic** (pen name: no real name anywhere in the repo, builds, or pushed history). MIT; free Google
Play release in progress (see Releasing). Read DECISIONS.md before changing the design: the owner settled it deliberately.
The face is feature-complete; new detail goes in the day table.

## Layout
- `face/`: Watch Face Format, no code. `face/tools/gen_face.py` generates `res/raw/watchface.xml`, the sprites, and
  the companion's `FaceSpec.kt` (geometry, palettes, codec). It is the source of truth for every size and color.
  Never edit generated files. Smoke test: `python3 face/tools/test_gen_face.py`.
- `astro/`: companion app (`com.analemmic.nightwatch.astro`).
  - `Astro.kt` sky snapshot; `Tides.kt` harmonic tides (TICON-4: `tools/build_tides.py` -> `res/raw/tide_stations.bin`,
    coordinates + a US flag per gauge, no names;
    then rebuild datums: `NW_BUILD_DATUMS=1 ./gradlew :astro:testDebugUnitTest --tests '*BuildTideDatums*'`, ~3 min;
    TideDatumsTest fails if stale); `Seasons.kt`.
  - `Sources.kt` 7 complication sources + snapshot cache; `SlotCodec.kt` wire format.
  - `Sky.kt` location/time (or debug simulation), gauge choice; `TzCenters.kt` time-zone backup location
    (`tools/build_tz.py` -> `res/raw/tz_centers.txt`).
  - `ScrubberActivity`/`ScrubberView` day scrubber; `TableActivity`/`DayTable` day table; `SetupActivity` location
    disclosure + permission, Continue/Done back to its opener, Location settings, licenses; `BootReceiver` refresh on boot/update/locale/time zone; `Palettes.kt` palette setting.
  - Tests: `./gradlew :astro:testDebugUnitTest` (reference implementations in `src/test/.../Reference.kt`).
- `docs/`: website (GitHub Pages, main /docs, https://analemmic.com/nightwatch/). `privacy.html` mirrors PRIVACY.md;
  `license.html` mirrors licenses/NOTICE.txt. Screenshots use a simulated location (never the owner's) with the
  notification dot painted out.
- User-facing text: plain, short, Oxford comma. Don't mention the equinox/solstice line anywhere public.

## Data path (face <- companion)
The companion publishes 7 RANGED_VALUE complications; the face decodes each into `<Reference>`s once.

| slot | source | min (-1000 - lo) | value | max (1000 + hi) |
|---|---|---|---|---|
| 1 | SunSource | sunrise edge | solar noon | sunset edge |
| 2-4 | Civil/Nautical/AstroSource | dawn edge | 0 | dusk edge |
| 5 | MoonSource | moonrise edge | transit | moonset edge |
| 6 | TideSource | t0 * 1440 + t1 | count * 2 + first-is-high | t2 * 1440 + t3 |
| 7 | ExtrasSource | t4 + 1440 * date-is-day-first | equinox/solstice | moon age * 100 |

Edge = round((clock angle + 180) * 4) + 3000 for a real event (else a noon-window boundary); 6500 = none. Tide times
are minutes after local midnight. Anything not shaped like this decodes as ABSENT (-999); the face hides values
below -500. Slot 8 is free.
- Slots bind by POSITION and the runtime remembers: after changing SLOTS or renaming a source,
  `adb uninstall com.analemmic.nightwatch.face` and install fresh. Inspect:
  `adb shell dumpsys activity service com.google.wear.watchface.runtime`.
- Sources update every 900 s; `Refresh.all` re-requests on boot, update, locale/time zone change, or a move.
- Location: recent fix, else saved, else the time zone's city (also when the saved fix is > 1000 km from the zone's
  city and its own nearest city has a different UTC offset). Tides follow it.

## Dial
Midnight at the top (owner 2026-12-13; noon was). Clock angle = 15 * (T - 12) for local time T (noon = 0): all the
companion computes and sends. Dial angle = clock angle + `DIAL_ROT` (180; 0 = noon at the top), applied only by the
face's decoding (gen_face `dial`, `dial_of_hours`) and the scrubber (`Snapshot.onDial`), always as an expression so it
can become a face setting. Date, hand breaks, preview split: screen-fixed. Canvas 450, R 225.
- Palettes NIGHT/DAY from the Palette setting (`[CONFIGURATION.palette]`); Auto = day from sunrise to sunset (no
  data = night). Ambient = same palette pre-dimmed, never alpha. Each element is built per palette in two masked
  groups; the editor's Auto preview (frozen clock at PREVIEW_TIME) shows night left, day right.
- Center tap launches activity alias ScrubberAuto/Day/Night: that's how the scrubber learns the setting.
- Interactive: sky fills cut by black lines (sunrise/sunset bold, solar noon medium and broken around the curved
  date at the top (between the moon and sun arcs), twilight edges hairline), HHMM sunrise/sunset labels inside the disc. Always: the sun arc on the rim
  (sunrise to sunset, 4 px, twice the moon's; then civil and nautical twilight at 65% and 30% brightness, cut by the
  sunrise/sunset and civil/nautical lines), 24 ticks, center disc with HH over MM, moon arc with phase sprite at
  transit (red at night; none on a day the moon never rises), tide dots, a long 24-hour hour hand and a thin
  full-length minute hand over it (both outlined in black). Ambient: no fills or lines; a short dash in each sunrise/sunset
  label's place.
- Fonts: JetBrains Mono Thin; ExtraLight for time labels and the date; Regular for NO DATA; an 8-glyph Noto Sans
  Symbols subset (`noto_sans_symbols_seasons.ttf`, OFL) for the equinox/solstice and cross-quarter signs (the system shows them as emoji).
- Easter eggs (never mention them publicly), interactive only, no time labels: an amber line at the exact moment,
  capped by an amber symbol at the date's radius (EGG_R), drawn over the hour hand. Equinoxes/solstices: the astronomical
  sign by local month (♈ ♋ ♎ ♑); cross-quarters (sun at 315/45/135/225°): the fixed sign it's halfway
  through (♒ ♉ ♌ ♏; table: "Feb x-quarter"). All eight from one VSOP87 solver (`Seasons.kt`), tested against JPL
  Horizons. Pi Day (03.14, MM.DD date order only): π, line at 01:59. The day
  browser and the day table show the same symbols. Previews: `NW_FORCE_PI_DAY=1` or `NW_FORCE_SEASON_MONTH=2|3|5|6|8|9|11|12`
  before `python3 face/tools/gen_face.py` (test builds only; regenerate without them before committing), plus a
  simulated event day for the season line.
- Corner cases: each twilight level independent; the night is the noon-to-noon window; a missing moonrise/set is
  taken from up to 3 days back. Known, accepted: at high latitudes a sunrise/sunset label can touch the big digits.

## Companion screens
- Scrubber: opens on today (setup on top if location isn't granted). Crown = days, with a stronger notch and hold on
  today. Center date: white by day, red at night (the face's digit red). Palette = face setting (last alias, `Palettes.mode`); Auto judged by right now, not the date shown. Center
  tap -> day table; swipe right exits; finishes when stopped.
- Day table: events in time order (emoji | HH:MM | label); tides as "Hi tide +11.7′" / "Lo tide −0.6m" above chart
  datum (`TideDatums.kt`); feet for US-unit locales. Night: red color filter, except the easter-egg rows (amber day and night, the face's symbols). Tap closes; last row opens setup.
- Table and setup (`ChildActivity`): leaving the app from them (crown, timeout) closes the whole app, so the face's
  center tap always opens the scrubber on today; closing them (tap, swipe, Done) returns to the screen below.

## Ops (Mac, watch on Wi-Fi debugging; run gradle/adb via `zsh -lc` for ANDROID_HOME/JAVA_HOME)
- Build: `python3 face/tools/gen_face.py && ./gradlew :face:assembleDebug :astro:assembleDebug`; `adb install -r`
  each APK. Activate: `adb shell am broadcast -a com.google.android.wearable.app.DEBUG_SURFACE --es operation
  set-watchface --es watchFaceId com.analemmic.nightwatch.face`.
- After a fresh companion install: `adb shell pm grant com.analemmic.nightwatch.astro
  android.permission.ACCESS_COARSE_LOCATION` (+ ACCESS_BACKGROUND_LOCATION).
- Simulation (debug builds): `adb shell am broadcast -n com.analemmic.nightwatch.astro/.RefreshReceiver --es lat ..
  --es lon .. [--es at '2026-12-21T13:00+01:00[Europe/Oslo]']`; undo with `--ez clear true`. Change the watch's time
  zone with `adb shell service call alarm 3 s16 <Zone>`; restore it and clear the simulation afterwards.
- Screenshots at a chosen local hour (no root, so the clock can't be set): set the watch zone to one whose local time
  is that hour now, then simulate the place with `--es at` = now in that zone's clock but the place's offset and zone
  (e.g. St. John's afternoon from `Europe/Athens` around 12:00 UTC). Send the simulation twice ~30 s apart: the zone
  change's own refresh can land after the first one.
- Logs: `adb logcat | grep -E "NightwatchAstro|DWF"`. Screenshot: `adb exec-out screencap -p > shot.png`. Use
  KEYCODE_BACK (HOME toggles the launcher). Buzz the owner: `adb shell cmd vibrator_manager synced oneshot 300`.
- Git: repo config commits as Analemmic with the GitHub noreply address. Two public branches: `dev` (the default:
  all work lands here) and `main` (= exactly what's on Play; GitHub must match what Play reviews). Merge `dev` into
  `main` only together with a Play upload, and tag it locally (`play-internal-1`, `play-closed-2`). A pre-push hook
  allows only these two branches.
- Emulators for visual work (owner: saves the watch's battery): AVDs `nw41` (408 px, = the owner's 41 mm Pixel
  Watch 3) and `nw45` (456 px, 45 mm), Wear OS 6.0 image (the 7.0 image hangs on this Mac). One at a time; unplug its
  virtual charger (`adb emu power ac off`, `adb shell dumpsys battery unplug`). The physical watch is for hardware-only
  checks (ambient offload, Play installs, real location, battery).
- Screenshots to refresh after a visual change (emulator, simulated location, never the owner's): the face picker
  thumbnail `face/src/main/res/drawable-nodpi/preview.png` (= `docs/img/day-full.png`), the website's `docs/img/`,
  and the Play listing's `play/screenshots/`. The editor's style previews render live from the face: nothing to update.
- Verify visual changes with screenshots (emulator first); never present guessed numbers as computed. A change that
  touches both apps (face + day browser/table) needs BOTH APKs reinstalled before the screenshots.

## Releasing (Google Play: personal account "Analemmic", free, Wear OS-only tracks)
- Status (2026-12-13): face 4 (1.3.0) and companion 5 (1.4.0) sent for review on the closed tests (`play-closed-5`;
  midnight at the top), with both listings (descriptions, icon, feature graphics, screenshots). Next: 12+ testers opted in for
  14 days in a row (https://analemmic.com/nightwatch/#get-it; group nightwatch-dev-testers@googlegroups.com, owner
  approves joins), then apply for production access in the Console, promote both, and cross-link the listings.
- Each release: bump `versionCode`/`versionName` of the changed app; `python3 face/tools/gen_face.py`; both test
  suites; `./gradlew :face:bundleRelease :astro:bundleRelease` (upload key `../nightwatch-upload.jks` + git-ignored
  `keystore.properties`; never in git); check the bundles for the real name (`unzip -p X.aab | strings | grep -iE
  "$REAL_NAME"`, REAL_NAME set only in the shell; the tide database carries no gauge names); refresh the
  screenshots; notes in `play/listing.md` (500 characters max, no easter eggs); `python3 play/publish.py release
  face|astro --bundle .. --name '2 (1.1.0)' --notes .. [--screenshots play/screenshots --glob 'face-*.png']` (a dry
  run Google validates), then again with `--commit` (sends for review); if the descriptions, icon, or feature
  graphic changed, `python3 play/publish.py listing face|astro` (dry run, then `--commit`); push `dev`, fast-forward `main` to it, and tag
  `play-closed-N` locally. `python3 play/publish.py status` lists every track (read-only).
- publish.py auth, no key file: service account `play-publisher` in the Analemmic Cloud project, impersonated by the
  owner's gcloud configuration `analemmic` (dev@analemmic.com). Play permissions: testing tracks, testers, store
  listing; not production yet. Everything on the store listing goes through the API: never
  hand the owner listing text, icons, feature graphics, or screenshots to paste (`listing` sends the descriptions from
  listing.md, the icon, and the feature graphic, skipping what's already live). Console-only (no API): app creation,
  content forms, declarations (background location: done, with a demo video), the Wear OS review opt-in, production
  access. Console walkthrough:
  `play/companion-release.md`.
- Lessons: add the Wear OS form factor (dedicated tracks) before any upload; after the first closed release, opt in
  to the Wear OS review (Advanced settings -> Form factors), or the store says "not compatible" on every watch;
  WFF stays v4 (test_gen_face.py guards it); testers are per app and per track; Play-signed and sideloaded builds
  can't replace each other (uninstall; reinstall the face after the companion).
- CI later: GitHub environment `play` (main only) holds `UPLOAD_KEYSTORE_BASE64`, `UPLOAD_KEYSTORE_PASSWORD`, and
  variable `UPLOAD_KEY_ALIAS` = `upload`; authenticate to Play with Workload Identity Federation (no stored key).
