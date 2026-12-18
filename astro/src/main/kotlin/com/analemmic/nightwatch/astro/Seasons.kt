package com.analemmic.nightwatch.astro

import java.time.Duration
import java.time.Instant
import java.time.ZonedDateTime
import kotlin.math.cos
import kotlin.math.sin

/**
 * Equinoxes, solstices, and cross-quarter days: the instants the sun's apparent geocentric ecliptic longitude reaches
 * a multiple of 45 degrees. The longitude comes from VSOP87 truncated as in Meeus, Astronomical Algorithms, ch. 32
 * (Earth's heliocentric longitude, table 32.A) and ch. 25 (to apparent: FK5, nutation, aberration). Measured against
 * JPL Horizons for 2024-2030: within 10 seconds (SeasonsTest), far inside the face's HHMM.
 */
object Seasons {
    /** [sign]: the traditional astronomical sign shown for the event (owner 2026-11-27; gen_face SEASON_GLYPHS): the
     *  sign the sun enters at an equinox or solstice, the fixed sign it's halfway through at a cross-quarter (owner
     *  2026-12-18). Draw it with the bundled Noto Sans Symbols subset (R.font.noto_sans_symbols_seasons): the system
     *  would show these as emoji. [label]: the day table's name, hemisphere-agnostic. Each event's local date is
     *  always in [month], in every time zone. */
    enum class Event(val month: Int, val longitude: Double, val sign: String, val label: String) {
        FEBRUARY_CROSS_QUARTER(2, 315.0, "♒", "Feb x-quarter"),
        MARCH_EQUINOX(3, 0.0, "♈", "March equinox"),
        MAY_CROSS_QUARTER(5, 45.0, "♉", "May x-quarter"),
        JUNE_SOLSTICE(6, 90.0, "♋", "June solstice"),
        AUGUST_CROSS_QUARTER(8, 135.0, "♌", "Aug x-quarter"),
        SEPTEMBER_EQUINOX(9, 180.0, "♎", "Sep equinox"),
        NOVEMBER_CROSS_QUARTER(11, 225.0, "♏", "Nov x-quarter"),
        DECEMBER_SOLSTICE(12, 270.0, "♑", "Dec solstice");

        companion object {
            fun inMonth(month: Int) = entries.firstOrNull { it.month == month }
        }
    }

    /** TT - UT. ~69 s through the 2020s; a fixed value is fine at minute resolution. */
    private const val DELTA_T_SECONDS = 69L

    private const val J2000 = 2451545.0

    // Earth's heliocentric longitude, VSOP87 (Meeus table 32.A): per power of tau, terms (A, B, C) as A cos(B + C tau),
    // in 1e-8 radians.
    private val L = arrayOf(
        terms("175347046 0 0;3341656 4.6692568 6283.07585;34894 4.6261 12566.1517;3497 2.7441 5753.3849;" +
            "3418 2.8289 3.5231;3136 3.6277 77713.7715;2676 4.4181 7860.4194;2343 6.1352 3930.2097;" +
            "1324 0.7425 11506.7698;1273 2.0371 529.691;1199 1.1096 1577.3435;990 5.233 5884.927;902 2.045 26.298;" +
            "857 3.508 398.149;780 1.179 5223.694;753 2.533 5507.553;505 4.583 18849.228;492 4.205 775.523;" +
            "357 2.92 0.067;317 5.849 11790.629;284 1.899 796.298;271 0.315 10977.079;243 0.345 5486.778;" +
            "206 4.806 2544.314;205 1.869 5573.143;202 2.458 6069.777;156 0.833 213.299;132 3.411 2942.463;" +
            "126 1.083 20.775;115 0.645 0.98;103 0.636 4694.003;102 0.976 15720.839;102 4.267 7.114;99 6.21 2146.17;" +
            "98 0.68 155.42;86 5.98 161000.69;85 1.3 6275.96;85 3.67 71430.7;80 1.81 17260.15;79 3.04 12036.46;" +
            "75 1.76 5088.63;74 3.5 3154.69;74 4.68 801.82;70 0.83 9437.76;62 3.98 8827.39;61 1.82 7084.9;" +
            "57 2.78 6286.6;56 4.39 14143.5;56 3.47 6279.55;52 0.19 12139.55;52 1.33 1748.02;51 0.28 5856.48;" +
            "49 0.49 1194.45;41 5.37 8429.24;41 2.4 19651.05;39 6.17 10447.39;37 6.04 10213.29;37 2.57 1059.38;" +
            "36 1.71 2352.87;36 1.78 6812.77;33 0.59 17789.85;30 0.44 83996.85;30 2.74 1349.87;25 3.16 4690.48"),
        terms("628331966747 0 0;206059 2.678235 6283.07585;4303 2.6351 12566.1517;425 1.59 3.523;119 5.796 26.298;" +
            "109 2.966 1577.344;93 2.59 18849.23;72 1.14 529.69;68 1.87 398.15;67 4.41 5507.55;59 2.89 5223.69;" +
            "56 2.17 155.42;45 0.4 796.3;36 0.47 775.52;29 2.65 7.11;21 5.34 0.98;19 1.85 5486.78;19 4.97 213.3;" +
            "17 2.99 6275.96;16 0.03 2544.31;16 1.43 2146.17;15 1.21 10977.08;12 2.83 1748.02;12 3.26 5088.63;" +
            "12 5.27 1194.45;12 2.08 4694.0;11 0.77 553.57;10 1.3 6286.6;10 4.24 1349.87;9 2.7 242.73;" +
            "9 5.64 951.72;8 5.3 2352.87;6 2.65 9437.76;6 4.67 4690.48"),
        terms("52919 0 0;8720 1.0721 6283.0758;309 0.867 12566.152;27 0.05 3.52;16 5.19 26.3;16 3.68 155.42;" +
            "10 0.76 18849.23;9 2.06 77713.77;7 0.83 775.52;5 4.66 1577.34;4 1.03 7.11;4 3.44 5573.14;3 5.14 796.3;" +
            "3 6.05 5507.55;3 1.19 242.73;3 6.12 529.69;3 0.31 398.15;3 2.28 553.57;2 4.38 5223.69;2 3.75 0.98"),
        terms("289 5.844 6283.076;35 0 0;17 5.49 12566.15;3 5.2 155.42;1 4.72 3.52;1 5.3 18849.23;1 5.97 242.73"),
        terms("114 3.142 0;8 4.13 6283.08;1 3.84 12566.15"),
        terms("1 3.14 0"),
    )

    private fun terms(s: String) = s.split(";").map { t -> t.trim().split(" ").map { it.toDouble() }.toDoubleArray() }

    /** The sun's apparent geocentric ecliptic longitude (degrees, equinox of date) at Julian Ephemeris Day [jde]. */
    fun longitude(jde: Double): Double {
        val tau = (jde - J2000) / 365250.0
        var lRad = 0.0
        var p = 1.0
        for (series in L) {
            lRad += p * series.sumOf { (a, b, c) -> a * cos(b + c * tau) }
            p *= tau
        }
        val t = tau * 10   // Julian centuries
        val om = Math.toRadians(125.04452 - 1934.136261 * t)
        val ls = Math.toRadians(280.4665 + 36000.7698 * t)
        val lm = Math.toRadians(218.3165 + 481267.8813 * t)
        val nutation = -17.20 * sin(om) - 1.32 * sin(2 * ls) - 0.23 * sin(2 * lm) + 0.21 * sin(2 * om)   // arcsec
        val m = Math.toRadians(357.52911 + 35999.05029 * t)
        val e = 0.016708634
        val r = 1.000001018 * (1 - e * e) / (1 + e * cos(m + Math.toRadians(1.914602 * sin(m))))   // AU
        val geometric = Math.toDegrees(lRad / 1e8) + 180.0 - 0.09033 / 3600   // geocentric, FK5
        return ((geometric + (nutation - 20.4898 / r) / 3600) % 360 + 360) % 360
    }

    fun instant(event: Event, year: Int): Instant {
        // Start mid-month-ish (the 21st for an equinox/solstice, the 5th for a cross-quarter); Newton on the
        // longitude (the sun moves ~0.9856 deg/day) converges to well under a second in a few steps.
        val day = if (event.month % 3 == 0) 21 else 5
        var jde = julianDay(year, event.month, day)
        repeat(6) { jde -= wrap180(longitude(jde) - event.longitude) / 0.98565 }
        // JD 2440587.5 = 1970-01-01T00:00 UT.
        val ttMillis = ((jde - 2440587.5) * 86_400_000.0).toLong()
        return Instant.ofEpochMilli(ttMillis).minus(Duration.ofSeconds(DELTA_T_SECONDS))
    }

    /** The event falling on [now]'s local calendar date, if any, as a local time. */
    fun today(now: ZonedDateTime): Pair<Event, ZonedDateTime>? {
        val date = now.toLocalDate()
        val e = Event.inMonth(date.monthValue) ?: return null
        return instant(e, date.year).atZone(now.zone).takeIf { it.toLocalDate() == date }?.let { e to it }
    }

    private fun julianDay(year: Int, month: Int, day: Int): Double =
        java.time.LocalDate.of(year, month, day).toEpochDay() + 2440587.5

    private fun wrap180(x: Double) = ((x + 180.0) % 360.0 + 360.0) % 360.0 - 180.0
}
