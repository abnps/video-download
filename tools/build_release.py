"""Pravi instaler: PyInstaller (aplikacija + host) → alati i dodatak → self-test → Inno Setup → SHA-256.

Pokretanje iz foldera projekta:  python tools/build_release.py
Na GitHubu (posao „Windows paket"): python tools/build_release.py --unsigned — bez privatnog ključa; release.json
potpisuje Ahmed lokalno (tools/sign_windows.py), kao za Mac i Linux.
Izlaz: folder „Build" pored projekta ako postoji (C:\\Video Downloader\\Build, vidljiv Ahmedu), inače
%LOCALAPPDATA%\\VideoDownload-build; VIDEODL_BUILD_DIR ima prednost. Nikad u OneDrive.
"""

import filecmp
import hashlib
import json
import os
import shutil
import stat
import struct
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
# Samo Windows ima %LOCALAPPDATA%; zamjena da se modul može uvesti i na Macu (testovi, build_macos.py).
LOCALAPPDATA = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
sys.path.insert(0, str(PROJECT))

from videodl import __version__  # noqa: E402

# Claude desktop (MSIX) preusmjerava agentove upise u %LOCALAPPDATA%, pa ih Ahmed ne vidi; zato „Build" pored projekta.
_SIBLING_BUILD = PROJECT.parent / "Build"
BUILD = Path(os.environ.get("VIDEODL_BUILD_DIR")
             or (_SIBLING_BUILD if _SIBLING_BUILD.is_dir() else LOCALAPPDATA / "VideoDownload-build"))
DIST = BUILD / "dist"
APP = DIST / "VideoDownload"
INSTALLER_OUT = BUILD / "installer"
ISCC = Path(os.environ.get("VIDEODL_ISCC") or LOCALAPPDATA / "Programs" / "Inno Setup 6" / "ISCC.exe")
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def run(command: list[str], **kwargs) -> None:
    print("›", " ".join(str(part) for part in command[:6]), "…" if len(command) > 6 else "", flush=True)
    subprocess.run(command, check=True, **kwargs)


def make_icon(target: Path) -> None:
    """ICO sa PNG slojevima (podržano od Windowsa Vista), nacrtan istom funkcijom kao ikone dodatka."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QGuiApplication

    sys.path.insert(0, str(PROJECT / "tools"))
    from make_icons import draw

    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    images = []
    for size in ICON_SIZES:
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        draw(size).save(buffer, "PNG")
        images.append((size, bytes(data)))
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries, blobs = b"", b""
    for size, png in images:
        edge = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", edge, edge, 0, 0, 1, 32, len(png), offset + len(blobs))
        blobs += png
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(header + entries + blobs)


def pyinstaller(*args: str) -> None:
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
         "--distpath", str(DIST), "--workpath", str(BUILD / "work"), "--specpath", str(BUILD / "spec"), *args],
        cwd=PROJECT)


def ffmpeg_dir() -> Path | None:
    """Folder sa ffmpeg buildom za paket: VIDEODL_FFMPEG_DIR ili najnoviji raspakovani
    „essentials" u BUILD\\ffmpeg (ili ranije %LOCALAPPDATA%\\VideoDownload-ffmpeg). Upola je manji od „full" builda sa PATH-a,
    a ima sve što aplikacija koristi (lame, x264, aac, mov_text, webp, hls, dash)."""
    override = os.environ.get("VIDEODL_FFMPEG_DIR")
    if override:
        return Path(override)
    for cache in (BUILD / "ffmpeg", LOCALAPPDATA / "VideoDownload-ffmpeg"):
        candidates = sorted(cache.glob("x-ffmpeg-*-essentials_build/*/bin"))
        if candidates:
            return candidates[-1]
    return None


LOCK = PROJECT / "tools" / "build-lock.json"


def load_lock() -> dict:
    return json.loads(LOCK.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# Prenosiva verzija (Ahmed 26.11.2026): isti paket kao instaler, u .zip-u, uz oznaku portable.txt. Program tada sve
# podatke drži u „Podaci" pored sebe (runtime.enable_portable_mode); ažuriranje otvara novi .zip u browseru.
PORTABLE_ZIP = "VideoDownload-Windows-portable.zip"  # stalna kopija (link na sajtu i u ažuriranju)
PORTABLE_NOTE = """Video Download - prenosiva verzija / portable version

[bs] Ova verzija se ne instalira. Pokreni VideoDownload.exe. Podesavanja, red i istorija su u folderu "Podaci"
pored programa, pa mozes nositi cijeli folder (npr. na USB-u). Novu verziju raspakuj preko ovog foldera.
[en] This version needs no installation. Run VideoDownload.exe. Settings, queue and history are in the "Podaci"
folder next to the app, so you can carry the whole folder (e.g. on a USB stick). Extract a new version over this folder.
[de] Diese Version wird nicht installiert. Starte VideoDownload.exe. Einstellungen, Warteschlange und Verlauf liegen
im Ordner "Podaci" neben dem Programm. Eine neue Version entpackst du ueber diesen Ordner.
[es] Esta version no se instala. Ejecuta VideoDownload.exe. Los ajustes, la cola y el historial estan en la carpeta
"Podaci" junto al programa. Descomprime una version nueva sobre esta carpeta.
[fr] Cette version ne s'installe pas. Lance VideoDownload.exe. Les reglages, la file et l'historique sont dans le
dossier "Podaci" a cote du programme. Decompresse une nouvelle version par-dessus ce dossier.

Uklanjanje / Uninstall: zatvori program i obrisi ovaj folder / close the app and delete this folder.
(Ako je ovo jedini Video Download na racunaru, prije brisanja pokreni / If this is the only Video Download
on the computer, first run: VideoDownload.exe --uninstall-browser)

Uslovi koristenja / Terms of use: https://abnps.github.io/video-download/terms.html
Privatnost / Privacy: https://abnps.github.io/video-download/privacy.html
Ne brisi ovaj fajl: po njemu program zna da je prenosiv. / Do not delete this file: it marks the portable version.
"""


def make_portable_zip(app: Path, out_dir: Path, version: str) -> Path:
    """VideoDownload-Windows-portable-<verzija>.zip s folderom „VideoDownload" i oznakom portable.txt, uz .sha256
    i stalnu kopiju bez broja verzije."""
    import zipfile

    target = out_dir / f"VideoDownload-Windows-portable-{version}.zip"
    target.unlink(missing_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(app.rglob("*")):
            if path.is_file():
                archive.write(path, Path("VideoDownload") / path.relative_to(app))
        archive.writestr("VideoDownload/portable.txt", PORTABLE_NOTE.replace("\n", "\r\n"))
    digest = sha256_file(target)
    Path(f"{target}.sha256").write_text(f"{digest}  {target.name}\n", encoding="ascii")
    shutil.copyfile(target, out_dir / PORTABLE_ZIP)
    return target


def write_version_file(target: Path, exe_name: str, description: str, version: str = __version__) -> Path:
    """Podaci o verziji u .exe (Svojstva → Detalji): naziv proizvoda i ista verzija u svim fajlovima. SignPath (besplatni
    potpis za otvoreni kod, Ahmed 26.11.2026) traži da su postavljeni na svakom potpisanom fajlu."""
    numbers = [int(part) for part in version.split(".") if part.isdigit()][:4]
    numbers += [0] * (4 - len(numbers))
    fixed = tuple(numbers)
    strings = {
        "CompanyName": "abnps", "FileDescription": description, "FileVersion": version,
        "InternalName": exe_name.removesuffix(".exe"), "LegalCopyright": "GPL-3.0 – github.com/abnps/video-download",
        "OriginalFilename": exe_name, "ProductName": "Video Download", "ProductVersion": version,
    }
    table = ",\n        ".join(f"StringStruct({key!r}, {value!r})" for key, value in strings.items())
    target.write_text(
        "VSVersionInfo(\n"
        f"  ffi=FixedFileInfo(filevers={fixed}, prodvers={fixed}, mask=0x3f, flags=0x0, OS=0x40004,\n"
        "                    fileType=0x1, subtype=0x0, date=(0, 0)),\n"
        "  kids=[\n"
        "    StringFileInfo([StringTable('040904B0', [\n"
        f"        {table}])]),\n"
        "    VarFileInfo([VarStruct('Translation', [1033, 1200])])\n"
        "  ]\n"
        ")\n", encoding="utf-8")
    return target


def tool_source(name: str) -> Path:
    """ffmpeg/ffprobe SAMO iz pripremljenog „essentials" builda (nikad tiho sa PATH-a), node sa PATH-a."""
    if name in ("ffmpeg", "ffprobe"):
        folder = ffmpeg_dir()
        path = folder / f"{name}.exe" if folder else None
        if not path or not path.is_file():
            raise SystemExit(f"{name} iz pripremljenog builda nije pronađen (VIDEODL_FFMPEG_DIR ili "
                             "Build\\ffmpeg); build ne uzima drugi sa PATH-a.")
        return path
    found = shutil.which(name)
    if not found:
        raise SystemExit(f"Alat {name} nije na PATH-u; potreban je za paket.")
    return Path(found).resolve()


def same_version(installed: str | None, wanted: str) -> bool:
    """Ista verzija i kad je zapis drukčiji: yt-dlp sa PyPI-ja za sebe kaže „2026.12.06", a pip i spisak „2026.12.6"."""
    if installed is None:
        return False
    try:
        from packaging.version import InvalidVersion, Version
    except ImportError:
        return installed == wanted
    try:
        return Version(installed) == Version(wanted)
    except InvalidVersion:
        return installed == wanted


def verify_environment(lock: dict | None = None) -> list[str]:
    """Razlike između okruženja i build-lock.json (prazno = sve odgovara)."""
    import importlib.metadata

    lock = lock or load_lock()
    problems = []
    python = f"{sys.version_info.major}.{sys.version_info.minor}"
    if python != lock["python"]:
        problems.append(f"Python {python}, a traži se {lock['python']}")
    for package, version in lock["packages"].items():
        try:
            installed = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            installed = None
        if not same_version(installed, version):
            problems.append(f"{package} {installed or 'nije instaliran'}, a traži se {version}")
    for name, spec in lock["tools"].items():
        try:
            digest = sha256_file(tool_source(name))
        except SystemExit as exc:
            problems.append(str(exc))
            continue
        if digest != spec["sha256"]:
            problems.append(f"{name}: SHA-256 {digest[:12]}…, a traži se {spec['sha256'][:12]}… ({spec['version']})")
    return problems


def run_checks() -> None:
    """Svi Python i JS testovi prije pakovanja; izlaz ide u build folder uz izdanje.
    VIDEODL_SKIP_CHECKS=1 samo za hitne slučajeve (i tada se upisuje da su preskočeni)."""
    report = BUILD / "checks.txt"
    BUILD.mkdir(parents=True, exist_ok=True)
    if os.environ.get("VIDEODL_SKIP_CHECKS") == "1":
        report.write_text("PRESKOČENO (VIDEODL_SKIP_CHECKS=1)\n", encoding="utf-8")
        print("› testovi PRESKOČENI", flush=True)
        return
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONIOENCODING": "utf-8"}
    python = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=PROJECT, env=env,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    node = subprocess.run(["node", "--test", "tests/extension/*.test.mjs", "tests/site/*.test.mjs"], cwd=PROJECT, env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False)
    report.write_text(f"Python testovi (izlaz {python.returncode}):\n{python.stderr}\n\n"
                      f"JS testovi (izlaz {node.returncode}):\n{node.stdout}\n", encoding="utf-8")
    if python.returncode != 0 or node.returncode != 0:
        raise SystemExit(f"Testovi nisu prošli; vidi {report}")
    print("› testovi prošli", flush=True)


def copy_tool(name: str) -> Path:
    source = tool_source(name)
    print(f"› {name}: {source}", flush=True)
    target = APP / "tools" / f"{name}.exe"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return target


def write_manifest(lock: dict) -> None:
    """BUILD-MANIFEST.json u paketu: tačne verzije i SHA-256 svega što je ugrađeno (za licence i provjeru)."""
    import importlib.metadata

    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT, capture_output=True, text=True,
                                check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = ""
    manifest = {
        "app": __version__, "commit": commit, "python": sys.version.split()[0],
        "packages": {name: importlib.metadata.version(name) for name in lock["packages"]},
        "tools": {name: {"version": spec["version"], "source": spec["source"],
                         "sha256": sha256_file(APP / "tools" / f"{name}.exe")} for name, spec in lock["tools"].items()},
    }
    (APP / "BUILD-MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


def write_legal(target: Path | None = None, installer_documents: bool = True) -> None:
    """Licence komponenti (puni tekstovi), pravni dokumenti na 5 jezika i stranica ugovora za instaler.
    `target` je folder paketa (Windows: APP; Mac: priprema za .app); Mac nema Inno instaler pa ni njegove dokumente."""
    import importlib.metadata

    from videodl import legal
    from videodl.i18n import LANGUAGES

    target = target or APP
    licenses = target / "licenses"
    licenses.mkdir(parents=True, exist_ok=True)
    for source in (PROJECT / "installer" / "licenses").iterdir():
        shutil.copy2(source, licenses / source.name)  # GPL-3.0, LGPL-3.0, Node.js
    for distribution in legal.PYTHON_DISTRIBUTIONS:
        files = importlib.metadata.distribution(distribution).files or []
        for entry in files:
            name = Path(str(entry)).name
            if _license_entry(entry):
                shutil.copy2(entry.locate(), licenses / f"{distribution}-{name}")
    shutil.copy2(legal.python_license_path(), licenses / "Python-LICENSE.txt")
    missing = [component.name for component in legal.COMPONENTS if not legal.license_files(component, licenses)]
    if missing:
        raise SystemExit(f"Nedostaje tekst licence za: {', '.join(missing)}")
    (target / "THIRD-PARTY-NOTICES.txt").write_text(legal.notices_text(licenses), encoding="utf-8")

    if not installer_documents:
        return
    documents = target / "legal"
    documents.mkdir(parents=True, exist_ok=True)
    for language in LANGUAGES:
        for kind, _key in legal.DOCUMENTS:
            shutil.copy2(legal.document_path(kind, language), documents / f"{kind}_{language}.txt")
        # Inno Setup čita UTF-8 samo sa BOM-om.
        agreement = legal.agreement_text(language).replace("\r\n", "\n").replace("\n", "\r\n")
        (documents / f"agreement_{language}.txt").write_bytes(b"\xef\xbb\xbf" + agreement.encode("utf-8"))


# Dijelovi koje PyInstaller pokupi, a program ih nikad ne učita (plan 1.0, tačka 9: manji instaler, 3.10.2026):
# softverski OpenGL (Qt Widgets ga ne koristi), virtuelna tastatura na ekranu i QML/Quick koje samo ona vuče,
# PDF dodatak za slike i Qt prevodi (program nema QTranslator; tekstove daje videodl/i18n.py).
UNUSED_QT = (
    "PySide6/opengl32sw.dll", "PySide6/Qt6Pdf.dll", "PySide6/Qt6Qml.dll", "PySide6/Qt6QmlMeta.dll",
    "PySide6/Qt6QmlModels.dll", "PySide6/Qt6QmlWorkerScript.dll", "PySide6/Qt6Quick.dll",
    "PySide6/Qt6VirtualKeyboard.dll", "PySide6/plugins/platforminputcontexts", "PySide6/plugins/imageformats/qpdf.dll",
    "PySide6/translations",
)
# Python paketi koje neki paket opciono uvozi, a u programu se nikad ne učitaju (yt-dlp koristi Cryptodome).
# faster-whisper uvozi PyAV i huggingface_hub, ali zvuk čita ffmpeg, a model preuzima speech.py (−80 MB).
UNUSED_MODULES = ("cryptography", "Crypto", "av", "huggingface_hub", "hf_xet", "httpx",
                  # ONNX Runtime-ovi alati za modele (crtanje, mjerenje) vuku matplotlib, Pillow i psutil (−27 MB)
                  "onnxruntime.transformers", "onnxruntime.tools", "onnxruntime.quantization", "matplotlib", "PIL",
                  "contourpy", "kiwisolver", "dateutil", "psutil")
# Titl iz govora (speech.py uvozi faster_whisper tek kad zatreba): kod i silero VAD model (onnx).
SPEECH_ARGS = ("--hidden-import", "faster_whisper", "--collect-data", "faster_whisper",
               "--collect-binaries", "ctranslate2", "--collect-binaries", "onnxruntime")


def _license_entry(entry) -> bool:
    """Tekst licence paketa: u *.dist-info (i njegovom „licenses") ili u korijenu paketa (onnxruntime ga drži
    tamo, s ThirdPartyNotices.txt). Dublje licence (npr. numpy/…/LICENSE.md) su već sažete u glavnoj."""
    parts = Path(str(entry)).parts
    name = parts[-1].upper()
    if not name.startswith(("LICENSE", "LICENCE", "NOTICE", "COPYING", "THIRDPARTYNOTICES")):
        return False
    return (parts[0].endswith(".dist-info") and len(parts) <= 3) or len(parts) == 2


def trim_package() -> int:
    """Briše nekorištene dijelove iz paketa; vraća uštedu u bajtovima. Self-test poslije provjerava prozor."""
    saved = 0
    for relative in UNUSED_QT:
        path = APP / "_internal" / relative
        if path.is_dir():
            saved += sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
            shutil.rmtree(path)
        elif path.is_file():
            saved += path.stat().st_size
            path.unlink()
    return saved


def verify_package() -> None:
    """Prekinut build je jednom ostavio male fajlove pune nula (ikone dodatka, DRM skripte)."""
    problems = []
    for root, target in ((PROJECT / "extension", APP / "extension"),
                         (PROJECT / "videodl" / "assets", APP / "_internal" / "videodl" / "assets")):
        for source in root.rglob("*"):
            if source.is_file() and source.name != "package.json":
                copy = target / source.relative_to(root)
                if not copy.is_file() or not filecmp.cmp(source, copy, shallow=False):
                    problems.append(str(copy.relative_to(APP)))
    for path in APP.rglob("*"):
        if path.is_file() and 0 < path.stat().st_size <= 64 * 1024 and not path.read_bytes().strip(b"\0"):
            problems.append(str(path.relative_to(APP)))
    if problems:
        raise SystemExit("Paket je oštećen (razlika ili same nule): " + ", ".join(sorted(set(problems))))


def clean_output(path: Path) -> None:
    """Ukloni stari izlaz i kad kopirane ikone imaju Windows atribut samo za čitanje."""
    if BUILD.resolve() not in path.resolve().parents:
        raise SystemExit(f"Izlaz za brisanje nije unutar build foldera: {path}")
    if not path.exists():
        return

    def retry_readonly(func, failed_path, error):
        if not isinstance(error, PermissionError):
            raise error
        os.chmod(failed_path, stat.S_IWRITE)
        func(failed_path)

    shutil.rmtree(path, onexc=retry_readonly)


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Windows instaler (vidi opis modula).")
    parser.add_argument("--unsigned", action="store_true",
                        help="bez potpisa release.json (GitHub); potpis poslije: tools/sign_windows.py")
    args = parser.parse_args(argv)
    if not ISCC.is_file():
        raise SystemExit(f"Inno Setup nije pronađen: {ISCC}")
    from videodl import release_signing

    if not args.unsigned:
        signing_key = release_signing.load_key()  # bez privatnog ključa nema izdanja (provjeri prije dugog builda)
        if release_signing.public_key_hex(signing_key) not in release_signing.PUBLIC_KEYS:
            raise SystemExit("Privatni ključ ne odgovara javnom ključu ugrađenom u aplikaciju.")
    lock = load_lock()
    problems = verify_environment(lock)
    if problems:
        raise SystemExit("Okruženje se ne slaže s tools/build-lock.json:\n  " + "\n  ".join(problems))
    run_checks()
    clean_output(DIST)
    clean_output(INSTALLER_OUT)
    icon = BUILD / "icon.ico"
    make_icon(icon)

    app_version = write_version_file(BUILD / "version-app.txt", "VideoDownload.exe", "Video Download")
    host_version = write_version_file(BUILD / "version-host.txt", "videodl-host.exe", "Video Download browser bridge")
    pyinstaller("--windowed", "--name", "VideoDownload", "--icon", str(icon), "--version-file", str(app_version),
                "--add-data", f"{PROJECT / 'videodl' / 'assets'}{os.pathsep}videodl/assets",
                "--collect-data", "yt_dlp_ejs", "--collect-all", "curl_cffi", *SPEECH_ARGS,
                *[arg for module in UNUSED_MODULES for arg in ("--exclude-module", module)],
                str(PROJECT / "pokreni.pyw"))
    print(f"Uklonjeno nekorištenih Qt dijelova: {trim_package() / 1_048_576:.1f} MB")
    # Host za browser: onedir u host\ (bez raspakivanja pri svakom kliku; ~0,15 s umjesto ~0,8 s).
    pyinstaller("--onedir", "--console", "--name", "videodl-host", "--icon", str(icon), "--version-file", str(host_version),
                str(PROJECT / "videodl" / "native_host.py"))
    shutil.move(str(DIST / "videodl-host"), APP / "host")

    # Dodatak ide bez razvojnog package.json-a.
    shutil.copytree(PROJECT / "extension", APP / "extension", ignore=shutil.ignore_patterns("package.json"))
    for tool in ("ffmpeg", "ffprobe", "node"):
        copy_tool(tool)
    write_manifest(lock)
    write_legal()
    verify_package()

    report = BUILD / "self-test.json"
    report.unlink(missing_ok=True)
    result = subprocess.run([str(APP / "VideoDownload.exe"), "--self-test", str(report)], timeout=120)
    checks = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
    print("self-test:", json.dumps(checks, ensure_ascii=False))
    if result.returncode != 0 or not checks.get("ok") or checks.get("version") != __version__:
        raise SystemExit("Self-test spakovane aplikacije nije prošao.")

    run([str(ISCC), "/Q", f"/DAppVersion={__version__}", f"/DSourceDir={APP}", f"/DIconFile={icon}",
         f"/DOutputDir={INSTALLER_OUT}", str(PROJECT / "installer" / "VideoDownload.iss")])
    installer = INSTALLER_OUT / f"VideoDownload-Setup-{__version__}.exe"
    digest = hashlib.sha256(installer.read_bytes()).hexdigest()
    Path(f"{installer}.sha256").write_text(f"{digest}  {installer.name}\n", encoding="ascii")
    # Opis izdanja iz istih bilješki kao Pomoć → Šta je novo; UTF-8 fajl, jer Windows konzola
    # (cp1250) ne zna ispisati znakove poput „→" pa bi se opis izgubio.
    from videodl import changelog

    notes = INSTALLER_OUT / "release-notes.md"
    sys.path.insert(0, str(PROJECT / "tools"))
    import site_codesigning  # link na „Code signing policy" tek kad SignPath odobri

    policy = (f"\n\nCode signing policy: https://abnps.github.io/video-download/{site_codesigning.PAGE}"
              if site_codesigning.enabled() else "")
    notes.write_text(changelog.release_notes(__version__) + policy + "\n\nSve izmjene: Pomoć → Šta je novo.\n\n♥ Podrži projekat (dobrovoljno): https://www.paypal.com/ncp/payment/PY6SBUFD6V7JQ · Karticom: https://buy.stripe.com/14A4gA9GnfcSgjVdAV8Vi00 · Ko-fi: https://ko-fi.com/abnps\n",
                     encoding="utf-8")
    # Potpisan opis izdanja (release.json + .sig): aplikacije od v0.9.6 bez njega ne instaliraju ažuriranje.
    if not args.unsigned:
        release_signing.write_signed_manifest(__version__, installer)
    # Kopija bez broja verzije: stalni link releases/latest/download/VideoDownload-Setup.exe (stari linkovi van
    # sajta); sajt vodi na fajl s verzijom iz spiska izdanja. Ažuriranje u aplikaciji traži samo ime s verzijom.
    shutil.copyfile(installer, INSTALLER_OUT / "VideoDownload-Setup.exe")
    portable = make_portable_zip(APP, INSTALLER_OUT, __version__)
    print(f"Prenosiva verzija: {portable} ({portable.stat().st_size / 1024 / 1024:.0f} MB)")
    size_mb = installer.stat().st_size / 1024 / 1024
    # Sajt dobija „Šta je novo" (ide u commit izdanja); dugmad, verzija i veličina ostaju iz spiska izdanja
    # (tools/release_files.json) dok novo izdanje ne postane javno (README, korak 6b).
    # U istom procesu: ispis putanje projekta (ćirilica u „Прилози") ruši Windows konzolu (cp1250).
    sys.path.insert(0, str(PROJECT / "tools"))
    import build_site

    if build_site.write_site():
        raise SystemExit("Sajt sadrži zabranjene izraze (python tools/build_site.py ih ispisuje).")
    print(f"Instaler: {installer} ({size_mb:.0f} MB)\nSHA-256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
