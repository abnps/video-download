package io.github.abnps.videodownload

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Pretraga na ekranu Preuzimanja: isto pravilo kao na računaru (velika slova i kvačice nisu bitni). */
class SearchTest {
    private fun item(title: String, url: String = "") =
        HistoryItem(1, title, "", false, "MP4", 0, 0, "", 0, url = url)

    @Test
    fun foldRemovesCaseAndMarks() {
        assertEquals("dzamija", foldText("Džamija"))
        assertEquals("dorde cevapi", foldText("Đorđe ĆEVAPI"))
        assertEquals("cafe", foldText("Café"))
    }

    @Test
    fun allWordsMustMatchTitleOrLink() {
        val video = item("Šarganska osmica — vožnja", "https://example.com/watch?v=abc123")
        assertTrue(searchMatches(video, ""))
        assertTrue(searchMatches(video, "   "))
        assertTrue(searchMatches(video, "sarganska"))
        assertTrue(searchMatches(video, "VOŽNJA osmica"))
        assertTrue(searchMatches(video, "abc123"))
        assertTrue(searchMatches(video, "osmica example"))
        assertFalse(searchMatches(video, "osmica voz2"))
        assertFalse(searchMatches(video, "mokra gora"))
    }
}
