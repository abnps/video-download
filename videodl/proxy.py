"""Proxy za čitanje linkova i preuzimanje (spisak iz istraživanja 7.12.2026, D10; bez Qt-a).

Tri izbora, kao kod drugih programa:
- „system": kao sistem (Windows, macOS ili promjenljive HTTP_PROXY…); yt-dlp ga tada sam čita. Isto kao ranije;
- „none": uvijek direktno, i kad sistem ima proxy;
- „manual": adresa koju korisnik upiše (http, https, socks4 ili socks5, po želji s korisnikom i lozinkom).
"""

import time
from urllib.parse import urlsplit

from .ytdlp_update import ensure_ready

PROXY_MODES = ("system", "none", "manual")
DEFAULT_MODE = "system"
# yt-dlp-ova oznaka za „bez proxyja". Prazan tekst ima isto značenje, ali bi se usput izgubio kao „nije zadano".
NO_PROXY = "__noproxy__"
SCHEMES = ("http", "https", "socks4", "socks4a", "socks5", "socks5h")
# „Provjeri vezu": mali fajl na istom serveru s kojeg program ionako provjerava nove verzije.
TEST_URL = "https://github.com/robots.txt"
TEST_TIMEOUT = 15


class ProxyCheckError(Exception):
    """Veza preko izabranog proxyja ne radi; poruka je kratka (bez adrese proxyja i lozinke)."""


def normalize(text: str | None) -> str | None:
    """„adresa:port" ili „šema://[korisnik:lozinka@]adresa:port" → puna adresa; None kad nije ispravna."""
    text = (text or "").strip()
    if not text or any(char.isspace() for char in text):
        return None
    if "://" not in text:
        text = "http://" + text  # najčešće se upiše samo „192.168.1.10:8080"
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:  # npr. port nije broj ili je veći od 65535
        return None
    scheme = parts.scheme.lower()
    if scheme not in SCHEMES or not parts.hostname or not port or parts.path not in ("", "/") \
            or parts.query or parts.fragment:
        return None
    return f"{scheme}://{parts.netloc}"


def ydl_proxy(mode: str, address: str | None) -> str | None:
    """Vrijednost yt-dlp opcije „proxy"; None = sistemski (opcija se ne postavlja).
    Neispravna ručna adresa (npr. oštećena podešavanja) znači sistemski, kao da ništa nije izabrano."""
    if mode == "none":
        return NO_PROXY
    if mode == "manual":
        return normalize(address)
    return None


def check_connection(proxy: str | None, url: str = TEST_URL, timeout: float = TEST_TIMEOUT) -> float:
    """Sekunde do odgovora servera preko izabranog proxyja (`proxy` kao iz `ydl_proxy`).
    Ide kroz yt-dlp, pa važi i za SOCKS, isto kao kod preuzimanja."""
    ensure_ready()
    from yt_dlp import YoutubeDL
    from yt_dlp.networking import Request

    options = {"quiet": True, "no_warnings": True, "socket_timeout": timeout}
    if proxy is not None:
        options["proxy"] = proxy
    started = time.monotonic()
    try:
        with YoutubeDL(options) as ydl, ydl.urlopen(Request(url, method="HEAD")) as response:
            response.read()
    except Exception as exc:  # noqa: BLE001 - svaka greška mreže je odgovor na pitanje „radi li veza"
        raise ProxyCheckError(_short(exc, proxy)) from exc
    return time.monotonic() - started


def _short(exc: Exception, proxy: str | None) -> str:
    message = str(exc).strip() or exc.__class__.__name__
    if proxy and proxy != NO_PROXY:
        message = message.replace(proxy, "proxy")  # adresa može nositi lozinku
        host = urlsplit(proxy).netloc
        if host:
            message = message.replace(host, "proxy")
    return message.splitlines()[0][:200]
