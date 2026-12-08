package io.github.abnps.videodownload

import androidx.compose.material3.FilterChip
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.RadioButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.text.Normalizer
import java.util.Calendar

// Preuzimanja: aktivna (trake kao na računaru) i završena.

@Composable
fun DownloadsScreen(active: List<ActiveJob>, history: List<HistoryItem>, tab: Int, onTab: (Int) -> Unit,
                    onCancel: (Long) -> Unit, onRetry: (Job) -> Unit, actions: ItemActions, onSettings: () -> Unit,
                    lastError: String? = null, onCopyReport: () -> Unit = {}) {
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(end = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(stringResource(R.string.nav_downloads), fontSize = 30.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(start = 20.dp, top = 16.dp, bottom = 8.dp).weight(1f))
            InfoButton(stringResource(R.string.nav_downloads), stringResource(R.string.info_downloads))
            SettingsButton(onSettings)
        }
        PrimaryTabRow(selectedTabIndex = tab, containerColor = Color.Transparent) {
            Hint(stringResource(R.string.hint_tab_active)) {
                Tab(selected = tab == 0, onClick = { onTab(0) }, text = { Text(stringResource(R.string.tab_active, active.size)) })
            }
            Hint(stringResource(R.string.hint_tab_done)) {
                Tab(selected = tab == 1, onClick = { onTab(1) }, text = { Text(stringResource(R.string.tab_done)) })
            }
        }
        if (tab == 0) {
            PauseCardView() // predah ili blokada sajta (zaštita od blokade, Ahmed 2.11.2026)
            SuccessCardView() // „Gotovo: 50/50 videa"
            // Posljednja greška zamjenjuje „Ništa se ne preuzima" (bila je iscrtana preko tog teksta).
            if (active.isEmpty() && lastError != null) ErrorBanner(lastError, onCopyReport)
            else if (active.isEmpty()) Empty(stringResource(R.string.no_active))
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                items(active, key = { it.job.id }) { ActiveCard(it, onCancel, onRetry) }
            }
        } else {
            if (history.isEmpty()) Empty(stringResource(R.string.no_done))
            // Filter čipovi (kao kod sličnih aplikacija): Sve, Video, Zvuk, Nije uspjelo.
            var filter by remember { mutableStateOf(0) }
            val filters = listOf(R.string.filter_all, R.string.tab_video, R.string.tab_audio, R.string.failed_label)
            val filterHints = listOf(R.string.hint_filter_all, R.string.hint_filter_video, R.string.hint_filter_audio,
                R.string.hint_filter_failed)
            // Pretraga (kao na računaru): sve riječi u naslovu ili linku, bez obzira na velika slova i kvačice.
            var query by rememberSaveable { mutableStateOf("") }
            val shown = when (filter) {
                1 -> history.filter { !it.failed && !it.isAudio }
                2 -> history.filter { !it.failed && it.isAudio }
                3 -> history.filter { it.failed }
                else -> history
            }.filter { searchMatches(it, query) }
            if (history.isNotEmpty()) Hint(stringResource(R.string.hint_search_list)) {
                OutlinedTextField(
                    value = query, onValueChange = { query = it.take(200) }, singleLine = true,
                    modifier = Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 8.dp),
                    placeholder = { Text(stringResource(R.string.search_list)) },
                    leadingIcon = { AppIcon(R.drawable.ic_search) }, shape = RoundedCornerShape(12.dp),
                    trailingIcon = if (query.isEmpty()) null else {
                        {
                            IconButton(onClick = { query = "" }) {
                                Icon(painterResource(R.drawable.ic_close), stringResource(R.string.search_clear))
                            }
                        }
                    },
                )
            }
            if (history.isNotEmpty()) Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())
                .padding(start = 16.dp, end = 16.dp, top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                filters.forEachIndexed { index, label ->
                    Hint(stringResource(filterHints[index])) {
                        FilterChip(selected = filter == index, onClick = { filter = index }, label = { Text(stringResource(label)) },
                            shape = RoundedCornerShape(50))
                    }
                }
            }
            if (history.isNotEmpty() && shown.isEmpty() && query.isNotBlank()) {
                Empty(stringResource(R.string.search_no_match, query.trim()))
            }
            val today = startOfToday()
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                val (recent, older) = shown.partition { it.finishedAt >= today }
                if (recent.isNotEmpty()) item { SectionTitle(stringResource(R.string.today)) }
                items(recent, key = { it.id }) { DoneCard(it, actions) }
                if (older.isNotEmpty()) item { SectionTitle(stringResource(R.string.earlier)) }
                items(older, key = { it.id }) { DoneCard(it, actions) }
            }
        }
    }
}

@Composable
internal fun Empty(text: String) = Text(text, Modifier.padding(24.dp), color = MaterialTheme.colorScheme.onSurfaceVariant)

@Composable
internal fun SectionTitle(text: String) = Text(text, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 4.dp))

@Composable
internal fun ActiveCard(active: ActiveJob, onCancel: (Long) -> Unit, onRetry: (Job) -> Unit) {
    CardBox(Modifier.fillMaxWidth()) {
        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Thumb(active.job.thumbnail, null, active.job.title, 0, Modifier.width(104.dp).height(64.dp), active.job.isAudio,
                active.job.adult)
            Column(Modifier.weight(1f).padding(horizontal = 12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(active.job.title, maxLines = 1, overflow = TextOverflow.Ellipsis, fontWeight = FontWeight.SemiBold)
                val fraction = active.fraction
                // Iste trake kao na računaru: video plavo, zvuk i obrada ljubičasto, završeno zeleno.
                if (active.phase == Phase.DONE) {
                    AppProgressBar(1f, BarPhase.DONE)
                } else if (active.phase == Phase.CONVERTING && fraction != null) {
                    AppProgressBar(fraction, BarPhase.WORK)
                    Text("MP3 · ${(fraction * 100).toInt()}%", style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else if (active.phase == Phase.BURNING && fraction != null) {
                    // Upis titla u sliku: ista ljubičasta traka obrade, tekst ispod kaže „Upisujem titl"
                    AppProgressBar(fraction, BarPhase.WORK)
                    Text("${(fraction * 100).toInt()}%", style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else if (active.phase == Phase.DOWNLOADING && fraction != null) {
                    AppProgressBar(fraction, if (active.job.isAudio || active.audioPart) BarPhase.AUDIO else BarPhase.VIDEO)
                    Row {
                        val context = LocalContext.current
                        val size = if (active.total > 0) "${formatSize(active.done.toDouble())} / ${formatSize(active.total.toDouble())}" else null
                        Text(listOfNotNull(size, formatSpeed(active.speed), formatEta(context, active.eta)).joinToString(" · "),
                            style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f),
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("${(fraction * 100).toInt()}%", style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                } else if (active.phase == Phase.PAUSED) {
                    PausedLine(active) // „⏱ Pauza 4 s, čuva od blokade (YouTube)"
                } else if (active.phase != Phase.QUEUED && active.phase != Phase.INTERRUPTED) {
                    AppProgressBar(null, BarPhase.WORK) // čitanje, spajanje, snimanje: traka klizi
                }
                Text(stringResource(when (active.phase) {
                    Phase.QUEUED -> R.string.phase_queued
                    Phase.READING -> R.string.status_reading
                    Phase.DOWNLOADING -> R.string.phase_downloading
                    Phase.CONVERTING -> R.string.status_converting
                    Phase.BURNING -> R.string.status_burning
                    Phase.SAVING -> R.string.status_saving
                    Phase.DONE -> R.string.phase_done
                    Phase.INTERRUPTED -> if (active.timeLimit) R.string.phase_time_limit else R.string.phase_interrupted
                    Phase.NEEDS_ADULT -> R.string.phase_needs_adult
                    Phase.PAUSED -> R.string.phase_paused
                }), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (active.phase == Phase.INTERRUPTED) Hint(stringResource(R.string.hint_retry)) {
                    TextButton(onClick = { onRetry(active.job) }) { Text(stringResource(R.string.retry)) }
                }
                // 18+ bez potvrde: MainActivity pita jednim prozorom za sve koji čekaju.
                if (active.phase == Phase.NEEDS_ADULT) TextButton(onClick = { onRetry(active.job) }) {
                    Text(stringResource(R.string.adult_confirm))
                }
            }
            Hint(stringResource(R.string.hint_cancel)) {
                IconButton(onClick = { onCancel(active.job.id) }) { AppIcon(R.drawable.ic_close, tint = MaterialTheme.colorScheme.onSurface) }
            }
        }
    }
}

@Composable
internal fun DoneCard(item: HistoryItem, actions: ItemActions) {
    if (item.failed) return FailedCard(item, actions)
    CardBox(Modifier.fillMaxWidth()) {
        Row(Modifier.padding(12.dp)) {
            Thumb(item.thumbnail, item.uri, item.title, item.duration, Modifier.width(120.dp).height(80.dp), item.isAudio,
                item.adult)
            Column(Modifier.weight(1f).padding(start = 12.dp)) {
                Row(verticalAlignment = Alignment.Top) {
                    Text(item.title, maxLines = 2, overflow = TextOverflow.Ellipsis, fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.weight(1f))
                    Hint(stringResource(R.string.hint_menu)) { ItemMenu(item, actions) }
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    AppIcon(R.drawable.ic_check_circle, Modifier.size(16.dp), tint = Brand.Green)
                    Text(stringResource(R.string.done_label), color = Brand.Green, style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.padding(start = 4.dp))
                }
                // Stvarni folder (uz titl i video ide u Preuzimanja, ne u Galeriju).
                runCatching { SaveLocation.valueOf(item.location) }.getOrNull()?.let { place ->
                    Text(stringResource(R.string.saved_in, locationName(place)), style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                // Video je sačuvan, ali nešto uz njega nije (npr. titl): piše se, ne prešućuje.
                if (item.error.isNotEmpty()) Text(item.error, color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodySmall)
                // „Ponovi samo titl" (Codexov pregled 6.12.2026): video ostaje, preuzima se samo titl.
                if (SubtitleRetry.canRetry(item)) {
                    val busy = item.id in SubtitleRetry.running.collectAsState().value
                    TextButton(onClick = { actions.subtitles(item) }, enabled = !busy,
                        contentPadding = PaddingValues(horizontal = 0.dp)) {
                        Text(stringResource(if (busy) R.string.subtitles_retrying else R.string.subtitles_retry))
                    }
                }
                PillRow(item.format.split(" • ") + formatSize(item.size.toDouble()), Modifier.padding(top = 4.dp))
                Row(Modifier.padding(top = 6.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Hint(stringResource(R.string.hint_open)) {
                        FilledTonalButton(onClick = { actions.open(item) }, shape = RoundedCornerShape(10.dp)) {
                            AppIcon(R.drawable.ic_play, Modifier.size(18.dp), tint = MaterialTheme.colorScheme.onSurface)
                            Text(stringResource(R.string.open), Modifier.padding(start = 6.dp))
                        }
                    }
                    Hint(stringResource(R.string.hint_share)) {
                        OutlinedButton(onClick = { actions.share(item) }, shape = RoundedCornerShape(10.dp),
                            contentPadding = PaddingValues(horizontal = 12.dp)) {
                            AppIcon(R.drawable.ic_share, Modifier.size(18.dp), tint = MaterialTheme.colorScheme.onSurface)
                        }
                    }
                }
            }
        }
    }
}

/** Neuspjelo preuzimanje: naslov, poruka i link, uz „Pokušaj ponovo" i „Kopiraj link" (izvještaj je u meniju). */
@Composable
internal fun FailedCard(item: HistoryItem, actions: ItemActions) {
    CardBox(Modifier.fillMaxWidth()) {
        Row(Modifier.padding(12.dp)) {
            Thumb(item.thumbnail, "", item.title, item.duration, Modifier.width(120.dp).height(80.dp), item.isAudio,
                item.adult)
            Column(Modifier.weight(1f).padding(start = 12.dp)) {
                Row(verticalAlignment = Alignment.Top) {
                    Text(item.title, maxLines = 2, overflow = TextOverflow.Ellipsis, fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.weight(1f))
                    Hint(stringResource(R.string.hint_menu)) { ItemMenu(item, actions) }
                }
                Text(stringResource(R.string.failed_label), color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.SemiBold)
                Text(item.error, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall,
                    maxLines = 3, overflow = TextOverflow.Ellipsis)
                Text(item.url, style = MaterialTheme.typography.bodySmall, maxLines = 1, overflow = TextOverflow.Ellipsis,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                Row(Modifier.padding(top = 6.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Hint(stringResource(R.string.hint_retry)) {
                        FilledTonalButton(onClick = { actions.retry(item) }, shape = RoundedCornerShape(10.dp)) {
                            Text(stringResource(R.string.retry))
                        }
                    }
                    Hint(stringResource(R.string.hint_copy_link)) {
                        OutlinedButton(onClick = { actions.copyLink(item) }, shape = RoundedCornerShape(10.dp),
                            contentPadding = PaddingValues(horizontal = 12.dp)) {
                            AppIcon(R.drawable.ic_link, Modifier.size(18.dp), tint = MaterialTheme.colorScheme.onSurface)
                        }
                    }
                }
            }
        }
    }
}

/** Za pretragu: bez velikih slova i kvačica („Džamija" = „dzamija"); đ nema rastav u Unicodeu, pa ručno. */
internal fun foldText(text: String): String =
    Normalizer.normalize(text.lowercase().replace('đ', 'd'), Normalizer.Form.NFKD).replace(MARKS, "")

private val MARKS = Regex("\\p{Mn}+")

/** Sve riječi iz pretrage moraju biti u naslovu ili linku (isto pravilo kao na računaru). */
internal fun searchMatches(item: HistoryItem, query: String): Boolean {
    val words = foldText(query).split(' ', '\t', '\n').filter { it.isNotEmpty() }
    if (words.isEmpty()) return true
    val haystack = foldText("${item.title} ${item.url}")
    return words.all { it in haystack }
}

internal fun startOfToday(): Long = Calendar.getInstance().apply {
    set(Calendar.HOUR_OF_DAY, 0); set(Calendar.MINUTE, 0); set(Calendar.SECOND, 0); set(Calendar.MILLISECOND, 0)
}.timeInMillis
