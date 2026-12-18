package com.analemmic.nightwatch.astro

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.time.ZonedDateTime

class DayTableTest {
    private val stations = File("src/main/res/raw/tide_stations.bin").inputStream().use { Tides.parse(it) }

    @Test
    fun newYorkNov23() {
        val now = ZonedDateTime.parse("2026-11-23T16:45:00-05:00[America/New_York]")
        val rows = DayTable.rows(40.71, -74.01, now, Tides.nearest(stations, 40.71, -74.01))
        rows.forEach { println("TABLE ${it.emoji} ${it.label} ${it.time ?: ""}") }
        val timed = rows.filter { it.time != null }
        assertEquals("time order", timed.map { it.minute }.sorted(), timed.map { it.minute })
        val labels = timed.map { it.label }
        for (l in listOf("Astro dawn", "Nautical dawn", "Civil dawn", "Sunrise", "Solar noon", "Sunset",
                         "Civil dusk", "Nautical dusk", "Astro dusk", "Moonrise", "Moonset")) assertTrue(l, l in labels)
        assertEquals("15:29", timed.first { it.label == "Moonrise" }.time) // as in MoonClockTest
        assertTrue("tides", labels.count { Regex("^(Hi|Lo) tide [+\u2212]\\d+\\.\\d(m|\u2032)$").matches(it) } >= 3)
        // Phase sits on the moon's transit, ~halfway between moonrise (15:29) and next moonset (07:05): ~23:20.
        val transit = timed.single { it.label.startsWith("Full moon") || it.label.startsWith("Waxing gibbous") }
        assertTrue("transit ${transit.time}", transit.minute in (22 * 60 + 30)..(24 * 60 - 1))
    }

    @Test
    fun phaseSortsByTransitTime() {
        // St. John's, 5 Dec 2026: the moon transits mid-morning (09:04), so the phase row sits among the day's events.
        val now = ZonedDateTime.parse("2026-12-05T15:00:00-03:30[America/St_Johns]")
        val timed = DayTable.rows(47.5615, -52.7126, now, Tides.nearest(stations, 47.5615, -52.7126)).filter { it.time != null }
        assertEquals("time order", timed.map { it.minute }.sorted(), timed.map { it.minute })
        val i = timed.indexOfFirst { it.label == "Waning crescent" }
        assertTrue("phase row present", i >= 0)
        assertTrue("phase not last", i < timed.size - 1)
    }

    @Test
    fun noPhaseWhenTheMoonNeverRises() {
        // Tromsø, 21 Jun 2027: the full moon stays below the horizon all day (midsummer, 69.6 N). No phase row, no
        // face marker; the day table says the moon is down instead.
        val now = ZonedDateTime.parse("2027-06-21T13:00:00+02:00[Europe/Oslo]")
        val rows = DayTable.rows(69.65, 18.96, now, null)
        val phases = setOf("New moon", "Waxing crescent", "First quarter", "Waxing gibbous", "Full moon",
            "Waning gibbous", "Last quarter", "Waning crescent")
        assertTrue("no phase row: ${rows.map { it.label }}", rows.none { it.label in phases })
        assertTrue("moon down note", rows.any { it.label == "Moon down all day" })
        assertEquals(ABSENT, Astro.transitAngle(69.65, 18.96, now), 0f)
        // Same day at a mid latitude: the marker and the phase row are there.
        val ny = ZonedDateTime.parse("2027-06-21T13:00:00-04:00[America/New_York]")
        assertTrue(Astro.transitAngle(40.71, -74.01, ny) > -500f)
        assertTrue(DayTable.rows(40.71, -74.01, ny, null).any { it.label in phases })
    }

    @Test
    fun tideHeightFormat() {
        assertEquals("+1.2m", DayTable.tideHeight(1.23, feet = false))
        assertEquals("\u22120.6m", DayTable.tideHeight(-0.61, feet = false))
        assertEquals("+4.0\u2032", DayTable.tideHeight(1.22, feet = true))
        assertEquals("+0.0m", DayTable.tideHeight(-0.04, feet = false))
    }

    @Test
    fun transitMatchesMaxAltitude() {
        val day = ZonedDateTime.parse("2026-11-23T00:00:00-05:00[America/New_York]")
        val t = DayTable.moonTransit(40.71, -74.01, day)!!
        fun alt(z: ZonedDateTime) = org.shredzone.commons.suncalc.MoonPosition.compute().on(z).at(40.71, -74.01).execute().altitude
        assertTrue(alt(t) >= alt(t.minusMinutes(20)) && alt(t) >= alt(t.plusMinutes(20)))
    }

    @Test
    fun solsticeRowOnTheDay() {
        val rows = DayTable.rows(40.71, -74.01, ZonedDateTime.parse("2026-12-21T12:00:00-05:00[America/New_York]"), null)
        assertTrue(rows.any { it.label == "Dec solstice" && it.emoji == "\u2651" && it.time == "15:50" })
    }

    @Test
    fun crossQuarterRowOnTheDay() {   // JPL Horizons: 2026-02-03 20:02 UT
        val rows = DayTable.rows(40.71, -74.01, ZonedDateTime.parse("2026-02-03T12:00:00-05:00[America/New_York]"), null)
        assertTrue(rows.any { it.label == "Feb x-quarter" && it.emoji == "\u2652" && it.time == "15:02" })
    }

    @Test
    fun piDayRowOnlyWhereDatesReadMonthFirst() {
        val piDay = ZonedDateTime.parse("2027-03-14T12:00:00-04:00[America/New_York]")
        val us = DayTable.rows(40.71, -74.01, piDay, null, monthFirst = true)
        assertTrue(us.any { it.label == "Pi Day" && it.emoji == DayTable.PI && it.time == "01:59" })
        assertTrue(DayTable.rows(40.71, -74.01, piDay, null, monthFirst = false).none { it.label == "Pi Day" })
        assertTrue(DayTable.rows(40.71, -74.01, piDay.plusDays(1), null).none { it.label == "Pi Day" })
    }
}
