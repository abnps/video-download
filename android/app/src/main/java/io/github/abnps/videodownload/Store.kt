package io.github.abnps.videodownload

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Gdje ide gotov fajl: Galerija/Muzika u folder s imenom aplikacije (podrazumijevano, Ahmed 2.10.2026)
 *  ili Downloads/Video Download. */
enum class SaveLocation { DOWNLOADS, GALLERY }

object Settings {
    private const val FILE = "postavke"

    /** Uklonjena roditeljska zaštita (Ahmed 29.10.2026): staro podešavanje i otisak PIN-a se brišu. */
    fun dropParental(context: Context) {
        val prefs = prefs(context)
        if (prefs.contains("parental_enabled") || prefs.contains("parental_pin")) {
            prefs.edit().remove("parental_enabled").remove("parental_pin").apply()
        }
    }

    fun location(context: Context): SaveLocation = runCatching {
        SaveLocation.valueOf(prefs(context).getString("location", SaveLocation.GALLERY.name)!!)
    }.getOrDefault(SaveLocation.GALLERY)

    fun setLocation(context: Context, value: SaveLocation) = prefs(context).edit().putString("location", value.name).apply()

    /** 0 = najbolji dostupni kvalitet; inače najviše toliko (uži rub: 1080, 720, 480). */
    fun quality(context: Context): Int = prefs(context).getInt("quality", 0)

    fun setQuality(context: Context, value: Int) = prefs(context).edit().putInt("quality", value).apply()

    /** Brzo preuzimanje (plan 1.0): link iz „Podijeli" odmah ide na preuzimanje u podrazumijevanom kvalitetu. */
    fun quickShare(context: Context): Boolean = prefs(context).getBoolean("quick_share", false)

    fun setQuickShare(context: Context, value: Boolean) = prefs(context).edit().putBoolean("quick_share", value).apply()

    /** „Titlovi uz video" (Ahmed 12.11.2026), kao Postavke → Uz video na računaru: važi za svako preuzimanje videa
     *  (ekran kvaliteta, brzo preuzimanje iz „Podijeli", plejlista); na ekranu kvaliteta se može odčekirati. */
    fun subtitles(context: Context): Boolean = prefs(context).getBoolean("subtitles", false)

    fun setSubtitles(context: Context, value: Boolean) = prefs(context).edit().putBoolean("subtitles", value).apply()

    /** „Titl upiši u sliku" (Ahmed 12.11.2026): titl postaje dio slike umjesto fajla pored videa (SubtitleBurner). */
    fun burnSubtitles(context: Context): Boolean = prefs(context).getBoolean("subtitles_burn", false)

    fun setBurnSubtitles(context: Context, value: Boolean) =
        prefs(context).edit().putBoolean("subtitles_burn", value).apply()

    /** „Sljedeći video bez zvuka" (Ahmed 25.10.2026): važi za JEDAN sljedeći video, pa se samo isključi. */
    fun muteNext(context: Context): Boolean = prefs(context).getBoolean("mute_next", false)

    fun setMuteNext(context: Context, value: Boolean) = prefs(context).edit().putBoolean("mute_next", value).apply()

    /** Uzme jednokratnu postavku i odmah je isključi (true samo prvi put). */
    @Synchronized fun takeMuteNext(context: Context): Boolean {
        if (!muteNext(context)) return false
        check(prefs(context).edit().putBoolean("mute_next", false).commit()) { "Postavka nije sačuvana" }
        return true
    }

    private fun prefs(context: Context) = context.getSharedPreferences(FILE, Context.MODE_PRIVATE)
}

/** Završeno preuzimanje (ekran Preuzimanja → Završeno i „Nedavno preuzeto" na početnoj). */
data class HistoryItem(
    val id: Long,
    val title: String,
    val uri: String,
    val isAudio: Boolean,
    val format: String, // npr. „MP4 • 1080p" ili „M4A"
    val size: Long,
    val duration: Int,
    val thumbnail: String,
    val finishedAt: Long,
    val adult: Boolean = false, // 18+: sličica ostaje zamućena i u istoriji
    // Neuspjelo preuzimanje (Ahmed 3.10.2026): ostaje na listi s linkom i porukom, da se ne izgubi šta je bilo.
    val failed: Boolean = false,
    val url: String = "",
    val error: String = "",
    val location: String = "", // stvarni folder (SaveLocation) gotovog fajla; "" = stariji zapis
) {
    fun toJson(): JSONObject = JSONObject().put("id", id).put("title", title).put("uri", uri).put("audio", isAudio)
        .put("format", format).put("size", size).put("duration", duration).put("thumbnail", thumbnail)
        .put("finished", finishedAt).put("adult", adult).put("failed", failed).put("url", url).put("error", error)
        .put("location", location)

    companion object {
        fun fromJson(json: JSONObject) = HistoryItem(
            json.optLong("id"), json.optString("title"), json.optString("uri"), json.optBoolean("audio"),
            json.optString("format"), json.optLong("size"), json.optInt("duration"), json.optString("thumbnail"),
            json.optLong("finished"), json.optBoolean("adult"), json.optBoolean("failed"), json.optString("url"),
            json.optString("error"), json.optString("location"),
        )
    }
}

/** Istorija u privatnom fajlu aplikacije (najviše 300 stavki); oštećen fajl se ne ruši nego počinje prazan. */
object History {
    private const val MAX = 300
    private val mutable = MutableStateFlow<List<HistoryItem>>(emptyList())
    val items: StateFlow<List<HistoryItem>> = mutable
    private var file: File? = null

    fun load(context: Context) {
        val target = File(context.filesDir, "istorija.json").also { file = it }
        mutable.value = runCatching {
            val array = JSONArray(target.readText())
            (0 until array.length()).map { HistoryItem.fromJson(array.getJSONObject(it)) }
        }.getOrDefault(emptyList())
    }

    @Synchronized
    fun add(item: HistoryItem) = save((listOf(item) + mutable.value).take(MAX))

    @Synchronized
    fun remove(id: Long) = save(mutable.value.filterNot { it.id == id })

    /** Ista stavka s izmjenom (npr. titl je naknadno sačuvan, SubtitleRetry); mjesto na listi ostaje. */
    @Synchronized
    fun replace(item: HistoryItem) = save(mutable.value.map { if (it.id == item.id) item else it })

    /** Novi ishod za link: ranija crvena kartica istog linka nestaje tek sada (ne već pri „Pokušaj ponovo",
     *  pa neuspjelo ponovno čitanje linka ne gubi karticu), a nove greške se ne gomilaju. */
    @Synchronized
    fun addReplacingFailed(item: HistoryItem, url: String) =
        save((listOf(item) + mutable.value.filterNot { url.isNotEmpty() && it.failed && it.url == url }).take(MAX))

    private fun save(list: List<HistoryItem>) {
        mutable.value = list
        val target = file ?: return
        val temporary = File(target.path + ".tmp")
        temporary.writeText(JSONArray(list.map { it.toJson() }).toString())
        temporary.renameTo(target) // cijeli fajl ili ništa
    }
}
