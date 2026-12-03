"""Native messaging host: veza između browser ekstenzije i aplikacije.

Chrome/Edge pokreću ovaj skript za svaku poruku ekstenzije (i dozvoljavaju to samo
našoj ekstenziji). Skript poruku prosljeđuje aplikaciji preko 127.0.0.1 uz tajni
token iz bridge.json. Ako aplikacija nije pokrenuta, pokreće je i čeka da se javi.

Samo standardna biblioteka: kopira se van projekta i radi bez paketa projekta.
"""

import http.client
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

HOST_NAME = "io.github.abnps.videodownload.bridge"
LEGACY_HOST_NAME = "com.videodl.bridge"
HOST_NAMES = (HOST_NAME, LEGACY_HOST_NAME)
TOKEN_HEADER = "X-VideoDL-Token"
MAX_MESSAGE_BYTES = 16 * 1024 * 1024
LAUNCH_TIMEOUT = 30.0


def data_dir() -> Path:
    override = os.environ.get("VIDEODL_DATA_DIR")
    if override:
        return Path(override)
    # Prenosiva verzija (runtime.portable_dir; ponovljeno jer host radi i sam): browser pokreće host bez
    # VIDEODL_DATA_DIR, a bridge.json je u „Podaci" pored programa (host je u host\, oznaka je iznad).
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        folder = Path(sys.executable).resolve().parent
        for candidate in (folder, folder.parent):
            if (candidate / "portable.txt").is_file():
                return candidate / "Podaci"
    # Isto kao runtime.user_data_base(); ponovljeno jer ovaj fajl mora raditi i sam (bez paketa projekta).
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "VideoDownload"


def bridge_path() -> Path:
    return data_dir() / "bridge.json"


# ---------- protokol browsera: 4 bajta dužine + JSON ----------

def read_message(stream) -> dict | None:
    header = stream.read(4)
    if len(header) < 4:
        return None
    (length,) = struct.unpack("<I", header)
    if length > MAX_MESSAGE_BYTES:
        raise ValueError("Poruka iz browsera je prevelika.")
    body = stream.read(length)
    if len(body) < length:
        return None
    return json.loads(body.decode("utf-8"))


def write_message(stream, message: dict) -> None:
    body = json.dumps(message, ensure_ascii=False).encode("utf-8")
    stream.write(struct.pack("<I", len(body)))
    stream.write(body)
    stream.flush()


# ---------- veza sa aplikacijom ----------

def read_bridge(path: Path | None = None) -> dict | None:
    try:
        data = json.loads(Path(path or bridge_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(data, dict) and isinstance(data.get("port"), int) and isinstance(data.get("token"), str):
        return data
    return None


def call_app(bridge: dict, method: str, path: str, payload: dict | None = None,
             timeout: float = 5.0) -> tuple[int, dict]:
    connection = http.client.HTTPConnection("127.0.0.1", bridge["port"], timeout=timeout)
    try:
        headers = {TOKEN_HEADER: bridge["token"]}
        body = None
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        raw = response.read()
        try:
            data = json.loads(raw.decode("utf-8")) if raw else {}
        except ValueError:
            data = {}
        return response.status, data if isinstance(data, dict) else {}
    finally:
        connection.close()


PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259
ERROR_INVALID_PARAMETER = 87  # OpenProcess: proces s tim brojem ne postoji


def process_gone(pid) -> bool:
    """Windows: proces iz bridge.json sigurno više ne radi (pad, gašenje računara dok je program radio).

    Tada se /ping ne šalje: spajanje na zatvoren lokalni port na Windowsu čeka ~2 s, a to bi kočilo
    popup dodatka i svako pokretanje programa. Na drugim sistemima (odbijanje je trenutno, a broj
    procesa može biti iz drugog prostora, npr. snap) i kad nije sigurno, odlučuje /ping kao i do sada.
    """
    if sys.platform != "win32" or isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ctypes.get_last_error() == ERROR_INVALID_PARAMETER  # npr. tuđi proces (bez prava): ne zna se
    try:
        code = wintypes.DWORD()
        return bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value != STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def find_running_app(path: Path | None = None) -> dict | None:
    bridge = read_bridge(path)
    if bridge is None or process_gone(bridge.get("pid")):
        return None
    try:
        status, data = call_app(bridge, "GET", "/ping", timeout=2.0)
    except OSError:
        return None
    return bridge if status == 200 and data.get("app") == "videodl" else None


def saved_language() -> str | None:
    """Jezik iz podešavanja aplikacije kad ona nije pokrenuta (za popup dodatka)."""
    if os.environ.get("VIDEODL_DATA_DIR"):
        try:
            for line in (data_dir() / "settings.ini").read_text(encoding="utf-8").splitlines():
                if line.startswith("language="):
                    return line.split("=", 1)[1].strip() or None
        except OSError:
            return None
        return None
    if sys.platform == "darwin":
        return _mac_saved_language()
    if sys.platform != "win32":
        return _linux_saved_language()
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\VideoDownload\VideoDownload") as key:
            value, _ = winreg.QueryValueEx(key, "language")
            return str(value) or None
    except OSError:
        return None


def _linux_saved_language(config: Path | None = None) -> str | None:
    """QSettings("VideoDownload", "VideoDownload") na Linuxu piše INI u ~/.config/VideoDownload/VideoDownload.conf.
    Bez uvoza iz paketa: u instalaciji iz izvora host.py je samostalna kopija ovog fajla (isto kao
    runtime.user_config_base: XDG_CONFIG_HOME ili ~/.config)."""
    base = config or Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        text = (base / "VideoDownload" / "VideoDownload.conf").read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    for line in text.splitlines():
        if line.startswith("language="):
            return line.split("=", 1)[1].strip() or None
    return None


# QSettings("VideoDownload", "VideoDownload") na Macu piše plist u ~/Library/Preferences.
MAC_SETTINGS_FILES = ("com.videodownload.VideoDownload.plist", "VideoDownload.VideoDownload.plist")


def _mac_saved_language(preferences: Path | None = None) -> str | None:
    import plistlib

    folder = preferences or Path.home() / "Library" / "Preferences"
    for name in MAC_SETTINGS_FILES:
        try:
            with open(folder / name, "rb") as file:
                value = plistlib.load(file).get("language")
        except (OSError, ValueError, plistlib.InvalidFileException):
            continue
        if value:
            return str(value)
    return None


def launch_app(command: list[str]) -> None:
    options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
               "stderr": subprocess.DEVNULL, "close_fds": True}
    if sys.platform != "win32":
        subprocess.Popen(command, start_new_session=True, **options)
        return
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        # Browser drži host u job objektu; bez izlaska iz njega aplikacija bi se
        # mogla ugasiti zajedno sa hostom.
        subprocess.Popen(command, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:
        subprocess.Popen(command, creationflags=flags, **options)


def handle(message: dict, config: dict, *, bridge_file: Path | None = None, launch=launch_app,
           sleep=time.sleep, clock=time.monotonic, launch_timeout: float = LAUNCH_TIMEOUT) -> dict:
    action = message.get("action") if isinstance(message, dict) else None
    bridge = find_running_app(bridge_file)
    if action == "status":
        language = None
        if bridge is not None:
            try:
                language = call_app(bridge, "GET", "/ping", timeout=2.0)[1].get("language")
            except OSError:
                pass
        return {"ok": True, "running": bridge is not None, "language": language or saved_language()}
    if action != "add":
        return {"ok": False, "code": "connection", "detail": f"unknown action: {action}"}

    launched = False
    if bridge is None:
        launch(config["launch"])
        launched = True
        deadline = clock() + launch_timeout
        while bridge is None and clock() < deadline:
            sleep(0.25)
            bridge = find_running_app(bridge_file)
        if bridge is None:
            return {"ok": False, "launched": True, "code": "app-timeout"}

    try:
        status, data = call_app(bridge, "POST", "/add", message.get("request"))
    except OSError as exc:
        return {"ok": False, "launched": launched, "code": "connection", "detail": str(exc)}
    if status != 200:
        return {"ok": False, "launched": launched, "code": "connection", "detail": data.get("error") or f"HTTP {status}"}
    return {"ok": True, "launched": launched}


def load_config(folder: Path) -> dict:
    return json.loads((folder / "host-config.json").read_text(encoding="utf-8"))


def is_browser_launch(argv: list[str]) -> bool:
    """Da li je program pokrenut kao native messaging host. Chrome/Edge dodaju porijeklo
    („chrome-extension://…/"), Firefox putanju manifesta i ID dodatka. Na Macu je host isti
    izvršni fajl kao aplikacija, pa pokretač po ovome zna šta da radi."""
    return any(arg.startswith("chrome-extension://") or arg == "video-download@abnps.github.io" for arg in argv[1:])


STORE_APP_ID = "VideoDownload"  # Application Id iz AppxManifest.xml (tools/build_msix.py)


def store_launch_command(executable: Path) -> list[str] | None:
    """Store (MSIX) verzija: host je u ...\\WindowsApps\\<ime>_<verzija>_<arh>_<resurs>_<izdavač>\\. Browser ga
    pokreće direktno, bez identiteta paketa; i VideoDownload.exe pokrenut po putanji ne bi ga imao (pa bi nudio
    naše ažuriranje), zato se program otvara preko Starta: shell:AppsFolder\\<ime>_<izdavač>!VideoDownload."""
    folder = executable.parent
    if folder.name.lower() == "host":
        folder = folder.parent  # host je u podfolderu paketa
    if "windowsapps" not in (part.lower() for part in folder.parts[:-1]):
        return None
    parts = folder.name.split("_")
    if len(parts) != 5 or not parts[0] or not parts[4]:
        return None
    return ["explorer.exe", f"shell:AppsFolder\\{parts[0]}_{parts[4]}!{STORE_APP_ID}"]


def current_config() -> dict:
    if getattr(sys, "frozen", False):
        executable = Path(sys.executable).resolve()
        if sys.platform == "darwin":
            # Mac: host je sama aplikacija (…/Video Download.app/Contents/MacOS/Video Download);
            # „open" pokreće paket kao da ga je korisnik otvorio (ikona u Docku, jedan primjerak).
            bundle = next((parent for parent in executable.parents if parent.suffix == ".app"), executable)
            return {"launch": ["open", str(bundle)]}
        if sys.platform != "win32":
            # Linux: host je sam AppImage; pokreće se isti fajl, bez argumenata (obično otvaranje).
            return {"launch": [os.environ.get("APPIMAGE") or str(executable)]}
        # Windows: host\videodl-host.exe, a VideoDownload.exe je folder iznad (starije verzije: isti folder).
        app_folder = executable.parent.parent if executable.parent.name.lower() == "host" else executable.parent
        return {"launch": store_launch_command(executable) or [str(app_folder / "VideoDownload.exe")]}
    return load_config(Path(__file__).resolve().parent)


def main() -> int:
    try:
        message = read_message(sys.stdin.buffer)
        if message is None:
            return 0
        reply = handle(message, current_config())
    except Exception as exc:  # ekstenzija mora dobiti odgovor i kad nešto pukne
        reply = {"ok": False, "code": "connection", "detail": f"host: {exc}"}
    write_message(sys.stdout.buffer, reply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
