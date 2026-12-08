"""Preuzimanje jedne stavke: ukupan napredak, prekid i čišćenje privremenih fajlova."""

import contextlib
import glob
import hashlib
import os
import re
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from .browser import Cookie, cookie_options, is_cookie_read_error
from .burn import BurnCancelled, BurnError, burn_subtitles as burn_into_picture, can_burn
from .jobs import ItemStatus
from .presets import Preset, build_ydl_options, pick_subtitles, safe_folder_name
from .i18n import (
    MESSAGE_BURN_FAILED, MESSAGE_NO_OUTPUT, MESSAGE_NO_SUBS, MESSAGE_NOT_MEDIA, MESSAGE_SPEECH, MESSAGE_SPEECH_FAILED,
)
from .ytdl import YdlLogger, error_message, impersonate_options, is_network_error, is_web_url, needs_impersonation
from .ytdlp_update import ensure_ready

DOWNLOADING = "downloading"
SUBTITLE_ERROR = "Unable to download video subtitles"
PROCESSING = "processing"

# yt-dlp se uvozi tek pri prvom preuzimanju (_load), da pokretanje programa ne čeka njegov uvoz.
# Testovi mogu YoutubeDL zamijeniti svojom klasom.
YoutubeDL = DownloadCancelled = PostProcessor = None

# Duži ffmpeg koraci; prije njihovog početka prekid još ne ostavlja polovičan izlaz.
# Ključ uzimamo iz klase jer yt-dlp skraćuje ime (FFmpegMergerPP -> "Merger"); puni ga _load.
# Oznake su ključevi prevoda (i18n); prevode se tek pri prikazu u glavnoj niti.
_PP_LABELS: dict[str, str] = {}


def _load() -> None:
    global YoutubeDL, DownloadCancelled, PostProcessor
    if PostProcessor is not None and YoutubeDL is not None:
        return
    ensure_ready()
    from yt_dlp import YoutubeDL as ydl
    from yt_dlp.postprocessor import FFmpegExtractAudioPP, FFmpegMergerPP, PostProcessor as base
    from yt_dlp.utils import DownloadCancelled as cancelled

    if YoutubeDL is None:
        YoutubeDL = ydl
    DownloadCancelled = cancelled
    _PP_LABELS.update({FFmpegMergerPP.pp_key(): "pp.merge", FFmpegExtractAudioPP.pp_key(): "pp.extract_audio"})
    PostProcessor = base


@dataclass(frozen=True)
class Progress:
    phase: str
    fraction: float | None  # ukupno za stavku, 0..1; None kad nije poznato
    speed: float | None = None  # bajtova u sekundi
    eta: int | None = None  # sekundi
    label: str = ""
    # Fajlovi u koje se upravo piše (dijelovi za nastavak): prozor ih pamti uz stavku, i kad se program zatvori
    # usred preuzimanja, da ih obriše ako se stavka ukloni.
    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class DownloadResult:
    status: ItemStatus
    filepath: str | None = None
    message: str = ""
    already_existed: bool = False
    height: int | None = None  # stvarna visina preuzetog videa (oznaka „1080p" u redu); None za zvuk
    cookie_warning: bool = False  # kolačići iz Postavki se nisu mogli pročitati: preuzeto bez prijave
    speech_subtitle: str | None = None  # titl napravljen iz govora (speech.py), pored videa; još nije u slici
    subtitles: bool = False  # uz fajl je stvarno stigao titl (sa sajta ili iz govora), za dostignuće „Titlovano"
    # Prekinut titl iz govora: video je ostao, pa „Pokušaj ponovo" pravi titl iz njega (inače bi samo javio „gotovo").
    speech_pending: bool = False
    # Prekinuto (ručno, zatvaranjem ili pucanjem veze): već preuzeti dijelovi ostaju, pa sljedeći pokušaj nastavlja
    # od mjesta prekida (spisak iz istraživanja 7.12.2026, D10). Prozor ih briše kad se stavka ukloni.
    partials: tuple[str, ...] = ()
    # Ostali fajlovi istog preuzimanja (titlovi pored videa, folder s poglavljima): „Prikaži u folderu" ih označi
    # zajedno s videom (Codexov pregled 6.12.2026).
    extra_files: tuple[str, ...] = ()


class RateBudget:
    """Zajedničko ograničenje brzine: dijeli se na preuzimanja koja STVARNO rade.

    Jedno preuzimanje dobija cijeli limit; kad krene drugo, oba dobijaju pola. yt-dlp za obična
    HTTP preuzimanja čita `ratelimit` iz svojih postavki pri svakom dijelu, pa se udio mijenja
    i usred preuzimanja (HLS dijelovi dobijaju udio koji važi kad počnu)."""

    def __init__(self, bytes_per_second: int):
        self.total = int(bytes_per_second)
        self._active = 0
        self._lock = threading.Lock()

    def join(self) -> None:
        with self._lock:
            self._active += 1

    def leave(self) -> None:
        with self._lock:
            self._active = max(0, self._active - 1)

    def share(self) -> int:
        with self._lock:
            return max(1, self.total // max(1, self._active))


class PartsProgress:
    """Spaja napredak više dijelova (video + zvuk) u jedan ukupan procenat."""

    def __init__(self):
        self._weights: dict[str, float] = {}
        self._fractions: dict[str, float] = {}

    def set_parts(self, formats: list[dict]) -> None:
        ids = [str(f.get("format_id")) for f in formats]
        self._weights = dict(zip(ids, _part_weights(formats)))
        self._fractions = dict.fromkeys(ids, 0.0)

    def update(self, format_id, downloaded: float, total: float | None) -> float | None:
        part = min(downloaded / total, 1.0) if total else None
        key = str(format_id)
        if key not in self._weights:
            return part
        if part is not None:
            self._fractions[key] = part
        total_weight = sum(self._weights.values())
        return sum(w * self._fractions[k] for k, w in self._weights.items()) / total_weight


def _part_weights(formats: list[dict]) -> list[float]:
    # Veličina je najtačnija; bitrate je srazmjeran veličini jer dijelovi traju isto.
    for keys in (("filesize", "filesize_approx"), ("tbr",)):
        values = [next((f[k] for k in keys if f.get(k)), None) for f in formats]
        if all(values):
            return [float(v) for v in values]
    return [1.0] * len(formats)


def _part_label(info: dict) -> str:
    if info.get("vcodec") == "none":
        return "progress.audio"
    if info.get("acodec") == "none":
        return "progress.video"
    return ""


_parts_recorder_class = None


def _parts_recorder():
    """Klasa se pravi tek kad je yt-dlp uvezen (nasljeđuje njegov PostProcessor)."""
    global _parts_recorder_class
    if _parts_recorder_class is None:
        _load()

        class _PartsRecorderPP(PostProcessor):
            """Prije preuzimanja javlja koji se dijelovi (formati) preuzimaju."""

            def __init__(self, on_info: Callable[[dict], None]):
                super().__init__()
                self._on_info = on_info

            def run(self, information):
                self._on_info(information)
                return [], information

        _parts_recorder_class = _PartsRecorderPP
    return _parts_recorder_class


# „MP4" mora biti MP4 (Astrina proba 7.12.2026): kad sajt nudi samo jedan fajl drugog spoja (npr. .ogv sa
# Wikimedije), yt-dlp nema šta spojiti i korisnik dobije .ogv. Ovi kodeci ulaze u MP4 bez ponovnog kodiranja;
# ostali (Theora, VP8, Vorbis…) se pretvaraju u H.264/AAC, isto kao kod titla upisanog u sliku (burn.py).
MP4_VIDEO_CODECS = frozenset({"h264", "hevc", "av1", "vp9", "mpeg4"})
MP4_AUDIO_CODECS = frozenset({"aac", "mp3", "ac3", "eac3", "opus"})


def mp4_args(streams: list[dict]) -> list[str]:
    """ffmpeg opcije koje od ovih staza prave MP4: kopija gdje MP4 prima kodek, inače H.264/AAC."""
    video = [s for s in streams if s.get("codec_type") == "video"
             and not (s.get("disposition") or {}).get("attached_pic")]
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    args = ["-map", "0:V:0?", "-map", "0:a?", "-dn", "-sn"]
    if all(s.get("codec_name") in MP4_VIDEO_CODECS for s in video):
        args += ["-c:v", "copy"]
    else:
        args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
    if all(s.get("codec_name") in MP4_AUDIO_CODECS for s in audio):
        args += ["-c:a", "copy"]
    else:
        args += ["-c:a", "aac", "-b:a", "192k"]
    return args + ["-movflags", "+faststart"]


_mp4_class = None


def _compatible_mp4():
    """Korak poslije preuzimanja koji ne-MP4 fajl pretvara u MP4; pravi se kasno (nasljeđuje yt-dlp-ov ffmpeg)."""
    global _mp4_class
    if _mp4_class is None:
        _load()
        from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor

        class CompatibleMp4PP(FFmpegPostProcessor):
            def __init__(self, is_new: Callable[[], bool]):
                super().__init__()
                self._is_new = is_new

            def run(self, information):
                path = information.get("filepath")
                if not path or os.path.splitext(path)[1].lower() == ".mp4" or not os.path.isfile(path):
                    return [], information
                if not self._is_new():
                    return [], information  # fajl od ranije (npr. .ogv iz starije verzije) se ne dira i ne briše
                streams = self.get_metadata_object(path).get("streams") or []
                stem = os.path.splitext(path)[0]
                # Postojeći MP4 istog imena je drugi video (isti bi yt-dlp prepoznao i ne bi preuzimao): ne dira se.
                target = Path(stem + ".mp4")
                target = str(free_path(target) if target.exists() else target)
                temp = stem + ".temp.mp4"
                self.to_screen(f'Pretvaranje u MP4: "{path}"')
                try:
                    self.run_ffmpeg(path, temp, mp4_args(streams))
                    os.replace(temp, target)
                except BaseException:
                    if os.path.exists(temp):
                        os.remove(temp)
                    raise
                information["filepath"] = target
                information["ext"] = "mp4"
                return [path], information

        _mp4_class = CompatibleMp4PP
    return _mp4_class


def _first_post_process(ydl, pp) -> None:
    """Korak ide PRVI poslije preuzimanja, da se titl, omot i poglavlja upisuju već u MP4."""
    chain = getattr(ydl, "_pps", {}).get("post_process") if isinstance(getattr(ydl, "_pps", None), dict) else None
    if isinstance(chain, list):
        chain.insert(0, pp)
        pp.set_downloader(ydl)
    else:  # druga verzija yt-dlp-a ili zamjena u testu: na kraj lanca
        ydl.add_post_processor(pp, when="post_process")


def clip_subtitle_file(path: str, section: tuple[float, float]) -> None:
    """SRT cijelog videa → SRT isječka: samo rečenice u rasponu, vrijeme pomjereno na početak isječka.
    (Codexov pregled 6.12.2026: titl isječka je zadržao vrijeme izvornog videa i rečenice van raspona.)"""
    from .speech import Line, read_srt, write_srt

    start, end = section
    kept = [Line(max(0.0, line.start - start), min(line.end, end) - start, line.text)
            for line in read_srt(path) if line.end > start and line.start < end]
    write_srt([line for line in kept if line.end > line.start], path)


_clip_subtitles_class = None


def _clip_subtitles():
    """Korak prije preuzimanja (poslije pretvaranja titla u SRT) koji titl reže na isječak; pravi se kasno."""
    global _clip_subtitles_class
    if _clip_subtitles_class is None:
        _load()

        class _ClipSubtitlesPP(PostProcessor):
            def __init__(self, section: tuple[float, float]):
                super().__init__()
                self._section = section

            def run(self, information):
                for sub in (information.get("requested_subtitles") or {}).values():
                    path = (sub or {}).get("filepath")
                    if path and path.lower().endswith(".srt") and os.path.isfile(path):
                        try:
                            clip_subtitle_file(path, self._section)
                        except (OSError, ValueError):
                            pass  # titl ostaje kakav jeste; video je važniji
                return [], information

        _clip_subtitles_class = _ClipSubtitlesPP
    return _clip_subtitles_class


def __getattr__(name: str):
    # `from videodl.download import _PartsRecorderPP` (testovi) dobija istu, kasno napravljenu klasu.
    if name == "_PartsRecorderPP":
        return _parts_recorder()
    raise AttributeError(name)


# Fajlovi titla koje yt-dlp preuzima istim putem kao video (javljaju napredak), ali nisu sam video.
_SUBTITLE_EXTS = (".vtt", ".srt", ".ass", ".ssa", ".ttml", ".dfxp", ".sbv", ".lrc", ".json3", ".srv1", ".srv2",
                  ".srv3")


# „Naslov [id].f137.mp4": slika ili zvuk prije spajanja u jedan fajl (yt-dlp dodaje „.f<format>").
_BEFORE_MERGE = re.compile(r"\.f[0-9A-Za-z_+-]+\.[0-9A-Za-z]+$")


def is_partial_name(name: str) -> bool:
    """Ime dijela nedovršenog preuzimanja (nikad gotovog fajla)."""
    return name.endswith((".part", ".ytdl")) or "-Frag" in name or bool(_BEFORE_MERGE.search(name))


def remove_partials(paths, keep: str | None = None, everything: bool = False) -> None:
    """Briše sačuvane dijelove prekinutog preuzimanja: uz svaki zapamćeni fajl i njegov .ytdl i -FragN.
    Bez `everything` gotov fajl se nikad ne dira (mogao ga je u međuvremenu napraviti drugi posao); privremeni
    folder zvuka („.videodl-…") se briše cijeli. `keep` (npr. gotov fajl stavke) ostaje."""
    keep = os.path.normcase(os.path.abspath(keep)) if keep else None
    for path in paths:
        if keep and os.path.normcase(os.path.abspath(path)) == keep:
            continue
        if os.path.isdir(path):
            if os.path.basename(path).startswith(".videodl-"):
                shutil.rmtree(path, ignore_errors=True)
            continue
        candidates = [path + ".ytdl", *glob.glob(glob.escape(path) + "-Frag*")]
        if everything or is_partial_name(os.path.basename(path)):
            candidates.append(path)
        for candidate in candidates:
            with contextlib.suppress(OSError):
                os.remove(candidate)


class _Attempt:
    def __init__(self, cancel_event: threading.Event, on_progress: Callable[[Progress], None],
                 clock: Callable[[], float] = time.monotonic, min_interval: float = 0.2):
        self._cancel = cancel_event
        self._on_progress = on_progress
        self._clock = clock
        self._min_interval = min_interval
        self._last_emit: float | None = None
        self.parts = PartsProgress()
        # Samo fajlovi koje je OVAJ pokušaj počeo pisati; ranije preuzeti se ne diraju.
        self.touched: set[str] = set()
        self.real_download = False

    def record_parts(self, info: dict) -> None:
        self.parts.set_parts(info.get("requested_formats") or [info])

    def progress_hook(self, d: dict) -> None:
        self._check_cancel()
        if d.get("status") == "finished" and d.get("elapsed") is not None:
            # Isječak (ffmpeg kao preuzimač) ne javlja „downloading", samo „finished" s trajanjem. Fajl koji je
            # već postojao javlja „finished" BEZ trajanja (Astrina proba 7.12.2026: prvi isječak u praznom
            # folderu stajao je kao „Već preuzeto" i nije ušao u istoriju).
            if not str(d.get("filename") or "").lower().endswith(_SUBTITLE_EXTS):
                self.real_download = True
            return
        if d.get("status") != "downloading":
            return
        self.touched.update(p for p in (d.get("tmpfilename"), d.get("filename")) if p)
        if str(d.get("filename") or "").lower().endswith(_SUBTITLE_EXTS):
            # Ponovljen zadatak skida titl iznova i kad video već postoji; to nije novo preuzimanje videa
            # (pregled 6.12.2026: titl se drugi put upisivao u već gotov MP4 i stajalo je „preuzeto").
            return
        self.real_download = True
        info = d.get("info_dict") or {}
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        fraction = self.parts.update(info.get("format_id"), d.get("downloaded_bytes") or 0, total)
        files = tuple(p for p in (d.get("tmpfilename"), d.get("filename")) if p)
        self._emit(Progress(DOWNLOADING, fraction, d.get("speed"), d.get("eta"), _part_label(info), files))

    def postprocessor_hook(self, d: dict) -> None:
        key = d.get("postprocessor")
        _load()
        if d.get("status") != "started" or key == _parts_recorder().pp_key():
            return
        if key in _PP_LABELS:
            self._check_cancel()
        self._emit(Progress(PROCESSING, None, label=_PP_LABELS.get(key, "pp.processing")), force=True)

    def cleanup(self) -> None:
        remove_partials(self.touched, everything=True)

    def keep(self) -> tuple[str, ...]:
        """Prekid: dijelovi (.part, .ytdl, -FragN, slika ili zvuk prije spajanja) ostaju za nastavak. Gotov fajl
        prekinut usred obrade (npr. dok se upisuje omot) briše se kao i ranije, pa se pravi ispočetka."""
        for path in self.touched:
            if not is_partial_name(os.path.basename(path)):
                with contextlib.suppress(OSError):
                    os.remove(path)
        return tuple(sorted(self.touched))

    def _check_cancel(self) -> None:
        if self._cancel.is_set():
            _load()
            raise DownloadCancelled()

    def _emit(self, progress: Progress, force: bool = False) -> None:
        now = self._clock()
        if not force and self._last_emit is not None and now - self._last_emit < self._min_interval:
            return
        self._last_emit = now
        self._on_progress(progress)


def download(url: str, preset: Preset, output_dir: str, subfolder: str | None = None,
             on_progress: Callable[[Progress], None] | None = None,
             cancel_event: threading.Event | None = None, *,
             http_headers: dict[str, str] | None = None,
             filename_title: str | None = None,
             cookies: tuple[Cookie, ...] = (),
             section: tuple[float, float] | None = None,
             subtitles: bool = False,
             subtitle_langs: list[str] | None = None,
             thumbnail: bool = False,
             chapters: bool = False,
             sponsorblock: bool = False,
             ratelimit: "int | RateBudget | None" = None,
             name_template: str | None = None,
             precise_cut: bool = True,
             number: str | None = None,
             cookie_browser: str | None = None,
             cookie_txt: str | None = None,
             split_chapters: bool = False,
             split_dir: str | None = None,
             burn_subtitles: bool = False,
             speech_subtitles: bool = False,
             speech_pending: bool = False,
             impersonate: bool = False,
             overwrite: bool = False,
             proxy: str | None = None,
             _isolated: bool = False) -> DownloadResult:
    """`burn_subtitles` (uz `subtitles`): titl se upisuje u sliku (burn.py) umjesto da stoji pored videa.
    `speech_subtitles` (uz `subtitles`): kad video nema nijedan titl, napravi se iz govora (speech.py). Takav titl
    se ne upisuje u sliku ovdje: program ga prvo pokaže korisniku na pregled (speech_dialogs.py).
    `speech_pending`: prethodni pokušaj je prekinut usred titla iz govora, pa se titl pravi i za postojeći video.
    `impersonate`: zahtjevi izgledaju kao iz browsera (ponovni pokušaj kad sajt odbije program, npr. Cloudflare).
    `overwrite`: već preuzet fajl istog imena se preuzima ponovo i zamjenjuje (inače ostaje i javlja se „Već preuzeto").
    `proxy`: yt-dlp opcija „proxy" iz Postavki (proxy.py); None = sistemski."""
    more = {"precise_cut": precise_cut, "number": number, "cookie_browser": cookie_browser, "cookie_txt": cookie_txt,
            "split_chapters": split_chapters, "split_dir": split_dir, "burn_subtitles": burn_subtitles,
            "speech_subtitles": speech_subtitles, "speech_pending": speech_pending, "impersonate": impersonate,
            "overwrite": overwrite, "proxy": proxy}
    cancel_event = cancel_event or threading.Event()
    if cancel_event.is_set():
        return DownloadResult(ItemStatus.CANCELLED)
    if not is_web_url(url):
        return DownloadResult(ItemStatus.FAILED, message=MESSAGE_NOT_MEDIA)  # samo http(s) ide yt-dlp-u
    if isinstance(ratelimit, RateBudget):
        budget = ratelimit
        budget.join()
        try:
            return download(url, preset, output_dir, subfolder, on_progress, cancel_event, http_headers=http_headers,
                            filename_title=filename_title, cookies=cookies, section=section, subtitles=subtitles,
                            subtitle_langs=subtitle_langs, thumbnail=thumbnail, chapters=chapters,
                            sponsorblock=sponsorblock, ratelimit=_LiveShare(budget), name_template=name_template,
                            **more)
        finally:
            budget.leave()
    if preset.is_audio and not _isolated:
        return _download_audio(url, preset, output_dir, subfolder, on_progress, cancel_event, http_headers=http_headers,
                               filename_title=filename_title, cookies=cookies, section=section, thumbnail=thumbnail,
                               chapters=chapters, sponsorblock=sponsorblock, ratelimit=ratelimit,
                               name_template=name_template, **more)

    _load()  # prije try: except-grane ispod trebaju yt-dlp-ove klase
    attempt = _Attempt(cancel_event, on_progress or (lambda progress: None))
    no_subtitles = False
    try:
        # Kolačići prijave postoje na disku samo dok radi ovo jedno preuzimanje.
        with cookie_options(cookies, cookie_browser, cookie_txt) as cookie_opts:
            live = ratelimit if isinstance(ratelimit, _LiveShare) else None
            opts = build_ydl_options(preset, output_dir, subfolder, YdlLogger(), http_headers=http_headers,
                                     filename_title=filename_title, source_url=url,
                                     section=section, subtitles=subtitles, subtitle_langs=subtitle_langs,
                                     thumbnail=thumbnail, chapters=chapters, sponsorblock=sponsorblock,
                                     ratelimit=live.budget.share() if live else ratelimit,
                                     name_template=name_template, precise_cut=precise_cut, number=number,
                                     split_chapters=split_chapters, split_dir=split_dir,
                                     embed_subtitles=not burn_subtitles, overwrite=overwrite)
            opts.update(cookie_opts)
            if proxy:
                opts["proxy"] = proxy
            if impersonate:
                opts.update(impersonate_options())
            opts["progress_hooks"] = [attempt.progress_hook]
            if live:
                # Udio se osvježava pri svakom javljanju napretka (drugo preuzimanje počelo ili završilo).
                opts["progress_hooks"].append(lambda _d: opts.__setitem__("ratelimit", live.budget.share()))
            opts["postprocessor_hooks"] = [attempt.postprocessor_hook]
            with YoutubeDL(opts) as ydl:
                ydl.add_post_processor(_parts_recorder()(attempt.record_parts), when="before_dl")
                if preset.merge_output_format == "mp4" and not preset.is_audio and not preset.is_converted:
                    _first_post_process(ydl, _compatible_mp4()(lambda: attempt.real_download))
                if section and subtitles and not preset.is_audio:
                    # Poslije pretvaranja u SRT (isti korak „before_dl", dodat ranije), prije ugradnje u MP4.
                    ydl.add_post_processor(_clip_subtitles()(section), when="before_dl")
                if subtitles and not preset.is_audio:
                    # Prvo se pročita koje titlove video ima, pa se uzme najviše jedan po jeziku
                    # (inače bi automatski prevodi dali po titl za svaki traženi jezik).
                    info = ydl.extract_info(url, download=False)
                    chosen = pick_subtitles(info, subtitle_langs or ["en"])
                    ydl.params["subtitleslangs"] = chosen
                    if not chosen:
                        ydl.params["writesubtitles"] = ydl.params["writeautomaticsub"] = False
                        no_subtitles = True
                    info = ydl.process_ie_result(info, download=True)
                else:
                    info = ydl.extract_info(url, download=True)
    except DownloadCancelled:
        return DownloadResult(ItemStatus.CANCELLED, partials=attempt.keep())
    except Exception as exc:  # granica radne niti: svaka greška postaje status stavke
        # yt-dlp ponekad umota prekid u DownloadError; bitno je šta je korisnik tražio.
        if cancel_event.is_set():
            return DownloadResult(ItemStatus.CANCELLED, partials=attempt.keep())
        if not (subtitles and SUBTITLE_ERROR in str(exc)) and is_network_error(error_message(exc)):
            # Veza je pukla: preuzeto ostaje, pa novi pokušaj (sam ili ručni) nastavlja od tog mjesta.
            return DownloadResult(ItemStatus.FAILED, message=error_message(exc), partials=attempt.keep())
        attempt.cleanup()
        if subtitles and SUBTITLE_ERROR in str(exc):
            # yt-dlp zbog neuspjelog titla (npr. HTTP 429) prekida cijelo preuzimanje; video je važniji.
            result = download(url, preset, output_dir, subfolder, on_progress, cancel_event,
                              http_headers=http_headers, filename_title=filename_title, cookies=cookies,
                              section=section, subtitles=False, thumbnail=thumbnail, chapters=chapters,
                              sponsorblock=sponsorblock, ratelimit=ratelimit, name_template=name_template,
                              **{**more, "speech_subtitles": False})
            if result.status == ItemStatus.DONE:
                return DownloadResult(ItemStatus.DONE, result.filepath, MESSAGE_NO_SUBS, result.already_existed,
                                      result.height, result.cookie_warning, extra_files=result.extra_files)
            return result
        message = error_message(exc)
        if not cookies and (cookie_browser or cookie_txt) and is_cookie_read_error(message):
            # Kolačići izabranog browsera se ne mogu pročitati: isto preuzimanje bez prijave (javni video prolazi).
            more.update(cookie_browser=None, cookie_txt=None)
            result = download(url, preset, output_dir, subfolder, on_progress, cancel_event,
                              http_headers=http_headers, filename_title=filename_title, cookies=cookies,
                              section=section, subtitles=subtitles, subtitle_langs=subtitle_langs, thumbnail=thumbnail,
                              chapters=chapters, sponsorblock=sponsorblock, ratelimit=ratelimit,
                              name_template=name_template, _isolated=_isolated, **more)
            return replace(result, cookie_warning=True)
        if not impersonate and needs_impersonation(message) and impersonate_options():
            # Sajt odbija program (403, Cloudflare): isto preuzimanje još jednom, sa zahtjevima kao iz browsera.
            more.update(impersonate=True)
            return download(url, preset, output_dir, subfolder, on_progress, cancel_event,
                            http_headers=http_headers, filename_title=filename_title, cookies=cookies,
                            section=section, subtitles=subtitles, subtitle_langs=subtitle_langs, thumbnail=thumbnail,
                            chapters=chapters, sponsorblock=sponsorblock, ratelimit=ratelimit,
                            name_template=name_template, _isolated=_isolated, **more)
        return DownloadResult(ItemStatus.FAILED, message=message)

    filepath = _final_path(info)
    if not output_is_usable(filepath):
        # yt-dlp je javio uspjeh, ali fajla nema, prazan je ili se ne može pročitati: nije „Završeno".
        return DownloadResult(ItemStatus.FAILED, filepath, MESSAGE_NO_OUTPUT)
    message = MESSAGE_NO_SUBS if no_subtitles else ""
    speech_file = None
    # Samo upravo preuzet video: fajl koji je već postojao možda već ima titl (iz govora ili upisan u sliku).
    # Izuzetak je video čiji je titl iz govora prekinut u prošlom pokušaju (Codexov pregled 3.12.2026).
    if no_subtitles and speech_subtitles and not preset.is_audio and (attempt.real_download or speech_pending):
        speech_file = _speech_subtitle(filepath, (info or {}).get("language"), on_progress, cancel_event)
        if speech_file is None:
            return DownloadResult(ItemStatus.CANCELLED, speech_pending=True)
        message = MESSAGE_SPEECH if speech_file else MESSAGE_SPEECH_FAILED
    if subtitles and not no_subtitles and filepath:
        requested = (info or {}).get("requested_subtitles") or {}
        burned = False
        # Samo za upravo preuzet MP4: fajl koji je već postojao možda već ima titl u slici (bio bi dupli).
        if burn_subtitles and attempt.real_download and can_burn(filepath):
            burned = _burn_first_subtitle(filepath, requested, (info or {}).get("duration"), on_progress, cancel_event)
            if burned is None:
                return DownloadResult(ItemStatus.CANCELLED)
            if not burned:
                message = MESSAGE_BURN_FAILED
        if not burned:
            _plain_name_for_first_subtitle(filepath, requested)
    height = (info or {}).get("height")
    return DownloadResult(ItemStatus.DONE, filepath, message,
                          already_existed=not attempt.real_download,
                          height=height if isinstance(height, int) and height > 0 else None,
                          speech_subtitle=speech_file or None,
                          subtitles=bool(speech_file) or (subtitles and not no_subtitles and not preset.is_audio),
                          extra_files=companion_files(filepath, info))


_SUBTITLE_FILE_EXTS = (".srt", ".vtt", ".ass", ".ssa", ".lrc")


def companion_files(filepath: str | None, info: dict | None = None) -> tuple[str, ...]:
    """Ostali fajlovi istog preuzimanja: titlovi pored videa („Naslov [id].srt", „Naslov [id].en.srt", i titl iz
    govora) i folder s izdvojenim poglavljima (yt-dlp upiše putanju svakog dijela u `chapters`)."""
    if not filepath:
        return ()
    folder, name = os.path.split(filepath)
    stem = os.path.splitext(name)[0] + "."
    try:
        names = sorted(os.listdir(folder or "."))
    except OSError:
        names = []
    found = [os.path.join(folder, other) for other in names
             if other != name and other.startswith(stem) and other.lower().endswith(_SUBTITLE_FILE_EXTS)]
    for chapter in (info or {}).get("chapters") or []:
        part = chapter.get("filepath") if isinstance(chapter, dict) else None
        if isinstance(part, str) and os.path.isfile(part):
            chapter_dir = os.path.dirname(part)
            if chapter_dir not in found and os.path.normcase(chapter_dir) != os.path.normcase(folder):
                found.append(chapter_dir)
    return tuple(found)


def _speech_subtitle(video: str, site_language, on_progress, cancel_event) -> str | None:
    """Titl iz govora pored videa. Putanja = napravljen; "" = nije (nema modela, govora ili greška);
    None = korisnik je prekinuo. Video ostaje kakav jeste u svakom slučaju."""
    from . import speech

    if not speech.engine_available() or not speech.model_ready():
        return ""
    report = on_progress or (lambda progress: None)
    try:
        return speech.transcribe(video, site_language=site_language if isinstance(site_language, str) else None,
                                 on_progress=lambda fraction: report(Progress(PROCESSING, fraction, label="pp.speech")),
                                 cancel=cancel_event)
    except speech.SpeechCancelled:
        return None
    except Exception:  # granica: video je preuzet, titl iz govora je dodatak
        return ""


def _download_audio(url: str, preset: Preset, output_dir: str, subfolder: str | None, on_progress, cancel_event,
                    **options) -> DownloadResult:
    """MP3/M4A: yt-dlp prvo preuzme video (npr. „Naslov [id].mp4"), izvuče zvuk i OBRIŠE taj video. U folderu
    korisnika to bi obrisalo njegov MP4 istog imena (preuzet ranije ili upravo sada kao MP4). Zato posao radi u
    svom skrivenom podfolderu, a pored videa dolazi samo gotov zvučni fajl; postojeći se nikad ne prepisuje."""
    target = Path(output_dir)
    if subfolder:
        target /= safe_folder_name(subfolder)
    # Isto ime za isti link i format: prekinut pa ponovljen posao nastavlja svoje .part fajlove.
    key = hashlib.sha1(f"{url}|{preset.key}|{options.get('section')}".encode("utf-8")).hexdigest()[:10]
    overwrite = options.pop("overwrite", False)  # odnosi se na gotov fajl pored videa, ne na privremeni folder
    work = target / f".videodl-{key}"
    if options.get("split_chapters"):
        options["split_dir"] = str(target)  # dijelovi idu u pravi folder, ne u privremeni (on se briše)
    try:
        work.mkdir(parents=True, exist_ok=True)
        _hide(work)
    except OSError as exc:
        return DownloadResult(ItemStatus.FAILED, message=str(exc))
    result = None

    def report(progress: Progress) -> None:  # prozor pamti privremeni folder, ne fajlove u njemu
        on_progress(replace(progress, files=(str(work),)) if progress.files else progress)

    try:
        result = download(url, preset, str(work), None, on_progress and report, cancel_event, _isolated=True,
                          **options)
        if result.partials:
            result = replace(result, partials=(str(work),))  # prekid: folder ostaje za nastavak
        if result.status != ItemStatus.DONE or not result.filepath:
            return result
        # Poglavlja su već u pravom folderu; ništa iz privremenog foldera (on se briše).
        extra = tuple(path for path in result.extra_files if not Path(path).resolve().is_relative_to(work.resolve()))
        final = target / Path(result.filepath).name
        if final.exists() and not overwrite:
            if output_is_usable(str(final)):
                # Isti zvučni fajl već postoji pored videa: ostaje taj, novi se odbacuje.
                return DownloadResult(ItemStatus.DONE, str(final), result.message, already_existed=True,
                                      cookie_warning=result.cookie_warning, extra_files=extra)
            # Postojeći fajl istog imena je prazan ili oštećen (Codexov pregled 3.12.2026): ne dira se, a novi
            # ispravan fajl dobija slobodno ime umjesto lažnog „Već preuzeto".
            final = free_path(final)
        os.replace(result.filepath, final)
        return DownloadResult(ItemStatus.DONE, str(final), result.message, result.already_existed,
                              cookie_warning=result.cookie_warning, extra_files=extra)
    finally:
        if result is None or result.status == ItemStatus.DONE or not result.partials:
            shutil.rmtree(work, ignore_errors=True)


def free_path(path: Path) -> Path:
    """Prvo slobodno ime pored postojećeg fajla: „Naslov [id] (2).mp3", „Naslov [id] (3).mp3"…"""
    number = 2
    while True:
        candidate = path.with_name(f"{path.stem} ({number}){path.suffix}")
        if not candidate.exists():
            return candidate
        number += 1


def _hide(folder: Path) -> None:
    """Privremeni folder se ne vidi u Exploreru dok posao traje (na Macu ga skriva tačka u imenu)."""
    if os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.SetFileAttributesW(str(folder), 0x2)  # FILE_ATTRIBUTE_HIDDEN


MEDIA_SUFFIXES = frozenset((".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".flv", ".ts", ".3gp",
                            ".mp3", ".m4a", ".aac", ".opus", ".ogg", ".oga", ".wav", ".flac", ".wma"))
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def output_is_usable(path: str | None, ffprobe: str | None = None, run=subprocess.run) -> bool:
    """Gotov fajl postoji, nije prazan i (kad je ffprobe tu) ima bar jedan audio ili video tok."""
    if not path or not os.path.isfile(path) or os.path.getsize(path) == 0:
        return False
    if os.path.splitext(path)[1].lower() not in MEDIA_SUFFIXES:
        return True  # nepoznata vrsta (npr. direktan fajl): dovoljno je da postoji
    from .runtime import find_tool

    ffprobe = ffprobe or find_tool("ffprobe")
    if not ffprobe:
        return True
    try:
        result = run([ffprobe, "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
                     capture_output=True, text=True, timeout=60, creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return True  # ffprobe ne radi: ne proglašavamo ispravan fajl neispravnim
    kinds = {line.strip() for line in result.stdout.splitlines()}
    return result.returncode == 0 and bool(kinds & {"video", "audio"})


def _burn_first_subtitle(video: str, requested: dict, duration, on_progress, cancel_event) -> bool | None:
    """Prvi preuzeti titl (jezik programa, inače engleski) upisuje u sliku videa. True = upisan, pa fajlovi titla
    pored videa više ne trebaju; False = titla nema ili upis nije uspio (titl ostaje pored videa); None = prekinuto."""
    base = os.path.splitext(video)[0]
    files = [path for path in (f"{base}.{language}.srt" for language in requested) if os.path.isfile(path)]
    if not files:
        return False
    report = on_progress or (lambda progress: None)
    report(Progress(PROCESSING, 0.0, label="pp.burn"))
    try:
        burn_into_picture(video, files[0], lambda fraction: report(Progress(PROCESSING, fraction, label="pp.burn")),
                          cancel_event, duration if isinstance(duration, (int, float)) and duration > 0 else None)
    except BurnCancelled:
        return None
    except BurnError:
        return False
    for path in files:
        try:
            os.remove(path)
        except OSError:
            pass
    return True


def _plain_name_for_first_subtitle(video: str, requested: dict) -> None:
    """„Naslov [id].hr.srt" → „Naslov [id].srt": Windows playeri učitaju samo titl s istim imenom kao video.
    Drugi titl (engleski) zadržava oznaku jezika."""
    base = os.path.splitext(video)[0]
    plain = base + ".srt"
    if not requested or os.path.exists(plain):
        return
    first = next(iter(requested))
    candidate = f"{base}.{first}.srt"
    if os.path.isfile(candidate):
        os.replace(candidate, plain)


class _LiveShare:
    """Oznaka da je limit iz zajedničkog budžeta (budžet je već prijavio ovo preuzimanje)."""

    def __init__(self, budget: RateBudget):
        self.budget = budget


def _final_path(info: dict | None) -> str | None:
    if not info:
        return None
    downloads = info.get("requested_downloads") or []
    if downloads:
        return downloads[-1].get("filepath")
    return info.get("filepath")
