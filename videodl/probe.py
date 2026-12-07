"""Čitanje informacija o linku bez preuzimanja: jedan video ili plejlista."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from urllib.parse import urlsplit

from .browser import Cookie, cookie_options, is_cookie_read_error
from .ytdl import (
    LiveStreamError, NotMediaError, base_options, check_media, error_message, impersonate_options, is_live,
    is_obviously_not_media, is_web_url, needs_impersonation,
)
from .pacing import request_sleep
from .sizes import estimate_sizes
from .ytdlp_update import ensure_ready

# yt-dlp se uvozi tek pri prvom čitanju linka (_ydl), da pokretanje programa ne čeka. Testovi mogu ovo
# ime zamijeniti svojom klasom; tada se pravi yt-dlp ne uvozi.
YoutubeDL = None


def _ydl():
    global YoutubeDL
    if YoutubeDL is None:
        ensure_ready()
        from yt_dlp import YoutubeDL as cls

        YoutubeDL = cls
    return YoutubeDL

# Kanal -> tabovi (Videos, Shorts...) -> videi: dva nivoa ugnježdavanja su dovoljna.
MAX_NESTING = 2

_PLAYLIST_TYPES = ("playlist", "multi_video")

Extractor = Callable[[str], dict]


@dataclass(frozen=True)
class Entry:
    url: str
    title: str
    thumbnail: str | None = None
    duration: float | None = None
    adult: bool = False  # yt-dlp age_limit >= 18 (sajt ga označio kao sadržaj samo za odrasle)
    video_id: str | None = None  # ID videa na sajtu (ide u ime fajla): isti video preko dva linka = isti fajl
    # Procijenjena veličina po formatu ((ključ, bajtova), …), samo za jedan video (sizes.py); plejlista je nema.
    sizes: tuple[tuple[str, int], ...] = ()
    channel: str | None = None  # kanal ili autor (Postavke → „Folder po kanalu")


ADULT_AGE = 18


# YouTube je izuzet iz 18+ provjere (Ahmed 26.9.2026): tamo „age_limit" znači starosno ograničen video,
# ne sadržaj za odrasle, pa nema ni prozora ni zamućene sličice.
YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")


def is_youtube(info: dict, url: str | None = None) -> bool:
    extractor = str(info.get("extractor_key") or info.get("ie_key") or info.get("extractor") or "")
    if extractor.lower().startswith("youtube"):
        return True
    host = (urlsplit(url or info.get("webpage_url") or info.get("url") or "").hostname or "").lower()
    return any(host == domain or host.endswith("." + domain) for domain in YOUTUBE_HOSTS)


def is_adult(info: dict, url: str | None = None) -> bool:
    age = info.get("age_limit")
    marked = isinstance(age, int) and not isinstance(age, bool) and age >= ADULT_AGE
    return marked and not is_youtube(info, url)


@dataclass(frozen=True)
class ProbeResult:
    title: str
    entries: tuple[Entry, ...]
    is_playlist: bool
    cookie_warning: bool = False  # kolačići iz Postavki se nisu mogli pročitati: pročitano bez prijave


def probe(url: str, extract: Extractor | None = None, logger=None,
          http_headers: dict[str, str] | None = None, cookies: tuple[Cookie, ...] = (),
          whole_playlist: bool = False, cookie_browser: str | None = None,
          cookie_txt: str | None = None, no_pacing: bool = False, proxy: str | None = None) -> ProbeResult:
    """`whole_playlist`: link videa koji je u plejlisti (watch?v=…&list=…) daje cijelu plejlistu.
    `no_pacing`: Postavke → „Zaštita od blokade" isključena (bez razmaka pri čitanju plejliste).
    `proxy`: yt-dlp opcija „proxy" iz Postavki (proxy.py); None = sistemski."""
    if is_obviously_not_media(url) or not is_web_url(url):
        raise NotMediaError(url)  # .exe, .zip, .pdf…, ili link koji nije http(s): ne treba ni pitati server
    injected = extract is not None
    sleep = request_sleep(url, enabled=not no_pacing)
    extract = extract or _make_extractor(logger, http_headers, cookies, whole_playlist, cookie_browser, cookie_txt, sleep,
                                         proxy=proxy)
    cookie_warning = False
    try:
        info = extract(url)
    except Exception as exc:
        message = "" if injected else error_message(exc)
        impersonate = {}
        if not cookies and (cookie_browser or cookie_txt) and is_cookie_read_error(message):
            # Prijava iz Postavki je dodatak, ne uslov: ako se kolačići browsera ne mogu pročitati (npr. Edge radi),
            # link se čita bez njih, pa javni video prolazi (Ahmed 10.11.2026, x.com uz izabran Edge).
            cookie_browser = cookie_txt = None
            cookie_warning = True
        elif needs_impersonation(message) and (impersonate := impersonate_options()):
            pass  # sajt odbija program (403, Cloudflare): još jednom, sa zahtjevima kao iz browsera
        else:
            raise
        extract = _make_extractor(logger, http_headers, cookies, whole_playlist, cookie_browser, cookie_txt, sleep,
                                  impersonate, proxy)
        info = extract(url)
    title = _title(info, url)
    if info.get("_type") not in _PLAYLIST_TYPES:
        if is_live(info):
            raise LiveStreamError("Live stream")
        check_media(info)
        entry = _entry(info, info.get("webpage_url") or url, sizes=tuple(estimate_sizes(info).items()))
        return ProbeResult(title, (entry,), is_playlist=False, cookie_warning=cookie_warning)
    skipped = []
    entries = tuple(_flatten(info, extract, depth=0, skipped=skipped))
    if skipped and not entries:
        raise LiveStreamError("Live stream")  # npr. tab „Live" kanala: sve stavke su prenosi uživo
    return ProbeResult(title, entries, is_playlist=True, cookie_warning=cookie_warning)


def _flatten(info: dict, extract: Extractor, depth: int, skipped: list) -> Iterator[Entry]:
    for entry in info.get("entries") or ():
        if not entry:
            continue
        if is_live(entry):
            skipped.append(entry)  # prenos uživo u plejlisti ili kanalu se preskače
            continue
        entry_url = entry.get("url") or entry.get("webpage_url")
        if not entry_url:
            continue
        if _is_nested_playlist(entry) and depth < MAX_NESTING:
            nested = extract(entry_url)
            if nested.get("_type") in _PLAYLIST_TYPES:
                yield from _flatten(nested, extract, depth + 1, skipped)
                continue
        yield _entry(entry, entry_url)


def _is_nested_playlist(entry: dict) -> bool:
    if entry.get("_type") in _PLAYLIST_TYPES:
        return True
    # Na YouTube kanalu stavke plejliste su tabovi (YoutubeTab), ne videi.
    return entry.get("_type") == "url" and str(entry.get("ie_key") or "").endswith("Tab")


def _title(info: dict, fallback: str) -> str:
    return info.get("title") or info.get("id") or fallback


def _entry(info: dict, url: str, sizes: tuple[tuple[str, int], ...] = ()) -> Entry:
    duration = info.get("duration")
    return Entry(url, _title(info, url), pick_thumbnail(info),
                 float(duration) if isinstance(duration, (int, float)) and duration > 0 else None,
                 adult=is_adult(info, url), video_id=_video_id(info), sizes=sizes, channel=_channel(info))


def _channel(info: dict) -> str | None:
    """Ime kanala ili autora za podfolder; sajtovi ga zovu različito, a neki ga nemaju."""
    for key in ("channel", "uploader", "creator", "artist"):
        value = info.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _video_id(info: dict) -> str | None:
    value = info.get("id")
    return str(value) if isinstance(value, (str, int)) and str(value) else None


def pick_thumbnail(info: dict) -> str | None:
    """Najmanja sličica koja je još dovoljno oštra za red u listi (širine 160+ px)."""
    thumbnails = [t for t in info.get("thumbnails") or () if isinstance(t, dict) and t.get("url")]
    sized = [t for t in thumbnails if (t.get("width") or 0) >= 160]
    if sized:
        return min(sized, key=lambda t: t["width"])["url"]
    if thumbnails:
        return thumbnails[-1]["url"]  # yt-dlp ih ređa od najlošije ka najboljoj
    return info.get("thumbnail")


def _make_extractor(logger, http_headers: dict[str, str] | None, cookies: tuple[Cookie, ...],
                    whole_playlist: bool = False, cookie_browser: str | None = None,
                    cookie_txt: str | None = None, sleep_requests: float = 0.0,
                    impersonate: dict | None = None, proxy: str | None = None) -> Extractor:
    def extract(url: str) -> dict:
        opts = base_options(logger)
        opts.update(impersonate or {})
        if proxy:
            opts["proxy"] = proxy
        opts["extract_flat"] = "in_playlist"
        if sleep_requests:
            opts["sleep_interval_requests"] = sleep_requests  # plejlista sa strogog sajta (pacing.py)
        if whole_playlist:
            opts["noplaylist"] = False
        if http_headers:
            opts["http_headers"] = dict(http_headers)
        # Kolačići prijave postoje na disku samo dok traje ovo jedno čitanje.
        with cookie_options(cookies, cookie_browser, cookie_txt) as cookie_opts:
            opts.update(cookie_opts)
            with _ydl()(opts) as ydl:
                return ydl.extract_info(url, download=False)

    return extract
