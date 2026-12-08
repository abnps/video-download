package io.github.abnps.videodownload

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** „Ponovi samo titl" (Codexov pregled 6.12.2026): dugme samo kad je titl izostao, a uspjeh briše poruku na kartici. */
class SubtitleRetryTest {
    private fun done(id: Long, error: String = "", url: String = "", audio: Boolean = false) =
        HistoryItem(id, "Naslov", "content://video/$id", audio, "MP4", 10, 60, "", id, error = error, url = url)

    @Test
    fun buttonOnlyForVideoWhoseSubtitlesWereLost() {
        val link = "https://example.com/v"
        assertTrue(SubtitleRetry.canRetry(done(1, "Video je sačuvan, ali titl nije", link)))
        assertFalse(SubtitleRetry.canRetry(done(2, "", link))) // titl je stigao
        assertFalse(SubtitleRetry.canRetry(done(3, "Video je sačuvan, ali titl nije"))) // stariji zapis bez linka
        assertFalse(SubtitleRetry.canRetry(done(4, "greška", link, audio = true)))
        assertFalse(SubtitleRetry.canRetry(done(5, "greška", link).copy(failed = true))) // crvena kartica ima „Pokušaj ponovo"
    }

    @Test
    fun savedSubtitleClearsTheMessageAndKeepsThePlace() {
        val base = System.nanoTime()
        History.add(done(base + 1))
        History.add(done(base + 2, "Video je sačuvan, ali titl nije", "https://example.com/t"))
        History.add(done(base + 3))
        val before = History.items.value.map { it.id }
        History.replace(History.items.value.first { it.id == base + 2 }.copy(error = ""))
        assertEquals(before, History.items.value.map { it.id })
        assertEquals("", History.items.value.first { it.id == base + 2 }.error)
    }

    @Test
    fun titleBecomesASafeFileName() {
        assertEquals("AC_DC_ Live_ _1991_", SubtitleRetry.fileName("AC/DC: Live? \"1991\""))
        assertEquals("video", SubtitleRetry.fileName(" .. "))
        assertEquals(120, SubtitleRetry.fileName("a".repeat(300)).length)
    }
}
