"""Registracija native messaging hosta za Chrome, Edge i Firefox, samo za trenutnog korisnika.

Windows: ključevi u HKCU. Mac: manifest u ~/Library/Application Support/<browser>/NativeMessagingHosts.
Linux: manifest u ~/.config/<browser>/NativeMessagingHosts i ~/.mozilla/native-messaging-hosts.

Uklanjanje: python -m videodl.native_messaging --uninstall
"""

import json
import os
import shutil
import sys
from pathlib import Path

from . import native_host
from . import runtime
from .runtime import HOST_DIR, HOST_EXE, PROJECT_ROOT, app_dir, is_frozen, user_config_base, user_data_base

# ID proizlazi iz javnog ključa ("key") u extension/manifest.json.
EXTENSION_ID = "jfgcekfmjipklibljeacchccmebppklp"
# Edge Add-ons daje dodatku svoj ID (paket ide bez polja "key", Partner Center → CRX ID, 19.10.2026);
# program prihvata i dodatak iz prodavnice i onaj učitan iz foldera programa.
EDGE_STORE_EXTENSION_ID = "glikmhiifcloegaachgkhinigmnhnjpo"
CHROMIUM_EXTENSION_IDS = tuple(i for i in (EXTENSION_ID, EDGE_STORE_EXTENSION_ID) if i)


def _chromium_registry_paths(host_name: str) -> tuple[str, str]:
    return (
        rf"Software\Google\Chrome\NativeMessagingHosts\{host_name}",
        rf"Software\Microsoft\Edge\NativeMessagingHosts\{host_name}",
    )


REGISTRY_PATHS = tuple(path for name in native_host.HOST_NAMES for path in _chromium_registry_paths(name))
# Firefox: isti host, ali svoj manifest (allowed_extensions umjesto allowed_origins) i svoj ključ.
FIREFOX_EXTENSION_ID = "video-download@abnps.github.io"


def _firefox_registry_paths(host_name: str) -> tuple[str]:
    return (rf"Software\Mozilla\NativeMessagingHosts\{host_name}",)


FIREFOX_REGISTRY_PATHS = tuple(path for name in native_host.HOST_NAMES for path in _firefox_registry_paths(name))

# Mac: folderi browsera u ~/Library/Application Support. Upisuje se samo za browser koji postoji
# (folder postoji); aplikacija registraciju ponavlja pri svakom pokretanju, pa kasnije instaliran browser
# dobije svoju pri sljedećem pokretanju.
MAC_CHROMIUM_DIRS = ("Google/Chrome", "Microsoft Edge", "Chromium", "BraveSoftware/Brave-Browser")
MAC_FIREFOX_DIR = "Mozilla"
# Linux: isto pravilo; Chromium browseri u ~/.config, Firefox u ~/.mozilla (bez obzira na XDG).
LINUX_CHROMIUM_DIRS = ("google-chrome", "chromium", "microsoft-edge", "BraveSoftware/Brave-Browser")


class TemporaryLocationError(OSError):
    """Mac program radi s privremenog mjesta (otvoren iz .dmg-a ili preko App Translocation): registracija bi
    pokazivala na putanju koja nestaje kad se program zatvori."""


def mac_location_is_temporary(path: Path | str) -> bool:
    text = Path(path).as_posix()  # i na Windowsu (testovi) sa kosim crtama kao na Macu
    return "/AppTranslocation/" in text or text.startswith("/Volumes/")


# Store (MSIX) verzija: folder programa nosi broj verzije i mijenja se pri svakom Store ažuriranju, pa bi
# registracija pokazivala na obrisan folder dok korisnik sam ne pokrene program. Zato browser dobija stalnu
# putanju: App Execution Alias hosta iz paketa (tools/build_msix.py), koji Windows drži u ...\Microsoft\WindowsApps.
STORE_HOST_ALIAS = "abnps-videodl-host.exe"


def store_host_alias(environ=os.environ) -> Path:
    local = environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local) / "Microsoft" / "WindowsApps" / STORE_HOST_ALIAS


def default_install_dir(platform: str = sys.platform) -> Path:
    # Namjerno ne prati VIDEODL_DATA_DIR: registracija je jedna za korisnika.
    return user_data_base(platform) / "VideoDownload" / "native-host"


def registered_host(install_dir: Path | None = None, platform: str = sys.platform) -> Path | None:
    """Program koji je trenutno upisan kao host za browser (iz našeg manifesta), ili None."""
    manifest = Path(install_dir or default_install_dir(platform)) / f"{native_host.HOST_NAME}.json"
    try:
        path = json.loads(manifest.read_text(encoding="utf-8")).get("path")
    except (OSError, ValueError, AttributeError):
        return None
    return Path(path) if isinstance(path, str) and path else None


def portable_may_register(portable: Path, install_dir: Path | None = None, platform: str = sys.platform) -> bool:
    """Prenosiva verzija se upisuje kao host samo kad na računaru nema drugog ispravnog (proba 26.11.2026: probni
    .zip je preuzeo vezu od instalirane Store verzije). Smije kad veze nema, kad je zastarjela (program obrisan,
    USB izvađen) ili kad već pokazuje na ovaj isti prenosivi folder."""
    current = registered_host(install_dir, platform)
    if current is None or not current.exists():
        return True
    try:
        return current.resolve().is_relative_to(Path(portable).resolve())
    except OSError:
        return False


def install_native_host(install_dir: Path | None = None, python_exe: str | None = None,
                        launch_command: list[str] | None = None, set_registry=None,
                        frozen_app_dir: Path | None = None, platform: str = sys.platform,
                        mac_support_dir: Path | None = None, host_executable: Path | None = None,
                        linux_home: Path | None = None) -> Path:
    install_dir = Path(install_dir or default_install_dir(platform))
    install_dir.mkdir(parents=True, exist_ok=True)
    if frozen_app_dir is None and host_executable is None and is_frozen():
        if platform == "darwin":
            host_executable = Path(sys.executable).resolve()  # Mac: host je sama aplikacija
        elif platform.startswith("linux"):
            # Linux: host je sam AppImage (ažuriranje ga mijenja na istom mjestu, pa putanja ostaje ista).
            host_executable = runtime.linux_appimage() or Path(sys.executable).resolve()
        elif platform == "win32" and runtime.is_store_package() and store_host_alias().exists():
            host_executable = store_host_alias()
        else:
            frozen_app_dir = app_dir()

    if host_executable is not None:
        if platform == "darwin" and mac_location_is_temporary(host_executable):
            raise TemporaryLocationError(str(host_executable))
        script = Path(host_executable)
    elif frozen_app_dir is not None:
        # Instalirana Windows verzija: host je poseban program u host\ i sam zna gdje je aplikacija.
        script = Path(frozen_app_dir) / HOST_DIR / HOST_EXE
    else:
        launch_command = launch_command or [_sibling_exe("pythonw.exe"), str(PROJECT_ROOT / "pokreni.pyw")]
        shutil.copyfile(native_host.__file__, install_dir / "host.py")
        (install_dir / "host-config.json").write_text(
            json.dumps({"launch": launch_command}, ensure_ascii=False, indent=2), encoding="utf-8")
        if platform == "win32":
            python_exe = python_exe or _sibling_exe("python.exe")
            # .bat se čita u OEM kodnoj stranici: u njemu smije biti samo ASCII putanja.
            script = install_dir / "host.bat"
            script.write_bytes(f'@echo off\r\n"{_ascii_path(python_exe)}" "%~dp0host.py" %*\r\n'.encode("ascii"))
        else:
            python_exe = python_exe or sys.executable
            script = install_dir / "host.sh"
            script.write_text(f'#!/bin/sh\nexec "{python_exe}" "$(dirname "$0")/host.py" "$@"\n', encoding="utf-8")
            script.chmod(0o755)

    manifests = {}
    firefox_manifests = {}
    for host_name in native_host.HOST_NAMES:
        common = {"name": host_name, "description": "Video Download", "path": str(script), "type": "stdio"}
        manifest = install_dir / f"{host_name}.json"
        manifest.write_text(json.dumps({**common, "allowed_origins": [f"chrome-extension://{i}/" for i in CHROMIUM_EXTENSION_IDS]},
                                       indent=2), encoding="utf-8")
        firefox = install_dir / f"{host_name}.firefox.json"
        firefox.write_text(json.dumps({**common, "allowed_extensions": [FIREFOX_EXTENSION_ID]}, indent=2),
                           encoding="utf-8")
        manifests[host_name] = manifest
        firefox_manifests[host_name] = firefox

    if platform == "win32":
        register = set_registry or _set_registry_default
        for host_name in native_host.HOST_NAMES:
            register(_chromium_registry_paths(host_name), str(manifests[host_name]))
            register(_firefox_registry_paths(host_name), str(firefox_manifests[host_name]))
    elif platform == "darwin" or platform.startswith("linux"):
        targets = (mac_manifest_targets(mac_support_dir, manifests, firefox_manifests) if platform == "darwin"
                   else linux_manifest_targets(linux_home, manifests, firefox_manifests))
        for target, source in targets:
            if target.parent.parent.is_dir():  # browser postoji
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(source, target)
    return manifests[native_host.HOST_NAME]


def mac_manifest_targets(support_dir: Path | None, chrome_manifests: dict[str, Path] | None = None,
                         firefox_manifests: dict[str, Path] | None = None) -> list[tuple[Path, Path | None]]:
    """(gdje browser traži manifest, koji naš manifest ide tamo) za svaki podržani Mac browser."""
    support = Path(support_dir) if support_dir is not None else user_data_base("darwin")
    targets = []
    for host_name in native_host.HOST_NAMES:
        name = f"{host_name}.json"
        targets.extend((support / folder / "NativeMessagingHosts" / name,
                        (chrome_manifests or {}).get(host_name)) for folder in MAC_CHROMIUM_DIRS)
        targets.append((support / MAC_FIREFOX_DIR / "NativeMessagingHosts" / name,
                        (firefox_manifests or {}).get(host_name)))
    return targets


def linux_manifest_targets(home: Path | None, chrome_manifests: dict[str, Path] | None = None,
                           firefox_manifests: dict[str, Path] | None = None) -> list[tuple[Path, Path | None]]:
    """Isto kao mac_manifest_targets, za Linux. `home` zamjenjuje korisnički folder (testovi)."""
    config = Path(home) / ".config" if home is not None else user_config_base()
    home = Path(home) if home is not None else Path.home()
    targets = []
    for host_name in native_host.HOST_NAMES:
        name = f"{host_name}.json"
        targets.extend((config / folder / "NativeMessagingHosts" / name,
                        (chrome_manifests or {}).get(host_name)) for folder in LINUX_CHROMIUM_DIRS)
        targets.append((home / ".mozilla" / "native-messaging-hosts" / name, (firefox_manifests or {}).get(host_name)))
    return targets


def uninstall_native_host(install_dir: Path | None = None, platform: str = sys.platform,
                          mac_support_dir: Path | None = None, linux_home: Path | None = None) -> None:
    if platform == "win32":
        import winreg

        for subkey in REGISTRY_PATHS + FIREFOX_REGISTRY_PATHS:
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, subkey)
            except FileNotFoundError:
                pass
    elif platform == "darwin" or platform.startswith("linux"):
        targets = (mac_manifest_targets(mac_support_dir) if platform == "darwin"
                   else linux_manifest_targets(linux_home))
        for target, _source in targets:
            try:
                target.unlink()
            except FileNotFoundError:
                pass
    shutil.rmtree(install_dir or default_install_dir(platform), ignore_errors=True)


def _sibling_exe(name: str) -> str:
    candidate = Path(sys.executable).with_name(name)
    return str(candidate if candidate.exists() else sys.executable)


def _ascii_path(path: str) -> str:
    if path.isascii():
        return path
    import ctypes

    buffer = ctypes.create_unicode_buffer(32768)
    if ctypes.windll.kernel32.GetShortPathNameW(path, buffer, len(buffer)) and buffer.value.isascii():
        return buffer.value
    raise OSError(f"Putanja do Pythona ima znakove koje .bat fajl ne podržava: {path}")


def _set_registry_default(subkeys, value: str) -> None:
    import winreg

    for subkey in subkeys:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, value)


if __name__ == "__main__":
    if "--uninstall" in sys.argv:
        uninstall_native_host()
        print("Registracija za browser je uklonjena.")
    else:
        print("Registrovano:", install_native_host())
