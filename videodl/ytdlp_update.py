"""Ažuriranje samog yt-dlp-a, nezavisno od verzije aplikacije (bez Qt-a).

YouTube i drugi sajtovi se često mijenjaju, a yt-dlp izlazi mnogo češće od ove aplikacije.
Novi yt-dlp se skida sa PyPI-ja (čist Python paket, `py3-none-any.whl`), provjerava po SHA-256
i raspakuje u folder podataka korisnika. `activate()` ga pri pokretanju stavlja ispred verzije
iz instalacije; ako s njim nešto nije u redu, ostaje ona iz paketa.

yt-dlp traži tačnu verziju yt-dlp-ejs (skripte za YouTubeove JS zadatke; 2026.12.6 traži 0.9.0). Ta verzija se
preuzima uz yt-dlp u isti folder; bez nje novi yt-dlp odbija stariju iz paketa („n challenge solving failed",
dio formata može nedostajati). Neuspjeh tog dodatka ne zaustavlja ažuriranje (yt-dlp i tada radi, uz upozorenje).

VIDEODL_YTDLP_URL (testovi) zamjenjuje PyPI drugim izvorom istog oblika.
"""

import hashlib
import importlib.machinery
import json
import os
import re
import shutil
import sys
import threading
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .runtime import user_data_base

PYPI_URL = "https://pypi.org/pypi/yt-dlp/json"
WHEEL_NAME = re.compile(r"^yt_dlp-(\d+(?:\.\d+){1,3}(?:\.dev\d+)?)-py3-none-any\.whl$")
EJS_WHEEL_NAME = re.compile(r"^yt_dlp_ejs-(\d+(?:\.\d+){1,3})-py3-none-any\.whl$")
EJS_PIN = re.compile(r"^yt-dlp-ejs\s*==\s*(\d+(?:\.\d+){1,3})\b")
NIGHTLY = re.compile(r"^\d+(?:\.\d+){2,3}\.dev\d+$")  # noćna verzija na PyPI-ju, npr. 2026.9.27.232945.dev0
CHECK_INTERVAL_SECONDS = 24 * 60 * 60
MAX_WHEEL_BYTES = 64 * 1024 * 1024
STORE_NAME = "yt-dlp"
BAD_SUFFIX = ".neispravna"  # oznaka verzije koja se nije mogla pokrenuti: ne preuzima se ponovo


class YtdlpUpdateError(Exception):
    """Greška ažuriranja yt-dlp-a; `key` je ključ prevoda kad postoji."""

    def __init__(self, message: str, key: str | None = None):
        super().__init__(message)
        self.key = key


@dataclass(frozen=True)
class YtdlpRelease:
    version: str
    url: str
    sha256: str
    size: int
    ejs_version: str | None = None  # yt-dlp-ejs koji ova verzija traži (requires_dist); None = ne zna se


def store_dir() -> Path:
    """Folder podataka korisnika (isti kao za bridge.json), van instalacije koju piše instaler."""
    override = os.environ.get("VIDEODL_DATA_DIR")
    base = Path(override) if override else user_data_base() / "VideoDownload"
    return base / STORE_NAME


def parse_version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", text or "")[:4]) or (0,)


def installed_versions() -> list[str]:
    """Raspakovane verzije u folderu podataka, od najnovije ka starijoj."""
    store = store_dir()
    found = [path.name for path in store.iterdir() if (path / "yt_dlp" / "version.py").is_file()] \
        if store.is_dir() else []
    return sorted(found, key=parse_version, reverse=True)


_ready = threading.Event()
_start_lock = threading.Lock()
_started = False


def start_background() -> None:
    """Aktivira preuzeti yt-dlp i uvozi ga u pozadinskoj niti, da prozor ne čeka (0,5–3 s pri pokretanju).

    Zove se samo pri pravom pokretanju programa, PRIJE nego bilo šta drugo uveze yt-dlp. Ko god ga poslije
    treba, prvo zove `ensure_ready()`.
    """
    global _started
    with _start_lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_warm_up, name="yt-dlp-start", daemon=True).start()


def _warm_up() -> None:
    try:
        activate()
        import yt_dlp  # noqa: F401 - uvoz unaprijed; prvo preuzimanje ga onda ne čeka
    except Exception:  # noqa: BLE001 - greška se ponovi i prijavi pri pravoj upotrebi
        pass
    finally:
        _ready.set()


def ensure_ready() -> None:
    """Čeka pozadinsko učitavanje yt-dlp-a ako je pokrenuto (testovi i browser host ga ne pokreću)."""
    if _started:
        _ready.wait()


def activate() -> str | None:
    """Stavlja preuzeti yt-dlp ispred onog iz paketa. Zove se PRIJE prvog `import yt_dlp`.

    Verzija iz paketa se namjerno ne uvozi radi poređenja: prvi uvoz bi je fiksirao.
    Preuzima se samo ono što je novije od aktivne, pa je najnoviji folder uvijek pravi izbor.
    Nova verzija mora proći i pravu provjeru (napraviti `YoutubeDL` sa zavisnostima iz paketa);
    ako ne prođe, dobija oznaku da se više ne preuzima, a radi prethodna (posljednja ispravna).
    """
    if "yt_dlp" in sys.modules:
        return None  # prekasno: ostaje ono što je već uvezeno
    versions = installed_versions()
    for index, version in enumerate(versions):
        folder = store_dir() / version
        finder = _Finder(str(folder))
        sys.meta_path.insert(0, finder)  # ispred PyInstaller-ovog uvoznika iz paketa
        try:
            import yt_dlp.version

            # PyPI piše „2026.8.19", a paket u sebi „2026.08.19" (noćna: „2026.9.27.232945.dev0" / „2026.09.27.232945"):
            # porede se brojevi, ne tekst. Tekstualno poređenje je svaku takvu verziju proglašavalo neispravnom (4.10.2026).
            if parse_version(yt_dlp.version.__version__) == parse_version(version):
                from yt_dlp import YoutubeDL

                YoutubeDL({"quiet": True, "no_warnings": True}).close()
                # Ostaju samo ova i jedna starija, ispravna, za povratak; sve ranije se briše.
                prune(keep=tuple(versions[index:index + 2]))
                return version
        except Exception:  # noqa: BLE001 - neispravno preuzimanje ne smije oboriti aplikaciju
            pass
        sys.meta_path.remove(finder)
        for name in [name for name in sys.modules if name == "yt_dlp" or name.startswith("yt_dlp.")]:
            del sys.modules[name]
        shutil.rmtree(folder, ignore_errors=True)
        _mark_bad(version)
    return None


def _mark_bad(version: str) -> None:
    try:
        (store_dir() / f"{version}{BAD_SUFFIX}").write_text("", encoding="utf-8")
    except OSError:
        pass


def is_marked_bad(version: str) -> bool:
    return (store_dir() / f"{version}{BAD_SUFFIX}").is_file()


class _Finder:
    """Uvozi paket `yt_dlp` iz zadatog foldera, i u .exe-u gdje je paket zapakovan."""

    def __init__(self, path: str):
        self._path = [path]

    def find_spec(self, name, path=None, target=None):
        top = name.split(".", 1)[0]
        if top not in ("yt_dlp", "yt_dlp_ejs"):
            return None
        # yt_dlp_ejs samo ako ga je updater preuzeo uz ovu verziju; inače None, pa radi onaj iz paketa.
        return importlib.machinery.PathFinder.find_spec(name, self._path if name == top else path, target)


def active_version() -> str:
    """Verzija koja se stvarno koristi (preuzeta ako je aktivirana, inače iz paketa)."""
    try:
        import yt_dlp.version

        return yt_dlp.version.__version__
    except Exception:  # noqa: BLE001 - bez yt-dlp-a nema ni verzije
        return "0"


def pending_version() -> str | None:
    """Preuzeta verzija koja čeka sljedeće pokretanje (novija od one koja sada radi)."""
    for version in installed_versions():
        if parse_version(version) > parse_version(active_version()):
            return version
    return None


def fetch_latest(url: str | None = None, opener=urllib.request.urlopen, timeout: float = 30) -> YtdlpRelease | None:
    """Posljednje izdanje sa PyPI-ja; None kad je već instalirano ono najnovije."""
    url = url or os.environ.get("VIDEODL_YTDLP_URL") or PYPI_URL
    with opener(_request(url), timeout=timeout) as response:
        data = json.loads(response.read(4 * 1024 * 1024).decode("utf-8"))
    version = str((data.get("info") or {}).get("version") or "")
    wheel = next((item for item in data.get("urls") or []
                  if isinstance(item, dict) and WHEEL_NAME.match(item.get("filename") or "")), None)
    if not version or not wheel:
        raise YtdlpUpdateError("PyPI nema wheel paket", key="ytdlp.no_asset")
    ejs = ejs_pin(data.get("info") or {})
    if ejs and version in installed_versions() and not (store_dir() / version / "yt_dlp_ejs").is_dir():
        # yt-dlp je stigao, a yt-dlp-ejs nije (mreža, PyPI): dopuna, bez ponovnog preuzimanja yt-dlp-a
        # (Codexov pregled 6.12.2026: inače bi svaka sljedeća provjera rekla da nema ničeg novog).
        return YtdlpRelease(version, wheel.get("url") or "", str((wheel.get("digests") or {}).get("sha256") or ""),
                            int(wheel.get("size") or 0), ejs)
    if parse_version(version) <= parse_version(active_version()) and not pending_version():
        return None
    if version in installed_versions():
        return None  # već preuzeto, primjenjuje se pri sljedećem pokretanju
    if is_marked_bad(version):
        return None  # ova verzija se kod nas već nije mogla pokrenuti; čeka se sljedeća
    return YtdlpRelease(version, wheel.get("url") or "", str((wheel.get("digests") or {}).get("sha256") or ""),
                        int(wheel.get("size") or 0), ejs)


def fetch_nightly(url: str | None = None, opener=urllib.request.urlopen, timeout: float = 30) -> YtdlpRelease | None:
    """Najnovija noćna verzija sa PyPI-ja (autori yt-dlp-a je preporučuju kad sajt nešto promijeni: popravka stigne
    dan-dva prije redovnog izdanja). None kad nije novija od redovne i od one koja radi. Preuzima se istim putem
    (SHA-256 sa PyPI-ja); čim izađe novija redovna verzija, dnevna provjera prelazi na nju sama."""
    url = url or os.environ.get("VIDEODL_YTDLP_URL") or PYPI_URL
    with opener(_request(url), timeout=timeout) as response:
        data = json.loads(response.read(8 * 1024 * 1024).decode("utf-8"))
    releases = data.get("releases") or {}
    nightly = [version for version in releases if NIGHTLY.match(str(version))]
    if not nightly:
        return None
    version = max(nightly, key=parse_version)
    stable = str((data.get("info") or {}).get("version") or "0")
    if parse_version(version) <= max(parse_version(stable), parse_version(active_version())):
        return None
    if version in installed_versions() or is_marked_bad(version):
        return None
    wheel = next((item for item in releases.get(version) or []
                  if isinstance(item, dict) and WHEEL_NAME.match(item.get("filename") or "")), None)
    if not wheel:
        return None
    # Zavisnosti noćne verzije su samo na njenoj stranici (…/yt-dlp/<verzija>/json); bez nje: bez yt-dlp-ejs.
    try:
        with opener(_request(_version_url(url, version)), timeout=timeout) as response:
            ejs = ejs_pin(json.loads(response.read(4 * 1024 * 1024).decode("utf-8")).get("info") or {})
    except Exception:  # noqa: BLE001 - dodatak; yt-dlp radi i bez njega
        ejs = None
    return YtdlpRelease(version, wheel.get("url") or "", str((wheel.get("digests") or {}).get("sha256") or ""),
                        int(wheel.get("size") or 0), ejs)


def install(release: YtdlpRelease, on_progress: Callable[[int, int], None] | None = None,
            cancel: threading.Event | None = None, opener=urllib.request.urlopen, timeout: float = 60) -> str:
    """Preuzima i raspakuje wheel; vraća verziju koja će raditi od sljedećeg pokretanja."""
    if not re.fullmatch(r"[0-9a-fA-F]{64}", release.sha256):
        raise YtdlpUpdateError("PyPI nije dao SHA-256", key="ytdlp.checksum")
    store = store_dir()
    store.mkdir(parents=True, exist_ok=True)
    wheel = store / f"{release.version}.whl"
    target = store / release.version
    if release.ejs_version and (target / "yt_dlp" / "version.py").is_file() and not (target / "yt_dlp_ejs").is_dir():
        # Dopuna: yt-dlp je već tu (možda i radi), stiže samo yt-dlp-ejs; yt-dlp se ne dira.
        _install_ejs(release.ejs_version, target, cancel, opener, timeout)
        return release.version
    staging = store / f"{release.version}.novi"
    for stale in (wheel, staging):
        shutil.rmtree(stale, ignore_errors=True) if stale.is_dir() else stale.unlink(missing_ok=True)
    try:
        _download(release, wheel, on_progress, cancel, opener, timeout)
        _extract(wheel, staging)
        if release.ejs_version:
            _install_ejs(release.ejs_version, staging, cancel, opener, timeout)
        shutil.rmtree(target, ignore_errors=True)
        staging.rename(target)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    finally:
        wheel.unlink(missing_ok=True)
    # Verzija koja upravo radi ostaje: program je koristi (i njene module učitava tek kad zatrebaju),
    # a ujedno je posljednja ispravna, za povratak ako nova ne prođe provjeru pri pokretanju.
    prune(keep=(release.version,))
    return release.version


def ejs_pin(info: dict) -> str | None:
    """Verzija yt-dlp-ejs koju yt-dlp traži (`requires_dist` sa PyPI-ja, npr. „yt-dlp-ejs==0.9.0; extra == …")."""
    for requirement in info.get("requires_dist") or []:
        match = EJS_PIN.match(str(requirement))
        if match:
            return match.group(1)
    return None


def prune(keep: tuple[str, ...]) -> None:
    """Briše nepotrebne raspakovane verzije; aktivna (ona koja radi sada) se nikad ne briše."""
    keep = (*keep, active_version())
    for version in installed_versions():
        if version not in keep:
            shutil.rmtree(store_dir() / version, ignore_errors=True)


# ---------- interno ----------

def _request(url: str) -> urllib.request.Request:
    parts = urlsplit(url)
    local = parts.hostname in ("127.0.0.1", "localhost")
    if not (parts.scheme == "https" or (parts.scheme == "http" and local)):
        raise YtdlpUpdateError(f"Nesiguran link: {url}")
    from . import __version__

    return urllib.request.Request(url, headers={"User-Agent": f"VideoDownload/{__version__}"})


def _version_url(url: str, version: str, package: str = "yt-dlp") -> str:
    """…/pypi/yt-dlp/json → …/pypi/<package>/<verzija>/json (isti izvor, i u testovima)."""
    base = url[: -len("/json")] if url.endswith("/json") else url.rstrip("/")
    base = base[: -len("/yt-dlp")] if base.endswith("/yt-dlp") else base
    return f"{base}/{package}/{version}/json"


def _install_ejs(version: str, staging: Path, cancel, opener, timeout) -> None:
    """yt-dlp-ejs tražene verzije u isti folder kao yt-dlp (SHA-256 sa PyPI-ja). Greška se ne prenosi dalje:
    yt-dlp i bez njega radi (uz upozorenje), a bolje je imati novi yt-dlp nego ostati na starom."""
    wheel = staging.parent / f"ejs-{version}-{staging.name}.whl"
    try:
        url = _version_url(os.environ.get("VIDEODL_YTDLP_URL") or PYPI_URL, version, "yt-dlp-ejs")
        with opener(_request(url), timeout=timeout) as response:
            data = json.loads(response.read(4 * 1024 * 1024).decode("utf-8"))
        item = next((entry for entry in data.get("urls") or []
                     if isinstance(entry, dict) and EJS_WHEEL_NAME.match(entry.get("filename") or "")), None)
        digest = str(((item or {}).get("digests") or {}).get("sha256") or "")
        if not item or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            return
        _download(YtdlpRelease(version, item.get("url") or "", digest, int(item.get("size") or 0)), wheel,
                  None, cancel, opener, timeout)
        _extract(wheel, staging, package="yt_dlp_ejs")
    except YtdlpUpdateError as exc:
        if str(exc) == "Cancelled":
            raise
    except Exception:  # noqa: BLE001 - dodatak; vidi opis
        pass
    finally:
        wheel.unlink(missing_ok=True)


def _download(release: YtdlpRelease, wheel: Path, on_progress, cancel, opener, timeout) -> None:
    digest = hashlib.sha256()
    done = 0
    with opener(_request(release.url), timeout=timeout) as response, wheel.open("wb") as file:
        total = int(response.headers.get("Content-Length") or release.size or 0)
        while True:
            if cancel is not None and cancel.is_set():
                raise YtdlpUpdateError("Cancelled")
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            done += len(chunk)
            if done > MAX_WHEEL_BYTES:
                raise YtdlpUpdateError("Paket je prevelik", key="ytdlp.failed")
            digest.update(chunk)
            file.write(chunk)
            if on_progress:
                on_progress(done, total)
    if digest.hexdigest().lower() != release.sha256.lower():
        raise YtdlpUpdateError("SHA-256 se ne poklapa", key="ytdlp.checksum")


def _extract(wheel: Path, staging: Path, package: str = "yt_dlp") -> None:
    """Raspakuje samo paket `package` (yt_dlp ili yt_dlp_ejs); imena van njega (npr. ../) se preskaču."""
    staging.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(wheel) as archive:
        members = [name for name in archive.namelist()
                   if (name == f"{package}/" or name.startswith(f"{package}/")) and ".." not in Path(name).parts]
        archive.extractall(staging, members=members)
    if not (staging / package / ("version.py" if package == "yt_dlp" else "__init__.py")).is_file():
        raise YtdlpUpdateError(f"Paket nema {package}", key="ytdlp.failed")
