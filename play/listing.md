# Google Play listing text

Source for the store listings: `python3 play/publish.py listing face|astro [--commit]` sends the short and full
descriptions below, the icon, and the feature graphic (no Console pasting). Limits: short description 80
characters, full description 4,000, release notes 500 per language. Plain words, Oxford comma; don't mention the equinox/solstice line.

Assets in this folder: icons `nightwatch-icon-512.png` (make_icon.py) and `companion-icon-512.png`; feature graphics
`nightwatch-feature-1024x500.png` and `companion-feature-1024x500.png` (make_feature.py); Wear OS screenshots in
`screenshots/` (simulated location). Play requires the words "Wear OS" in each full description. Privacy policy: https://analemmic.com/nightwatch/privacy.html

---

## Nightwatch (watch face): `com.analemmic.nightwatch.face`

### Short description
```
A 24-hour watch face: the sun, moon, and tides at a glance.
```

### Full description
```
Nightwatch shows your whole day on one 24-hour dial, with midnight at the top and noon at the bottom.

• Time: a 24-hour hand and a minute hand, with the time in large digits
• Sun: an arc around the edge shows when the sun is up and dims through twilight, with daylight and twilight shading, sunrise and sunset times, and solar noon
• Moon: an arc shows when the moon is up, with its current phase
• Tides: dots mark high and low tide at the nearest tide gauge
• Day and night: switches at sunrise and sunset; night mode is all red to save your night vision. Or choose Day or Night in the face's settings.
• Any day: tap the center and turn the crown to see other days, then tap again for the day's times, including tide heights

Private: everything is calculated on your watch, and nothing leaves it. No accounts, ads, or tracking.

Requires the free Nightwatch Companion app, which does the calculations. Install both, open the companion once to allow location, then choose Nightwatch as your watch face. Without location access, Nightwatch uses your time zone's main city.

Needs Wear OS 6 or later.

Times are calculated estimates and are not suitable for navigation.

Open source: github.com/analemmic/nightwatch
```

### Release notes: first test release
```
<en-US>
First test release of Nightwatch, a 24-hour watch face showing the sun, moon, and tides at a glance.
Install Nightwatch Companion too: it calculates the times on your watch. Then allow location (or it uses your time zone's main city).
Tap the center to browse other days. Times are estimates, not for navigation.
</en-US>
```

### Release notes: version 2 (1.1.0), closed test
```
<en-US>
A cleaner face that's easier to read at a glance: the minutes are a thin arc around the edge instead of a hand, the hour hand is longer and bolder, and solar noon is a quiet dark line. Near noon the hour hand steps around the date.
</en-US>
```

### Release notes: version 3 (1.2.0), closed test
```
<en-US>
The ring around the edge is now the sun: it runs from sunrise to sunset, like the moon's arc inside, and dims through twilight. A thin minute hand joins the hour hand, and the date is larger. Sunrise, sunset, and the twilight bands are marked with dark lines, and ambient mode shows a short mark at sunrise and sunset. At night the moon is red, to save your night vision.
</en-US>
```

### Release notes: version 4 (1.3.0), closed test
```
<en-US>
Midnight is now at the top, like classic 24-hour watches, with noon at the bottom. The hour ticks are one color, so they stay easy to see over the daylight and twilight shading. The night date is a brighter red, easier to read in ambient mode, where the sunrise and sunset marks are now as bold as the sun's ring.
</en-US>
```

---

## Nightwatch Companion: `com.analemmic.nightwatch.astro`

### Short description
```
Calculates sun, moon, and tide times for the Nightwatch watch face.
```

### Full description
```
Nightwatch Companion is a Wear OS app that does the astronomy for the Nightwatch watch face. It calculates sunrise, sunset, twilight, moonrise and moonset, moon phase, and high and low tides on your watch, and provides them to the face as complications.

• Works offline, worldwide, with tide predictions from about 2,800 tide gauges
• Private: your location never leaves your watch. No network access, accounts, ads, or tracking.
• "Allow all the time" location keeps the times right when you travel. Without location access, it uses your time zone's main city.
• Also opens the day browser and the table of the day's times from the watch face

Install it together with the Nightwatch watch face. Needs Wear OS 6 or later.

Times are calculated estimates and are not suitable for navigation.

Open source: github.com/analemmic/nightwatch
```

### Release notes: first test release
```
<en-US>
First test release of Nightwatch Companion. It calculates sunrise, sunset, twilight, moon, and tide times on your watch for the Nightwatch watch face. Nothing leaves your watch.
Open it once to allow location (or it uses your time zone's main city). Times are estimates, not for navigation.
</en-US>
```

### Release notes: version 2 (1.1.0), closed test
```
<en-US>
Clearer setup: the location explanation and the Allow button are on the first screen, with Continue/Done to return and a Location settings link to change or turn off access. The crown now scrolls setup and the licenses.
</en-US>
```

### Release notes: version 3 (1.2.0), closed test
```
<en-US>
The day browser matches the face's cleaner look, and its date turns red at night. Updated libraries, including a security fix.
</en-US>
```

### Release notes: version 4 (1.3.0), closed test
```
<en-US>
The day browser matches the face's new design: the sun is an arc around the edge, from sunrise to sunset, and the moon is red at night. Tapping the face's center always opens the browser on today. In the day table, the moon phase now sits at its time, and the season names are shorter. On days the moon never rises (far north or south), the moon phase is hidden.
</en-US>
```

### Release notes: version 5 (1.4.0), closed test
```
<en-US>
The day browser follows the face: midnight at the top, and hour ticks that stay easy to see over the daylight shading.
</en-US>
```
