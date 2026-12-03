package io.github.abnps.videodownload

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** „Pokušaj ponovo": crvena kartica ostaje dok novi pokušaj ne završi, a nove greške istog linka se ne gomilaju. */
class HistoryRetryTest {
    private fun failed(id: Long, url: String) =
        HistoryItem(id, "Naslov", "", false, "MP4", 0, 0, "", id, failed = true, url = url, error = "greška")

    @Test
    fun newResultReplacesOnlyFailedCardsOfSameLink() {
        val url = "https://example.com/retry-${System.nanoTime()}"
        val other = "https://example.com/other-${System.nanoTime()}"
        History.addReplacingFailed(failed(1, url), url)
        History.addReplacingFailed(failed(2, other), other)
        History.addReplacingFailed(failed(3, url), url) // drugi neuspjeh istog linka: i dalje jedna kartica
        assertEquals(listOf(3L), History.items.value.filter { it.url == url }.map { it.id })
        val done = HistoryItem(4, "Naslov", "content://video/4", false, "MP4", 10, 60, "", 4)
        History.addReplacingFailed(done, url)
        assertTrue(History.items.value.none { it.failed && it.url == url })
        assertTrue(History.items.value.any { it.id == 4L })
        assertTrue(History.items.value.any { it.url == other && it.failed }) // tuđa kartica ostaje
    }
}
