"""Otvaranje fajlova i foldera: Explorer na Windowsu, Finder na Macu, podrazumijevani player."""

import os
import subprocess
import sys
import threading
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


def reveal(path: str, platform: str = sys.platform, popen=subprocess.Popen) -> None:
    """Otvara Explorer/Finder: fajl je označen, a za folder se otvara sam folder.
    Linux: označavanje fajla nije standardno, pa se otvara folder u kojem je fajl."""
    if not path or not os.path.exists(path):
        return
    if os.path.isfile(path):
        if platform == "win32":
            popen(f'explorer /select,"{os.path.normpath(path)}"')
            return
        if platform == "darwin":
            popen(["open", "-R", path])  # Finder s označenim fajlom
            return
        path = os.path.dirname(path)
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def reveal_all(paths, platform: str = sys.platform, popen=subprocess.Popen, select=None, run=None) -> None:
    """Sve fajlove jednog preuzimanja (video, titlovi, folder poglavlja) označi zajedno u Exploreru, kad su u istom
    folderu kao prvi (glavni) fajl. Na Macu i Linuxu, ili kad Explorer to ne prihvati, kao `reveal` glavnog fajla."""
    existing = [path for path in dict.fromkeys(paths) if path and os.path.exists(path)]
    if not existing:
        return
    main = existing[0]
    folder = os.path.dirname(os.path.abspath(main))
    together = [path for path in existing
                if os.path.normcase(os.path.dirname(os.path.abspath(path))) == os.path.normcase(folder)]
    if platform != "win32" or len(together) < 2 or not os.path.isfile(main):
        reveal(main, platform, popen)
        return

    def show() -> None:
        try:
            (select or _select_in_explorer)(folder, together)
        except OSError:
            popen(f'explorer /select,"{os.path.normpath(main)}"')

    # Shell poziv može potrajati dok se Explorer otvara: ne zadržava prozor programa.
    (run or (lambda job: threading.Thread(target=job, daemon=True).start()))(show)


def _select_in_explorer(folder: str, paths: list[str]) -> None:
    """Explorer s označenim svim `paths` u `folder` (SHOpenFolderAndSelectItems; `explorer /select` prima samo
    jedan fajl)."""
    import ctypes
    from ctypes import wintypes

    shell32, ole32 = ctypes.windll.shell32, ctypes.windll.ole32
    shell32.ILCreateFromPathW.argtypes = [wintypes.LPCWSTR]
    shell32.ILCreateFromPathW.restype = ctypes.c_void_p
    shell32.ILFree.argtypes = [ctypes.c_void_p]
    shell32.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p),
                                                   wintypes.DWORD]
    shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long
    initialized = ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED; nit već može imati COM
    pidls = []
    try:
        parent = shell32.ILCreateFromPathW(os.path.normpath(folder))
        if not parent:
            raise OSError(f"Explorer ne prepoznaje folder {folder}")
        pidls.append(parent)
        items = []
        for path in paths:
            pidl = shell32.ILCreateFromPathW(os.path.normpath(path))
            if pidl:
                pidls.append(pidl)
                items.append(pidl)
        if not items:
            raise OSError("Explorer ne prepoznaje fajlove")
        result = shell32.SHOpenFolderAndSelectItems(parent, len(items), (ctypes.c_void_p * len(items))(*items), 0)
        if result < 0:
            raise OSError(f"SHOpenFolderAndSelectItems: {result & 0xFFFFFFFF:#010x}")
    finally:
        for pidl in pidls:
            shell32.ILFree(pidl)
        if initialized >= 0:
            ole32.CoUninitialize()


def play_file(path: str) -> None:
    """Otvara preuzeti fajl u podrazumijevanom playeru (Filmovi i TV, VLC…)."""
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def power_off(platform: str = sys.platform, popen=subprocess.Popen) -> None:
    """Gasi računar („Kad se sve preuzme → Ugasi računar"). Prije toga program odbrojava 60 s uz „Ne gasi".
    Bez prisile: program koji ima nesačuvan rad sam pita korisnika, kao pri običnom gašenju."""
    if platform == "win32":
        popen(["shutdown", "/s", "/t", "0"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    elif platform == "darwin":
        popen(["osascript", "-e", 'tell application "System Events" to shut down'])
    else:
        popen(["systemctl", "poweroff"])


# Windows: SetThreadExecutionState (ES_CONTINUOUS | ES_SYSTEM_REQUIRED) važi dok ga ista nit ne vrati.
_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001
_awake_process = None  # macOS/Linux: pomoćni proces koji drži računar budnim dok radi


def keep_awake(enabled: bool, platform: str = sys.platform, popen=subprocess.Popen, kernel32=None) -> None:
    """Računar ne zaspi sam od neaktivnosti (zakazano preuzimanje u toku noći). Ekran se i dalje gasi, a ručno
    uspavljivanje (poklopac, dugme) radi kao i inače. Zove se iz glavne niti."""
    global _awake_process
    if platform == "win32":
        if kernel32 is None:
            import ctypes

            kernel32 = ctypes.windll.kernel32
        kernel32.SetThreadExecutionState(_ES_CONTINUOUS | (_ES_SYSTEM_REQUIRED if enabled else 0))
        return
    if not enabled:
        if _awake_process is not None:
            _awake_process.terminate()
            _awake_process = None
        return
    if _awake_process is not None and _awake_process.poll() is None:
        return
    if platform == "darwin":
        command = ["caffeinate", "-i", "-w", str(os.getpid())]  # sam se gasi i kad se program sruši
    else:
        command = ["systemd-inhibit", "--what=idle:sleep", "--who=Video Download", "--why=Zakazano preuzimanje",
                   "--mode=block", "sleep", "infinity"]
    try:
        _awake_process = popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
    except OSError:
        _awake_process = None  # nema alata: zakazivanje i dalje radi dok je računar budan
