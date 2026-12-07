"""Otvaranje fajlova i foldera: Explorer na Windowsu, Finder na Macu, podrazumijevani player."""

import os
import subprocess
import sys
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
