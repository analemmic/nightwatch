package com.analemmic.nightwatch.astro

import com.analemmic.nightwatch.astro.Seasons.Event.DECEMBER_SOLSTICE
import com.analemmic.nightwatch.astro.Seasons.Event.JUNE_SOLSTICE
import com.analemmic.nightwatch.astro.Seasons.Event.MARCH_EQUINOX
import com.analemmic.nightwatch.astro.Seasons.Event.SEPTEMBER_EQUINOX
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.ZonedDateTime
import kotlin.math.abs

class SeasonsTest {
    /** Published UTC times (to the minute). The face shows HHMM, so within 2 minutes is the bar. */
    @Test fun matchesPublishedTimes() {
        val known = listOf(
            Triple(MARCH_EQUINOX, 2024, "2024-03-20T03:06:00Z"), Triple(JUNE_SOLSTICE, 2024, "2024-06-20T20:51:00Z"),
            Triple(SEPTEMBER_EQUINOX, 2024, "2024-09-22T12:44:00Z"), Triple(DECEMBER_SOLSTICE, 2024, "2024-12-21T09:20:00Z"),
            Triple(MARCH_EQUINOX, 2025, "2025-03-20T09:01:00Z"), Triple(JUNE_SOLSTICE, 2025, "2025-06-21T02:42:00Z"),
            Triple(SEPTEMBER_EQUINOX, 2025, "2025-09-22T18:19:00Z"), Triple(DECEMBER_SOLSTICE, 2025, "2025-12-21T15:03:00Z"),
        )
        for ((e, y, iso) in known) {
            val got = Seasons.instant(e, y)
            val diff = abs(Duration.between(Instant.parse(iso), got).toSeconds())
            println("$e $y: computed $got, published $iso, diff ${diff}s")
            assertTrue("$e $y off by ${diff}s", diff <= 120)
        }
    }

    /** JPL Horizons (ssd.jpl.nasa.gov/api/horizons.api, 2026-12-18): the Sun's apparent geocentric ecliptic longitude
     *  of date (quantity 31) seen from the geocenter, hourly, interpolated to each 45-degree crossing (UT). Every
     *  equinox, solstice, and cross-quarter 2024-2030, as "longitude:UT". Measured worst case: ~10 s. */
    @Test fun matchesJplHorizons() {
        val ref = listOf(
            "315:2024-02-04T08:27:08", "0:2024-03-20T03:06:25", "45:2024-05-05T00:10:06", "90:2024-06-20T20:51:00",
            "135:2024-08-07T00:09:17", "180:2024-09-22T12:43:40", "225:2024-11-06T22:20:05", "270:2024-12-21T09:20:35",
            "315:2025-02-03T14:10:29", "0:2025-03-20T09:01:30", "45:2025-05-05T05:57:12", "90:2025-06-21T02:42:16",
            "135:2025-08-07T05:51:35", "180:2025-09-22T18:19:21", "225:2025-11-07T04:04:03", "270:2025-12-21T15:03:06",
            "315:2026-02-03T20:02:09", "0:2026-03-20T14:45:58", "45:2026-05-05T11:48:44", "90:2026-06-21T08:24:31",
            "135:2026-08-07T11:42:45", "180:2026-09-23T00:05:14", "225:2026-11-07T09:52:05", "270:2026-12-21T20:50:15",
            "315:2027-02-04T01:46:19", "0:2027-03-20T20:24:42", "45:2027-05-05T17:25:12", "90:2027-06-21T14:10:51",
            "135:2027-08-07T17:26:47", "180:2027-09-23T06:01:43", "225:2027-11-07T15:38:34", "270:2027-12-22T02:42:10",
            "315:2028-02-04T07:31:15", "0:2028-03-20T02:17:09", "45:2028-05-04T23:12:12", "90:2028-06-20T20:02:01",
            "135:2028-08-06T23:21:10", "180:2028-09-22T11:45:19", "225:2028-11-06T21:27:16", "270:2028-12-21T08:19:40",
            "315:2029-02-03T13:20:47", "0:2029-03-20T08:01:59", "45:2029-05-05T05:07:45", "90:2029-06-21T01:48:18",
            "135:2029-08-07T05:11:45", "180:2029-09-22T17:38:30", "225:2029-11-07T03:16:46", "270:2029-12-21T14:14:07",
            "315:2030-02-03T19:08:29", "0:2030-03-20T13:52:06", "45:2030-05-05T10:46:19", "90:2030-06-21T07:31:19",
            "135:2030-08-07T10:47:20", "180:2030-09-22T23:26:53", "225:2030-11-07T09:08:44", "270:2030-12-21T20:09:38",
        )
        var worst = 0L
        for (r in ref) {
            val (lon, iso) = r.split(":", limit = 2)
            val e = Seasons.Event.entries.single { it.longitude == lon.toDouble() }
            val want = Instant.parse(iso + "Z")
            val got = Seasons.instant(e, want.atZone(ZoneId.of("UTC")).year)
            val diff = abs(Duration.between(want, got).toSeconds())
            worst = maxOf(worst, diff)
            assertTrue("$e $want: computed $got, off by ${diff}s", diff <= 60)
        }
        println("Horizons: ${ref.size} events, worst ${worst}s")
    }

    @Test fun crossQuarterOnItsLocalDay() {
        val ny = ZoneId.of("America/New_York")
        val feb = Seasons.instant(Seasons.Event.FEBRUARY_CROSS_QUARTER, 2026).atZone(ny)   // 2026-02-03 15:02 EST
        assertEquals(Seasons.Event.FEBRUARY_CROSS_QUARTER, Seasons.today(feb.withHour(9))?.first)
        assertEquals("\u2652", Seasons.today(feb)?.first?.sign)
        assertNull(Seasons.today(feb.plusDays(1)))
    }

    @Test fun todayUsesLocalDate() {
        val ny = ZoneId.of("America/New_York")
        val june = Seasons.instant(JUNE_SOLSTICE, 2026).atZone(ny)
        val hit = Seasons.today(june.withHour(23).withMinute(30))
        assertEquals(JUNE_SOLSTICE, hit?.first)
        assertNull(Seasons.today(june.plusDays(1)))
        assertNull(Seasons.today(ZonedDateTime.of(2026, 11, 23, 12, 0, 0, 0, ny)))
        println("2026 events (New York): " + Seasons.Event.entries.map { Seasons.instant(it, 2026).atZone(ny) })
    }

    @Test fun snapshotCarriesSeasonAngle() {
        val ny = ZoneId.of("America/New_York")
        val t = Seasons.instant(DECEMBER_SOLSTICE, 2026).atZone(ny)
        val s = Astro.compute(40.71, -74.01, t.withHour(12).withMinute(0))
        assertEquals(Astro.clockAngle(t), s.season, 0.001f)
        assertEquals(ABSENT, Astro.compute(40.71, -74.01, t.plusDays(2)).season, 0f)
    }
}
