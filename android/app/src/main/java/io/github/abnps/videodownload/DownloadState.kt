package io.github.abnps.videodownload

import android.content.Context
import android.os.Bundle
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import org.json.JSONArray
import org.json.JSONObject

/** Jedno preuzimanje, kako ga je korisnik izabrao na ekranu „Izaberi kvalitet". */
data class Job(
    val id: Long,
    val url: String,
    val title: String,
    val thumbnail: String,
    val duration: Int,
    val isAudio: Boolean,
    val height: Int, // 0 = najbolji
    val label: String, // „1080p", „Najbolji", „M4A"
    val adult: Boolean = false, // sajt ga je označio kao 18+ (sličica zamućena); čuva se
    // Potvrda „imam 18+" važi SAMO za ovo preuzimanje i nikad se ne upisuje na disk (pravilo kao na računaru).
    val adultOk: Boolean = false,
    val subtitles: Boolean = false, // .srt/.vtt pored videa (jezik aplikacije + engleski), kao na računaru
    val clipStart: Int = -1, // isječak u sekundama; -1 = cijeli video
    val clipEnd: Int = -1,
    // Stavka cijele liste (dostignuće „Kolekcionar"): ključ te liste i koliko je stavki krenulo zajedno.
    val playlistKey: String = "",
    val playlistSize: Int = 0,
    val mute: Boolean = false, // video bez zvuka (kvačica na ekranu kvaliteta)
    val burnSubtitles: Boolean = false, // titl upisan u sliku umjesto fajla pored videa (SubtitleBurner)
    val blockedOnRead: Boolean = false, // sajt je blokirao već čitanje linka; čekanje 5 min je već odbrojano
    // Odredište (SaveLocation) izabrano kad je posao krenuo; promjena postavke dok posao čeka ga ne mijenja.
    // "" = stariji posao: važi postavka u trenutku čuvanja.
    val location: String = "",
) {
    val hasClip get() = clipStart >= 0 && clipEnd > clipStart

    fun toBundle() = Bundle().apply {
        putLong("id", id); putString("url", url); putString("title", title); putString("thumbnail", thumbnail)
        putInt("duration", duration); putBoolean("audio", isAudio); putInt("height", height); putString("label", label)
        putBoolean("adult", adult); putBoolean("adult_ok", adultOk)
        putBoolean("subtitles", subtitles); putInt("clip_start", clipStart); putInt("clip_end", clipEnd)
        putString("playlist_key", playlistKey); putInt("playlist_size", playlistSize); putBoolean("mute", mute)
        putBoolean("subtitles_burn", burnSubtitles); putBoolean("blocked_on_read", blockedOnRead)
        putString("location", location)
    }

    companion object {
        fun fromBundle(bundle: Bundle) = Job(
            bundle.getLong("id"), bundle.getString("url").orEmpty(), bundle.getString("title").orEmpty(),
            bundle.getString("thumbnail").orEmpty(), bundle.getInt("duration"), bundle.getBoolean("audio"),
            bundle.getInt("height"), bundle.getString("label").orEmpty(), bundle.getBoolean("adult"),
            bundle.getBoolean("adult_ok"), bundle.getBoolean("subtitles"), bundle.getInt("clip_start", -1),
            bundle.getInt("clip_end", -1), bundle.getString("playlist_key").orEmpty(), bundle.getInt("playlist_size"),
            bundle.getBoolean("mute"), bundle.getBoolean("subtitles_burn"), bundle.getBoolean("blocked_on_read"),
            bundle.getString("location").orEmpty(),
        )
    }
}

/** Kuda ide gotov fajl: izbor s početka posla (stariji posao bez njega: postavka); uz titl uvijek Preuzimanja,
 *  jer MediaStore tekst (titl) prima samo u Download/, a plejer ih nađe samo zajedno. */
internal fun saveLocation(job: Job, setting: SaveLocation, hasSubtitles: Boolean): SaveLocation =
    if (hasSubtitles) SaveLocation.DOWNLOADS
    else runCatching { SaveLocation.valueOf(job.location) }.getOrNull() ?: setting

enum class Phase { QUEUED, READING, DOWNLOADING, CONVERTING, BURNING, SAVING, DONE, INTERRUPTED, NEEDS_ADULT, PAUSED }

data class ActiveJob(val job: Job, val phase: Phase, val fraction: Float? = null, val done: Long = 0, val total: Long = 0,
                     val speed: Double = 0.0, val eta: Long = -1, val audioPart: Boolean = false,
                     // PAUSED: zaštita od blokade čeka do `pauseUntil` (elapsedRealtime) za sajt `pauseSite` (Pacing.kt)
                     val pauseUntil: Long = 0, val pauseSite: String = "",
                     // INTERRUPTED zbog Android 15 roka (6 sati preuzimanja u pozadini), ne zbog zatvaranja aplikacije
                     val timeLimit: Boolean = false)

/** „Gotovo: 50/50 videa, 6,1 GB ✓" (Ahmed 2.11.2026): grupa od bar 50 preuzimanja bez ijedne greške. */
data class SuccessCard(val done: Int, val total: Int, val bytes: Long, val support: String?, val offerSupport: Boolean)

/** Šta usluga za preuzimanje trenutno radi; ekrani samo prikazuju. */
object Downloads {
    private lateinit var app: Context
    private val mutable = MutableStateFlow<List<ActiveJob>>(emptyList())
    val active: StateFlow<List<ActiveJob>> = mutable

    /** Posljednja greška (za poruku i „Kopiraj izvještaj"); null kad je sve u redu. */
    val lastError = MutableStateFlow<String?>(null)

    /** Kartica uspjeha na ekranu Preuzimanja; null = ništa. */
    val success = MutableStateFlow<SuccessCard?>(null)

    /** Poslovi iz ugašenog procesa ostaju vidljivi za ponovni pokušaj, bez automatskog preuzimanja. */
    fun load(context: Context) {
        app = context.applicationContext
        val saved = app.getSharedPreferences("pending_jobs", Context.MODE_PRIVATE).getString("jobs", "[]").orEmpty()
        mutable.value = runCatching {
            val array = JSONArray(saved)
            (0 until array.length()).mapNotNull { index ->
                runCatching {
                    val value = array.getJSONObject(index)
                    ActiveJob(Job(value.getLong("id"), value.getString("url"), value.getString("title"),
                        value.optString("thumbnail"), value.optInt("duration"), value.getBoolean("audio"),
                        value.optInt("height"), value.optString("label"), value.optBoolean("adult"),
                        subtitles = value.optBoolean("subtitles"), clipStart = value.optInt("clip_start", -1),
                        clipEnd = value.optInt("clip_end", -1), mute = value.optBoolean("mute"),
                        burnSubtitles = value.optBoolean("subtitles_burn"),
                        blockedOnRead = value.optBoolean("blocked_on_read"), location = value.optString("location")),
                        Phase.INTERRUPTED)
                }.getOrNull()
            }.distinctBy { it.job.id }
        }.getOrDefault(emptyList())
    }

    @Synchronized fun add(job: Job) {
        val next = mutable.value.filterNot { it.job.id == job.id } + ActiveJob(job, Phase.QUEUED)
        persist(next)
        mutable.value = next
    }

    /** Posao staje i čeka „Pokušaj ponovo" (npr. Android 15 rok za preuzimanja u pozadini). */
    fun interrupt(id: Long, timeLimit: Boolean) =
        update(id) { it.copy(phase = Phase.INTERRUPTED, timeLimit = timeLimit, fraction = null) }

    fun update(id: Long, change: (ActiveJob) -> ActiveJob) =
        mutable.update { list -> list.map { if (it.job.id == id) change(it) else it } }

    @Synchronized fun remove(id: Long) {
        val next = mutable.value.filterNot { it.job.id == id }
        persist(next)
        mutable.value = next
    }

    private fun persist(list: List<ActiveJob>) {
        val array = JSONArray()
        list.forEach { active ->
            val job = active.job
            array.put(JSONObject().put("id", job.id).put("url", job.url).put("title", job.title)
                .put("thumbnail", job.thumbnail).put("duration", job.duration).put("audio", job.isAudio)
                .put("height", job.height).put("label", job.label).put("adult", job.adult) // adultOk nikad
                .put("subtitles", job.subtitles).put("clip_start", job.clipStart).put("clip_end", job.clipEnd)
                .put("mute", job.mute).put("subtitles_burn", job.burnSubtitles)
                .put("blocked_on_read", job.blockedOnRead).put("location", job.location))
        }
        check(app.getSharedPreferences("pending_jobs", Context.MODE_PRIVATE).edit()
            .putString("jobs", array.toString()).commit()) { "Lista preuzimanja nije sačuvana" }
    }
}
