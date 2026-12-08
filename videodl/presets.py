"""Predefinisani formati preuzimanja i pretvaranje u yt-dlp opcije."""

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from .i18n import tr
from .ytdl import base_options, reject_live
from .ytdlp_update import ensure_ready


def _ytdlp_utils():
    """yt-dlp se uvozi tek kad zatreba, da pokretanje programa ne čeka njegov uvoz."""
    ensure_ready()
    from yt_dlp import utils

    return utils


# .150B ograničava naslov na 150 bajtova da putanja ne pređe Windows limit.
OUTPUT_NAME = "%(title).150B [%(id)s].%(ext)s"

# Šabloni imena fajla (Preuzimanja → Ime fajla). Dio ispred naslova ostaje prazan kad sajt ne da
# taj podatak (npr. video bez izvođača), pa ime nikad ne počinje sa „NA - ".
# Bez [id] u imenu dva različita videa istog naslova dobiju isto ime: drugi se tada smatra već preuzetim.
NAME_TEMPLATES = {
    "title_id": OUTPUT_NAME,
    "title": "%(title).150B.%(ext)s",
    "artist_title": "%(artist,creator&{} - |).80B%(title).150B.%(ext)s",
    "channel_title": "%(channel,uploader&{} - |).80B%(title).150B.%(ext)s",
    "date_title": "%(upload_date>%Y-%m-%d&{} |)s%(title).150B.%(ext)s",
}
DEFAULT_NAME_TEMPLATE = "title_id"

# Pri istoj rezoluciji prednost imaju H.264 i AAC: takav MP4 se pušta svuda.
_COMPATIBLE = ("fps", "vcodec:h264", "acodec:aac")


@dataclass(frozen=True)
class Preset:
    key: str
    format: str
    format_sort: tuple[str, ...] = ()
    merge_output_format: str | None = None
    audio_codec: str | None = None
    audio_quality: str | None = None
    convert_to: str | None = None  # video se poslije preuzimanja pretvara u ovaj kontejner (npr. "avi")
    ffmpeg_args: tuple[str, ...] = ()  # dodatne ffmpeg opcije za pretvaranje (videa ili zvuka)
    plain: bool = False  # bez omota, titlova i poglavlja (stariji uređaji, npr. auto)

    @property
    def is_audio(self) -> bool:
        return self.audio_codec is not None

    @property
    def keeps_original_audio(self) -> bool:
        """Zvuk ostaje u kodeku sa sajta (npr. Opus, AAC): izvlači se bez ponovnog kodiranja."""
        return self.audio_codec == "best"

    @property
    def is_converted(self) -> bool:
        return self.convert_to is not None

    @property
    def label(self) -> str:
        return tr(f"preset.{self.key}")

    @property
    def short_label(self) -> str:
        return tr(f"preset.{self.key}.short")


# Za auto (Ahmed 18.10.2026, prijateljev Audi Q5 / MMI): stariji auto-sistemi puštaju samo stari spoj, pa se
# pravi tačno kao uzorak koji tamo radi: AVI, MPEG-4 Part 2 (oznaka FMP4), 720×480, 25 fps, stereo MP3 44,1 kHz.
# Slika se smanji bez izobličenja i dopuni crnim trakama. Koder „mpeg4" ima svaki ffmpeg (i na Macu), za razliku
# od libxvid koji yt-dlp sam bira za AVI; ove opcije idu poslije njegovih, pa ih zamijene.
CAR_ARGS = (
    "-c:v", "mpeg4", "-vtag", "FMP4", "-q:v", "3",
    "-vf", "scale=720:480:force_original_aspect_ratio=decrease,pad=720:480:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=25",
    "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", "-ac", "2",
)

# MP3 za auto: sajtovi uglavnom daju zvuk na 48 kHz, a stariji auto-sistemi traže 44,1 kHz; stare ID3 oznake (v2.3)
# i bez slike omota, koju neki ne čitaju ili zbog nje preskoče pjesmu.
CAR_AUDIO_ARGS = ("-ar", "44100", "-ac", "2", "-id3v2_version", "3")

PRESETS: tuple[Preset, ...] = (
    Preset("best", "bv*+ba/b", ("res", *_COMPATIBLE), "mp4"),
    # 4K i 1440p (spisak iz istraživanja 7.12.2026, D10). Sajtovi ih uglavnom daju samo kao VP9 ili AV1, pa je MP4
    # tada s tim kodekom: pušta ga Windows 10/11, noviji telefoni i TV; za stari uređaj je bolji 1080p.
    Preset("2160p", "bv*+ba/b", ("res:2160", *_COMPATIBLE), "mp4"),
    Preset("1440p", "bv*+ba/b", ("res:1440", *_COMPATIBLE), "mp4"),
    Preset("1080p", "bv*+ba/b", ("res:1080", *_COMPATIBLE), "mp4"),
    Preset("720p", "bv*+ba/b", ("res:720", *_COMPATIBLE), "mp4"),
    Preset("480p", "bv*+ba/b", ("res:480", *_COMPATIBLE), "mp4"),
    # Preuzima se do 720p (dovoljno za 720×480, a manje za skinuti), pa se pretvara.
    # Originalni format (Ahmed 29.10.2026): najbolja slika i zvuk u kodecima sa sajta (VP9/AV1, Opus), samo spojeni
    # u MKV, bez ponovnog kodiranja i bez gubitka kvaliteta. MKV prima svaki kodek; poneki stari plejer ga ne pušta.
    Preset("original", "bv*+ba/b", ("res",), "mkv"),
    Preset("car", "bv*+ba/b", ("res:720", *_COMPATIBLE), "mkv", convert_to="avi", ffmpeg_args=CAR_ARGS, plain=True),
    Preset("mp3", "ba/b", audio_codec="mp3", audio_quality="192"),
    Preset("m4a", "ba/b", ("acodec:aac",), audio_codec="m4a"),
    # Zvuk kakav sajt šalje (najčešće Opus ili AAC), bez pretvaranja: najbolji kvalitet i najbrže.
    Preset("audio_original", "ba/b", audio_codec="best"),
    Preset("mp3car", "ba/b", audio_codec="mp3", audio_quality="192", ffmpeg_args=CAR_AUDIO_ARGS, plain=True),
)

DEFAULT_PRESET_KEY = "best"


def get_preset(key: str) -> Preset:
    for preset in PRESETS:
        if preset.key == key:
            return preset
    raise KeyError(key)


def safe_folder_name(name: str, fallback: str = "Plejlista") -> str:
    cleaned = _ytdlp_utils().sanitize_filename(name or "").strip().rstrip(". ")
    return cleaned[:80].rstrip(". ") or fallback


def parse_section(text: str) -> tuple[float, float] | None:
    """„2:30-6:10", „1:02:03 – 1:05:00" ili „90-120" u sekunde; None ako nije ispravno."""
    parts = re.split(r"\s*[-–—]\s*", (text or "").strip())
    if len(parts) != 2:
        return None
    try:
        start, end = (_seconds(part) for part in parts)
    except ValueError:
        return None
    return (start, end) if 0 <= start < end else None


def format_section(section: tuple[float, float] | None) -> str:
    return "–".join(_clock(value) for value in section) if section else ""


def subtitle_languages(language: str) -> list[str]:
    """Jezici titlova po redu želje: jezik aplikacije (za bs i srodni hr, sr), pa engleski."""
    wanted = ["bs", "hr", "sr"] if language == "bs" else [language]
    return [code for code in wanted if code != "en"] + ["en"]


def pick_subtitles(info: dict, wanted: list[str]) -> list[str]:
    """Najviše dva titla: prvi dostupan na jeziku aplikacije (ili srodnom) i engleski; kad nema nijednog,
    jedan na izvornom jeziku videa.

    Ručno napravljeni imaju prednost; kad ih nema, uzimaju se automatski (YouTube ih ima za skoro
    svaki video, i prevedene). Ključevi su tačno onakvi kakve sajt nudi (npr. "en-GB")."""
    manual = [key for key in (info.get("subtitles") or {}) if key != "live_chat"]
    auto = [key for key in (info.get("automatic_captions") or {}) if not key.endswith("-orig")]
    auto += [key for key in (info.get("automatic_captions") or {}) if key.endswith("-orig")]  # zadnja opcija

    def first(codes: list[str]) -> str | None:
        for keys in (manual, auto):
            for code in codes:
                for key in keys:
                    if key == code or key.startswith(code + "-"):
                        return key
        return None

    own = [code for code in wanted if code != "en"]
    chosen = [key for key in (first(own) if own else None, first(["en"]) if "en" in wanted else None) if key]
    if chosen:
        return chosen
    # Rezerva (Ahmed 13.11.2026): nema ni jezika aplikacije ni engleskog, pa jedan titl na jeziku na kojem se
    # u videu govori. Redom: titl na jeziku videa (sajt ga javlja kao "language"), YouTubeov automatski titl
    # izvornog govora ("xx-orig"), a kad sajt jezik ne javlja, prvi ručno napravljen titl.
    spoken = str(info.get("language") or "").strip().lower()
    original = first([spoken.split("-")[0]]) if spoken else None
    original = original or next((key for key in auto if key.endswith("-orig")), None)
    if not original and not spoken and manual:
        original = manual[0]
    return [original] if original else []


def _seconds(text: str) -> float:
    pieces = text.split(":")
    if not 1 <= len(pieces) <= 3 or not all(re.fullmatch(r"\d+(?:[.,]\d+)?", piece) for piece in pieces):
        raise ValueError(text)
    total = 0.0
    for piece in pieces:
        total = total * 60 + float(piece.replace(",", "."))
    return total


def _clock(value: float) -> str:
    whole = int(value)
    hours, rest = divmod(whole, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


# Šta SponsorBlock izreže: plaćena reklama, samoreklama autora i „lajkuj i pretplati se". Uvodi, odjavne
# špice i sl. ostaju (to je dio videa koji neki žele).
SPONSOR_CATEGORIES = ("sponsor", "selfpromo", "interaction")

FRAGMENTS_AT_ONCE = 4  # dijelova HLS/DASH toka koji se preuzimaju istovremeno (bez ograničenja brzine)


def build_ydl_options(preset: Preset, output_dir: str, subfolder: str | None = None,
                      logger=None, *, http_headers: dict[str, str] | None = None,
                      filename_title: str | None = None, source_url: str | None = None,
                      cookiefile: str | None = None, section: tuple[float, float] | None = None,
                      subtitles: bool = False, subtitle_langs: list[str] | None = None,
                      thumbnail: bool = False, ratelimit: int | None = None,
                      name_template: str | None = None, chapters: bool = False,
                      sponsorblock: bool = False, precise_cut: bool = True,
                      number: str | None = None, split_chapters: bool = False,
                      split_dir: str | None = None, embed_subtitles: bool = True,
                      overwrite: bool = False) -> dict:
    target_dir = Path(output_dir)
    if subfolder:
        target_dir /= safe_folder_name(subfolder)
    if preset.plain:
        # Za auto: AVI ne nosi titlove, omot ni poglavlja, a stari MP3 plejeri ne vole omot i poglavlja.
        subtitles = thumbnail = chapters = False

    opts = base_options(logger)
    opts["format"] = preset.format
    opts["outtmpl"] = _escape(str(target_dir)) + os.sep + _with_number(_with_section(
        _with_quality(_output_name(filename_title, source_url, name_template), preset), section), number)
    opts["match_filter"] = reject_live
    if http_headers:
        opts["http_headers"] = dict(http_headers)
    if cookiefile:
        opts["cookiefile"] = cookiefile
    if preset.format_sort:
        opts["format_sort"] = list(preset.format_sort)
    if preset.merge_output_format:
        opts["merge_output_format"] = preset.merge_output_format
        if preset.merge_output_format == "mp4" and not preset.is_converted:
            # I fajl koji nije stigao kao MP4 (npr. .ogv) završi kao MP4 (download.CompatibleMp4PP); ovako
            # yt-dlp prepozna već preuzet MP4 i ne skida ga ponovo.
            opts["final_ext"] = "mp4"
    postprocessors = []
    if thumbnail:
        # Sličica postaje omot fajla (MP3 i MP4); jpg jer ga svi playeri prikazuju.
        opts["writethumbnail"] = True
        postprocessors.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
    if preset.is_audio:
        extract = {"key": "FFmpegExtractAudio", "preferredcodec": preset.audio_codec}
        if preset.audio_quality:
            extract["preferredquality"] = preset.audio_quality
        postprocessors.append(extract)
        if preset.ffmpeg_args:
            opts["postprocessor_args"] = {"extractaudio": list(preset.ffmpeg_args)}
        # Da yt-dlp prepozna već konvertovan fajl i ne preuzima ga ponovo (originalni zvuk nema unaprijed
        # poznatu ekstenziju: zavisi od kodeka sa sajta).
        if not preset.keeps_original_audio:
            opts["final_ext"] = preset.audio_codec
    elif subtitles:
        # Titl ide i u MP4 i kao .srt pored videa: mnogi playeri (Windows Media Player, TV, telefon)
        # ugrađeni titl ne prikazuju sami, a .srt istog imena učitaju odmah. Ručni imaju prednost,
        # a automatski se uzimaju kad ručnih nema; tačne jezike bira download.pick_subtitles.
        opts["writesubtitles"] = True
        opts["writeautomaticsub"] = True
        opts["subtitleslangs"] = list(subtitle_langs or ["en"])
        opts["subtitlesformat"] = "srt/vtt/best"
        postprocessors.append({"key": "FFmpegSubtitlesConvertor", "format": "srt", "when": "before_dl"})
        if embed_subtitles:  # kad se titl upisuje u sliku (burn.py), isključiv titl u fajlu bi bio dupli
            postprocessors.append({"key": "FFmpegEmbedSubtitle", "already_have_subtitle": True})
    # Isječak (section) ima svoje vrijeme: poglavlja i SponsorBlock dijelovi cijelog videa ne bi se poklopili.
    if sponsorblock and not section:
        # SponsorBlock (Ahmed 5.10.2026, isključeno dok ga korisnik ne uključi): baza zajednice o reklamama
        # u YouTube videima. yt-dlp pita sponsor.ajay.app samo s prva 4 znaka heša ID-a videa, pa servis ne
        # zna koji video se preuzima; drugi sajtovi se ne pitaju. Izrezani dijelovi: SPONSOR_CATEGORIES.
        postprocessors.insert(0, {"key": "SponsorBlock", "categories": set(SPONSOR_CATEGORIES),
                                  "when": "after_filter"})
        # Mora prije FFmpegMetadata, da poglavlja u fajlu prate izrezan video (kao u yt-dlp-u).
        postprocessors.append({"key": "ModifyChapters", "remove_sponsor_segments": set(SPONSOR_CATEGORIES)})
    if chapters and not section:
        # Poglavlja (npr. YouTube „0:00 Uvod") ulaze u MP4/MP3; plejer ih prikazuje na traci. Bez poglavlja
        # yt-dlp ovaj korak preskoči, pa nema dodatnog prolaza kroz ffmpeg.
        postprocessors.append({"key": "FFmpegMetadata", "add_chapters": True, "add_metadata": False,
                               "add_infojson": False})
    if thumbnail:
        postprocessors.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    split = split_chapters and not section and not preset.plain
    if split:
        # Poglavlja kao posebni fajlovi (Ahmed 29.10.2026): cijeli fajl ostaje, a pored njega folder s imenom
        # videa i dijelovima „01 - Uvod.mp3". Bez ponovnog kodiranja; video bez poglavlja se ne dijeli.
        postprocessors.append({"key": "FFmpegSplitChapters", "force_keyframes": False})
    if preset.is_converted:
        # Zadnji korak, poslije eventualnog rezanja reklama: pretvaranje u traženi spoj.
        postprocessors.append({"key": "FFmpegVideoConvertor", "preferedformat": preset.convert_to})
        opts["postprocessor_args"] = {"videoconvertor": list(preset.ffmpeg_args)}
        opts["final_ext"] = preset.convert_to
    if postprocessors:
        opts["postprocessors"] = postprocessors
    if split:
        # Folder nosi i ID snimka: dva različita videa istog naslova inače dijele folder i drugi prepiše
        # poglavlja prvog (Codexov pregled 6.12.2026).
        chapter_dir = _escape(str(Path(split_dir) if split_dir else target_dir)) + os.sep + "%(title).100B [%(id)s]"
        opts["outtmpl"] = {"default": opts["outtmpl"],
                           "chapter": chapter_dir + os.sep + "%(section_number)02d - %(section_title).100B.%(ext)s"}
    if section:
        # Samo dio videa. Precizno (podrazumijevano): rez na tačnoj sekundi, uz ponovno kodiranje oko ključnih
        # kadrova. Brzo: bez kodiranja, rez na najbližem ključnom kadru (može početi koju sekundu ranije).
        opts["download_ranges"] = _ytdlp_utils().download_range_func(None, [section])
        opts["force_keyframes_at_cuts"] = bool(precise_cut)
    if overwrite:
        opts["overwrites"] = True  # Postavke → „Ako fajl već postoji": preuzmi ponovo i zamijeni
    if ratelimit:
        opts["ratelimit"] = int(ratelimit)
    else:
        # HLS i DASH dolaze u mnogo malih dijelova: više njih odjednom je brže. Uz ograničenje brzine ostaje
        # jedan po jedan, jer yt-dlp ograničava svaki dio posebno, pa bi zbir prešao limit iz Postavki.
        opts["concurrent_fragment_downloads"] = FRAGMENTS_AT_ONCE
    return opts


def _escape(text: str) -> str:
    # '%' u putanji ili naslovu yt-dlp bi čitao kao dio šablona.
    return text.replace("%", "%%")


# Formati s ograničenom rezolucijom dobijaju oznaku u imenu: isti video u 720p i 1080p su dva fajla,
# a 1080p poslije 720p se ne proglašava „već preuzetim". „Najbolji" i zvuk ostaju bez oznake.
QUALITY_TAGGED = {"2160p": "2160p", "1440p": "1440p", "1080p": "1080p", "720p": "720p", "480p": "480p",
                  "mp3car": "car"}  # MP3 za auto ≠ obični MP3


def _with_quality(template: str, preset: Preset) -> str:
    if preset.key not in QUALITY_TAGGED:
        return template
    return template.replace(".%(ext)s", f" [{QUALITY_TAGGED[preset.key]}].%(ext)s")


def _clock_precise(value: float) -> str:
    """Kao _clock, ali s dijelom sekunde kad ga ima (1.1 s → 0:01.1), da dva isječka unutar iste sekunde
    ne dobiju isto ime. Cijele sekunde izgledaju kao i ranije."""
    text = _clock(value)
    fraction = round(value - int(value), 3)
    if fraction > 0:
        text += f"{fraction:.3f}"[1:].rstrip("0")
    return text


def section_label(section: tuple[float, float] | None) -> str:
    return "–".join(_clock_precise(value) for value in section).replace(":", ".") if section else ""


def playlist_number(index: int, count: int) -> str:
    """Redni broj u plejlisti s vodećim nulama (01…09 ili 001…120), da se fajlovi sortiraju po redu."""
    return str(index).zfill(max(2, len(str(count))))


def _with_number(template: str, number: str | None) -> str:
    """„03 - Naslov [id].mp4": redni broj iz plejliste ispred imena."""
    return f"{number} - {template}" if number else template


def _with_section(template: str, section: tuple[float, float] | None) -> str:
    """Isječak dobija svoje ime, da ne zamijeni cijeli video niti se s njim pomiješa."""
    if not section:
        return template
    return template.replace(".%(ext)s", f" ({section_label(section)}).%(ext)s")


# Parametri linka toka koji se mijenjaju pri svakom otvaranju stranice (potpis, rok važenja, keš): ne određuju
# KOJI je video, pa ne ulaze u otisak. Ostali parametri (npr. ?id=2) ulaze: mogu biti drugi video.
# Isti spisak ima dodatak (VOLATILE_PARAMS u extension/detect.js); test provjerava da su jednaki.
VOLATILE_PARAM_NAMES = (
    "token", "access_token", "auth", "auth_key", "signature", "sig", "hash", "hmac", "md5", "nonce", "expires?",
    "exp", "e", "st", "t", "ts", "timestamp", "ttl", "hdnts", "hdntl", "hdnea", "policy", "key-pair-id",
    "validfrom", "validto", "acl", "_", "cb", "cachebuster", "x-amz-.*", "x-goog-.*")
_VOLATILE_PARAMS = re.compile(f"^(?:{'|'.join(VOLATILE_PARAM_NAMES)})$", re.IGNORECASE)


def _query_part(text: str) -> str:
    """Dekodiran ključ ili vrijednost, s ponovo kodiranim %, & i = (pregled 6.12.2026: „?x=a%26y%3Db" i
    „?x=a&y=b" su dva toka, a ranije su dali isti otisak). Ostali znakovi ostaju kao ranije, pa obični linkovi
    zadržavaju svoj otisak."""
    return text.replace("%", "%25").replace("&", "%26").replace("=", "%3D")


def stream_fingerprint(source_url: str | None) -> str:
    """Kratki otisak direktnog toka: sajt, putanja i parametri koji određuju video (bez privremenih)."""
    parts = urlsplit(source_url or "")
    stable = sorted((key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
                    if not _VOLATILE_PARAMS.match(key))
    # Bez takvih parametara otisak je isti kao u ranijim verzijama, pa se već preuzeti fajl i dalje prepoznaje.
    query = ("?" + "&".join(f"{_query_part(key)}={_query_part(value)}" for key, value in stable)) if stable else ""
    return hashlib.sha1(f"{parts.netloc}{parts.path}{query}".encode("utf-8")).hexdigest()[:8]


def title_identity(title: str) -> str:
    """Naslov onako kako završi u imenu fajla (%(title).150B: prvih 150 bajtova, pa čišćenje znakova),
    bez razlike u velikim i malim slovima (Windows ih ne razlikuje). Isti rezultat = isto ime fajla."""
    cut = (title or "").encode("utf-8")[:150].decode("utf-8", errors="ignore")
    return _ytdlp_utils().sanitize_filename(cut).strip().casefold()


def direct_output_name(filename_title: str, source_url: str | None) -> str:
    """Ime fajla za direktan tok (npr. index.m3u8): nema smislen naslov ni id, pa ime daje naslov
    stranice, a otisak toka razlikuje različite videe istog naslova."""
    title = _ytdlp_utils().sanitize_filename(filename_title).strip()[:120].rstrip(". ") or "Video"
    return f"{_escape(title)} [{stream_fingerprint(source_url)}].%(ext)s"


def _output_name(filename_title: str | None, source_url: str | None, name_template: str | None = None) -> str:
    if not filename_title:
        return NAME_TEMPLATES.get(name_template or DEFAULT_NAME_TEMPLATE, OUTPUT_NAME)
    return direct_output_name(filename_title, source_url)
