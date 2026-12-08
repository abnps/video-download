package io.github.abnps.videodownload

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import com.chaquo.python.Python
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.io.File

/**
 * „Ponovi samo titl" (Codexov pregled 6.12.2026): video je sačuvan, a titl koji izvor oglašava tada nije stigao.
 * Preuzima samo titl (vd_core.subtitles_only, bez slike i zvuka) i čuva ga u Preuzimanja pod imenom videa
 * („Naslov [id].en.srt"), kao i titl koji stigne uz video. Video se ne dira.
 */
object SubtitleRetry {
    private val mutable = MutableStateFlow<Set<Long>>(emptySet())
    /** Stavke istorije čiji se titl upravo preuzima (dugme pokazuje „Preuzimam titl…"). */
    val running: StateFlow<Set<Long>> = mutable

    /** Kartica nudi dugme samo za video kojem je titl izostao i čiji je link zapamćen. */
    fun canRetry(item: HistoryItem): Boolean = !item.failed && !item.isAudio && item.error.isNotEmpty() && item.url.isNotEmpty()

    /** Broj sačuvanih titlova; 0 = izvor ga ni sada ne daje. Radi van glavne niti. */
    fun run(context: Context, item: HistoryItem): Int {
        synchronized(this) {
            if (item.id in mutable.value) return 0
            mutable.value = mutable.value + item.id
        }
        val work = File(context.cacheDir, "titl-${item.id}-${System.nanoTime()}").apply { mkdirs() }
        try {
            // Kolačići prijave (ako postoje) idu u privremeni fajl u `work`, koji se briše na kraju.
            val cookies = SiteLogin.cookieFile(work, item.url)
            val files = Python.getInstance().getModule("vd_core").callAttr(
                "subtitles_only", item.url, work.absolutePath, Links.language(), cookies,
            ).asList().map { File(it.toString()) }.filter { it.isFile }
            val base = videoName(context, item)
            var saved = 0
            files.forEach { sub ->
                // „titl.en.srt" → „Naslov [id].en.srt" (isto ime kao video, da ga plejer učita sam)
                val renamed = File(work, base + "." + sub.name.substringAfter("."))
                if (sub.renameTo(renamed) &&
                    runCatching { MediaSaver.save(context, renamed, false, SaveLocation.DOWNLOADS) }.isSuccess) saved++
            }
            if (saved > 0) History.replace(item.copy(error = ""))
            return saved
        } finally {
            work.deleteRecursively()
            synchronized(this) { mutable.value = mutable.value - item.id }
        }
    }

    /** Ime sačuvanog videa bez ekstenzije (MediaStore); bez njega naslov iz istorije. */
    private fun videoName(context: Context, item: HistoryItem): String {
        val shown = runCatching {
            context.contentResolver.query(Uri.parse(item.uri), arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
                ?.use { cursor -> if (cursor.moveToFirst()) cursor.getString(0) else null }
        }.getOrNull()
        return shown?.substringBeforeLast(".")?.takeIf { it.isNotBlank() } ?: fileName(item.title)
    }

    /** Naslov kao ime fajla: bez znakova koje Android ili Windows ne primaju u imenu. */
    internal fun fileName(title: String): String =
        title.replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), "_").trim().take(120).trimEnd('.', ' ').ifBlank { "video" }
}
