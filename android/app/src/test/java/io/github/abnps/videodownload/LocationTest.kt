package io.github.abnps.videodownload

import org.junit.Assert.assertEquals
import org.junit.Test

/** Odredište se bira kad posao krene; promjena postavke dok čeka ga ne mijenja, a uz titl ide u Preuzimanja. */
class LocationTest {
    private fun job(location: String) = Job(1, "https://example.com/v", "Video", "", 60, false, 0, "MP4",
        location = location)

    @Test
    fun jobKeepsItsOwnLocation() {
        assertEquals(SaveLocation.GALLERY, saveLocation(job("GALLERY"), SaveLocation.DOWNLOADS, false))
        assertEquals(SaveLocation.DOWNLOADS, saveLocation(job("DOWNLOADS"), SaveLocation.GALLERY, false))
    }

    @Test
    fun olderJobUsesSettingAndSubtitlesGoToDownloads() {
        assertEquals(SaveLocation.GALLERY, saveLocation(job(""), SaveLocation.GALLERY, false))
        assertEquals(SaveLocation.DOWNLOADS, saveLocation(job("nepoznato"), SaveLocation.DOWNLOADS, false))
        assertEquals(SaveLocation.DOWNLOADS, saveLocation(job("GALLERY"), SaveLocation.GALLERY, true))
    }
}
