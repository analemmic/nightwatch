package com.analemmic.nightwatch.astro

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import java.io.File
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

class TideDatumsTest {
    private val db = File("src/main/res/raw/tide_stations.bin").readBytes()
    private val depths = File("src/main/res/raw/tide_datums.bin").inputStream().use { TideDatums.parse(it, db) }
    private val stations = TideDatums.attach(Tides.parse(db.inputStream()), depths)
    private fun station(lat: Double, lon: Double) = Tides.nearest(stations, lat, lon, maxKm = 1.0)!!
    private val batteryAt = 40.7006 to -74.0142     // The Battery, NOAA 8518750
    private val bostonAt = 42.3548 to -71.0534      // Boston, NOAA 8443970

    @Test fun usFlags() {
        assert(station(batteryAt.first, batteryAt.second).us && station(bostonAt.first, bostonAt.second).us)
        assert(!station(50.1, -5.5333).us)                // Newlyn, UK
    }

    @Test fun datumsWereBuiltForThisStationDatabase() {
        assertNotNull("rebuild: NW_BUILD_DATUMS=1 ./gradlew :astro:testDebugUnitTest --tests '*BuildTideDatums*'", depths)
        assertEquals(stations.size, depths!!.size)
    }

    /** NOAA datums page, MSL - MLLW for the 1983-2001 epoch; harmonic-only estimates land within a few cm. */
    @Test fun mllwMatchesNoaa() {
        assertEquals(78.3, station(batteryAt.first, batteryAt.second).datumCm.toDouble(), 6.0)
        assertEquals(158.6, station(bostonAt.first, bostonAt.second).datumCm.toDouble(), 6.0)
    }

    /** NOAA hi/lo predictions for 2026-11-25 (feet above MLLW) against the day table's numbers. Measured on
     *  2026-11-25: Boston within 0.31 ft, The Battery 0.29-0.48 ft low (datum 0.16 ft shallow, rest the constants). */
    @Test fun heightsMatchNoaaTables() {
        val ny = ZoneId.of("America/New_York")
        fun ft(st: Tides.Station, hhmm: String): Double {
            val t = ZonedDateTime.of(java.time.LocalDate.of(2026, 11, 25), LocalTime.parse(hhmm), ny).toInstant()
            return (Tides.height(st, t) + st.datumCm) / 100.0 / 0.3048
        }
        val battery = station(batteryAt.first, batteryAt.second)
        for ((t, v) in listOf("01:56" to -0.404, "07:53" to 6.055, "14:53" to -0.602, "20:32" to 4.723))
            assertEquals("Battery $t", v, ft(battery, t), 0.5)
        val boston = station(bostonAt.first, bostonAt.second)
        for ((t, v) in listOf("04:48" to -0.073, "10:57" to 11.8, "17:30" to -1.404, "23:40" to 9.947))
            assertEquals("Boston $t", v, ft(boston, t), 0.5)
    }
}
