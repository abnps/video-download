"""Provjera kompletnog nacrta izdanja; objava samo uz izričit --publish.

Ne pravi ključeve i ne čita privatne ključeve. Windows manifest provjerava ugrađenim
javnim ključem, a Android APK potpis i identitet javnim certifikatom ranijeg izdanja.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
from videodl import __version__, release_signing
import vlastita  # noqa: E402  (naša preuzimanja se oduzimaju u statistici)

REPO = "abnps/video-download"
# Stalni linkovi na Windows instalere za winget (Ahmed 3.10.2026): glavni repo javno drži samo posljednje
# izdanje, a winget traži link koji nikad ne nestaje.
INSTALLERS_REPO = "abnps/video-download-installers"
# Javni certifikat objavljenog Android 0.2.0 APK-a; nikad privatni ključ.
ANDROID_CERTIFICATE = "83c26828568c1c1fc66be15353650c382a73f9badc5c847b22a7a141ca6b7230"
ANDROID_PACKAGE = "io.github.abnps.videodownload"


def record_own(names, _runner=None) -> None:
    """Naša preuzimanja iz izdanja (provjere, kopije) se upišu u lokalnu statistiku (samo na ovom računaru)."""
    vlastita.record(names)


class ReleaseError(ValueError):
    """Nacrt nije spreman za sigurnu objavu."""


def run(*args: str, **kwargs) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **kwargs).stdout.strip()


def android_version() -> tuple[int, str]:
    text = (PROJECT / "android/app/build.gradle.kts").read_text(encoding="utf-8")
    return (int(re.search(r"versionCode\s*=\s*(\d+)", text).group(1)),
            re.search(r'versionName\s*=\s*"([^"]+)"', text).group(1))


def check_tag(tag: str) -> str:
    if tag != f"v{__version__}":
        raise ReleaseError(f"Tag {tag!r} ne odgovara lokalnoj verziji v{__version__}.")
    return __version__


def check_checkout(tag: str) -> None:
    check_tag(tag)
    head = run("git", "rev-parse", "HEAD", cwd=PROJECT)
    tagged = run("gh", "api", f"repos/{REPO}/commits/{tag}", "--jq", ".sha")
    if head != tagged:
        raise ReleaseError("Radna grana nije na commitu taga izdanja. Prebaci se na tačan tag.")
    if run("git", "status", "--porcelain", "--untracked-files=no", cwd=PROJECT):
        raise ReleaseError("Praćeni fajlovi imaju lokalne izmjene; prvo pripremi i označi konačan commit.")


def draft(tag: str) -> dict:
    check_tag(tag)
    # GitHub API po tagu (releases/tags/…) ne vraća nacrte, pa se nacrt traži u spisku izdanja.
    found = json.loads(run("gh", "api", f"repos/{REPO}/releases?per_page=100", "--jq",
                           f'[.[] | select(.tag_name == "{tag}")]'))
    if len(found) != 1:
        raise ReleaseError(f"Za tag {tag} mora postojati tačno jedno izdanje (nađeno: {len(found)}).")
    data = found[0]
    if data.get("tag_name") != tag or data.get("draft") is not True or data.get("prerelease"):
        raise ReleaseError("Cilj mora biti postojeći nacrt konačnog izdanja sa tačnim tagom.")
    return data


def snapshot(data: dict) -> tuple:
    return tuple(sorted((a["id"], a["name"], a["size"], a["updated_at"])
                        for a in data.get("assets", [])))


def required_assets(version: str, android_name: str) -> list[str]:
    windows = f"VideoDownload-Setup-{version}.exe"
    mac = f"VideoDownload-macOS-arm64-{version}.dmg"
    linux = f"VideoDownload-linux-x86_64-{version}.AppImage"
    apk = f"VideoDownload-android-{android_name}.apk"
    portable = f"VideoDownload-Windows-portable-{version}.zip"
    return [windows, windows + ".sha256", "VideoDownload-Setup.exe", "release.json", "release.json.sig",
            portable, portable + ".sha256", "VideoDownload-Windows-portable.zip",
            mac, mac + ".sha256", "VideoDownload-macOS-arm64.dmg",
            release_signing.MAC_MANIFEST_NAME, release_signing.MAC_SIGNATURE_NAME,
            linux, linux + ".sha256", "VideoDownload-linux-x86_64.AppImage",
            release_signing.LINUX_MANIFEST_NAME, release_signing.LINUX_SIGNATURE_NAME,
            apk, apk + ".sha256", "VideoDownload-android.apk", "android.json"]


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def check_checksum(path: Path) -> str:
    digest = sha256(path)
    line = path.with_name(path.name + ".sha256").read_text(encoding="utf-8").strip()
    if not re.fullmatch(re.escape(digest) + r" [ *]" + re.escape(path.name), line):
        raise ReleaseError(f"SHA-256 se ne slaže: {path.name}")
    return digest


def tools_folder(project: Path = PROJECT) -> Path:
    """Folder „Alati" (Android SDK, JDK) pored projekta ili iznad njega; radi i iz worktreeja."""
    for parent in project.parents:
        if (parent / "Alati").is_dir():
            return parent / "Alati"
    return project.parent / "Alati"


def android_tools() -> tuple[Path, Path]:
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    folder = (Path(sdk) if sdk else tools_folder() / "android-sdk") / "build-tools"
    suffix = ".bat" if os.name == "nt" else ""
    aapt_suffix = ".exe" if os.name == "nt" else ""
    for version in sorted(folder.glob("*"), reverse=True):
        signer, aapt = version / f"apksigner{suffix}", version / f"aapt2{aapt_suffix}"
        if signer.is_file() and aapt.is_file():
            return signer, aapt
    raise ReleaseError("Nema Android build-tools (apksigner i aapt2); postavi ANDROID_HOME.")


def check_android_apk(apk: Path, code: int, name: str, tool_paths=None) -> None:
    signer, aapt = tool_paths or android_tools()
    env = dict(os.environ)
    jdk = tools_folder() / "jdk-21"
    if not env.get("JAVA_HOME") and jdk.is_dir():
        env["JAVA_HOME"] = str(jdk)
    signature = run(str(signer), "verify", "--print-certs", str(apk), env=env)
    certificates = set(re.findall(r"certificate SHA-256 digest:\s*([0-9a-fA-F]{64})", signature))
    if {cert.lower() for cert in certificates} != {ANDROID_CERTIFICATE}:
        raise ReleaseError("APK nije potpisan javnim certifikatom prethodnog Android izdanja.")
    package = run(str(aapt), "dump", "badging", str(apk))
    identity = re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", package, re.M)
    if not identity or identity.groups() != (ANDROID_PACKAGE, str(code), name):
        raise ReleaseError("APK paket ili verzija se ne slažu sa Android opisom izdanja.")


def validate_assets(folder: Path, version: str, code: int, name: str) -> dict:
    for filename in required_assets(version, name):
        path = folder / filename
        if not path.is_file() or path.stat().st_size == 0:
            raise ReleaseError(f"Nedostaje fajl izdanja: {filename}")
    windows = folder / f"VideoDownload-Setup-{version}.exe"
    manifest = release_signing.verify_manifest((folder / "release.json").read_bytes(),
                                               (folder / "release.json.sig").read_text(encoding="ascii"))
    if manifest.get("app") != "Video Download":
        raise ReleaseError("Windows manifest pripada drugom programu.")
    release_signing.check_installer(manifest, version, windows)
    mac = folder / f"VideoDownload-macOS-arm64-{version}.dmg"
    linux = folder / f"VideoDownload-linux-x86_64-{version}.AppImage"
    # Mac i Linux potpis (tools/sign_macos.py, tools/sign_linux.py): bez njih te verzije ne bi mogle same preći
    # na ovo izdanje.
    for label, package, names in (("Mac", mac, (release_signing.MAC_MANIFEST_NAME, release_signing.MAC_SIGNATURE_NAME)),
                                  ("Linux", linux, (release_signing.LINUX_MANIFEST_NAME,
                                                    release_signing.LINUX_SIGNATURE_NAME))):
        signed = release_signing.verify_manifest((folder / names[0]).read_bytes(),
                                                 (folder / names[1]).read_text(encoding="ascii"))
        if signed.get("app") != "Video Download":
            raise ReleaseError(f"{label} manifest pripada drugom programu.")
        release_signing.check_installer(signed, version, package)
    apk = folder / f"VideoDownload-android-{name}.apk"
    portable = folder / f"VideoDownload-Windows-portable-{version}.zip"
    for versioned, stable in ((windows, "VideoDownload-Setup.exe"), (portable, "VideoDownload-Windows-portable.zip"),
                              (mac, "VideoDownload-macOS-arm64.dmg"),
                              (linux, "VideoDownload-linux-x86_64.AppImage"), (apk, "VideoDownload-android.apk")):
        digest = check_checksum(versioned)
        if sha256(folder / stable) != digest:
            raise ReleaseError(f"Stalni link vodi na drugačiji fajl: {stable}")
    android = json.loads((folder / "android.json").read_text(encoding="utf-8"))
    expected = {"versionCode": code, "versionName": name, "apk": apk.name,
                "size": apk.stat().st_size, "sha256": sha256(apk)}
    if android != expected:
        raise ReleaseError("android.json se ne slaže sa pripremljenim APK-om i verzijom u kodu.")
    check_android_apk(apk, code, name)
    return android


def check_android_upgrade(current: dict, previous: dict) -> None:
    if current["versionCode"] < previous["versionCode"]:
        raise ReleaseError("Android versionCode je manji od javnog izdanja.")
    if current["versionCode"] == previous["versionCode"] and current["sha256"] != previous["sha256"]:
        raise ReleaseError("Izmijenjen APK mora dobiti veći Android versionCode prije objave.")


class PublishedWithErrors(Exception):
    """Izdanje JE javno, ali pomoćni korak poslije objave nije uspio (Codexov pregled 3.12.2026)."""


def publish_latest(tag: str) -> None:
    """Objavi nacrt kao latest. Prethodno izdanje OSTAJE javno dok sajt ne ponudi fajlove novog (dugmad na sajtu
    vode na tačne fajlove iz spiska izdanja, ABNP 6.12.2026); u nacrt ga vraća tek retire_previous."""
    run("gh", "release", "edit", tag, "--repo", REPO, "--draft=false", "--latest")
    print(f"Objavljeno: {tag}")
    try:
        copy_to_installers_repo(tag)
    except (subprocess.CalledProcessError, OSError) as exc:
        raise PublishedWithErrors(f"{tag} JE objavljen, ali korak „kopija instalera za winget\" nije uspio: {exc}. "
                                  f"Ponovi samo taj korak: python tools/publish_release.py --tag {tag} "
                                  "--installers-only") from exc
    print(f"Prethodno izdanje ostaje javno. Sajt na {tag}: python tools/release_files.py --tag {tag}, "
          "python tools/build_site.py, commit i push; kad posao „Sajt\" prođe: "
          f"python tools/publish_release.py --tag {tag} --retire-previous")


def retire_previous(tag: str, *, live_check=None, release_check=None) -> list[str]:
    """Javno je samo posljednje izdanje (Ahmedova odluka 23.9.2026): ostala javna izdanja idu u nacrt (ne brišu
    se), ali tek kad javni sajt nudi fajlove ovog izdanja. Inače bi dugmad sajta, koji još nije osvježen, vodila
    na fajlove kojih više nema (ABNP 6.12.2026, Ahmed „kreni")."""
    import check_live_site
    import release_files

    check_tag(tag)
    data = release_files.load()
    if data["tag"] != tag:
        raise ReleaseError(f"Spisak izdanja za sajt je {data['tag']}, ne {tag}. Prvo: python tools/release_files.py "
                           f"--tag {tag}, python tools/build_site.py, commit i push sajta.")
    latest = run("gh", "release", "view", "--repo", REPO, "--json", "tagName", "--jq", ".tagName").strip()
    if latest != tag:
        raise ReleaseError(f"Posljednje javno izdanje je {latest}, ne {tag}.")
    problems = (release_check or release_files.check)(data)
    problems += (live_check or check_live_site.check)(check_live_site.build_site.PUBLIC_URL, data["files"])
    if problems:
        raise ReleaseError("Javni sajt još ne nudi ovo izdanje; prethodno ostaje javno:\n  " + "\n  ".join(problems))
    releases = json.loads(run("gh", "release", "list", "--repo", REPO, "--limit", "100",
                              "--json", "tagName,isDraft"))
    old = [item["tagName"] for item in releases if not item["isDraft"] and item["tagName"] != tag]
    for name in old:
        run("gh", "release", "edit", name, "--repo", REPO, "--draft=true")
        print(f"Prethodno izdanje {name} je vraćeno u nacrt.")
    if not old:
        print("Nema drugih javnih izdanja.")
    return old


def copy_to_installers_repo(tag: str) -> None:
    """Isti Windows instaler (i .sha256) u abnps/video-download-installers, za winget. Novi winget opis paketa
    se i dalje šalje ručno (README: korak winget)."""
    version = tag.removeprefix("v")
    names = (f"VideoDownload-Setup-{version}.exe", f"VideoDownload-Setup-{version}.exe.sha256")
    with tempfile.TemporaryDirectory(prefix="videodl-winget-") as temp:
        try:
            run("gh", "release", "download", tag, "--repo", REPO, "--dir", temp,
                *[arg for name in names for arg in ("--pattern", name)])
        finally:
            record_own(names)  # i pukao pokušaj: GitHub je već izbrojao što je stiglo
        files = [str(Path(temp) / name) for name in names]
        try:
            run("gh", "release", "view", tag, "--repo", INSTALLERS_REPO, "--json", "tagName")
            exists = True
        except subprocess.CalledProcessError:
            exists = False
        if exists:
            # Prekinut raniji pokušaj (0.9.8, 3.10.2026: ostao nacrt bez instalera): dopuni i objavi isto izdanje.
            run("gh", "release", "upload", tag, *files, "--repo", INSTALLERS_REPO, "--clobber")
            run("gh", "release", "edit", tag, "--repo", INSTALLERS_REPO, "--draft=false")
        else:
            run("gh", "release", "create", tag, *files, "--repo", INSTALLERS_REPO,
                "--title", f"Video Download {version} (Windows installer)",
                "--notes", f"Same installer as https://github.com/{REPO}/releases/tag/{tag}")
    print(f"Instaler {version} je i u {INSTALLERS_REPO} (winget).")


def validate_draft(tag: str, *, publish: bool = False) -> None:
    version = check_tag(tag)
    check_checkout(tag)
    before = draft(tag)
    code, name = android_version()
    names = required_assets(version, name)
    uploaded = [a["name"] for a in before.get("assets", []) if a.get("state") == "uploaded"]
    missing = set(names) - set(uploaded)
    if missing or len(uploaded) != len(set(uploaded)):
        raise ReleaseError("Nacrt nema sve završene i jedinstvene fajlove: " + ", ".join(sorted(missing)))
    with tempfile.TemporaryDirectory(prefix="videodl-release-") as temp:
        folder = Path(temp)
        patterns = [arg for name in names for arg in ("--pattern", name)]
        # Skidanje ~600 MB zna puknuti iz prvog pokušaja (0.9.10 i 0.9.11, svaki put): do tri pokušaja, svaki
        # u prazan folder (pola skinut fajl ne smije ući u provjeru).
        for attempt in range(3):
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(exist_ok=True)
            try:
                run("gh", "release", "download", tag, "--repo", REPO, "--dir", str(folder), *patterns)
                break
            except subprocess.CalledProcessError:
                if attempt == 2:
                    raise
            finally:
                # I kad skidanje pukne na pola, GitHub je izbrojao fajlove koji su stigli; bez upisa bi naše
                # provjere izgledale kao pravi korisnici (5.10.2026: „4 Mac preuzimanja").
                record_own(names)
        current = validate_assets(folder, version, code, name)
        previous_folder = folder / "previous"
        previous_folder.mkdir()
        # Već postoji javno izdanje. Nedostupnost provjere prekida objavu, ne preskače zaštitu.
        try:
            run("gh", "release", "download", "--repo", REPO, "--pattern", "android.json", "--dir", str(previous_folder))
        finally:
            record_own(["android.json"])
        previous = json.loads((previous_folder / "android.json").read_text(encoding="utf-8"))
        check_android_upgrade(current, previous)
    after = draft(tag)
    if before["id"] != after["id"] or snapshot(before) != snapshot(after):
        raise ReleaseError("Nacrt se promijenio tokom provjere. Ponovi provjeru.")
    print(f"{tag}: potpisi i SHA-256 za Windows, Mac i Linux, Android potpis, verzije i svi stalni linkovi "
          "(uključujući prenosivu verziju) su ispravni.")
    if publish:
        publish_latest(tag)
    else:
        print("Nacrt ostaje neobjavljen. Objavi ga tek po Ahmedovom nalogu, uz --publish.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True, help="tačan tag postojećeg nacrta, npr. v0.9.8")
    parser.add_argument("--publish", action="store_true", help="poslije uspješne provjere objavi nacrt")
    parser.add_argument("--installers-only", action="store_true",
                        help="samo ponovi kopiju instalera za winget (kad je pala poslije objave)")
    parser.add_argument("--retire-previous", action="store_true",
                        help="poslije objave sajta: provjeri javni sajt, pa ostala javna izdanja vrati u nacrt")
    args = parser.parse_args()
    if sum((args.publish, args.installers_only, args.retire_previous)) > 1:
        parser.error("--publish, --installers-only i --retire-previous idu svaki posebno")
    if args.retire_previous:
        try:
            retire_previous(args.tag)
        except (ReleaseError, OSError, ValueError, subprocess.CalledProcessError) as exc:
            print(f"Prethodno izdanje nije vraćeno u nacrt: {exc}", file=sys.stderr)
            return 1
        return 0
    try:
        if args.installers_only:
            check_tag(args.tag)
            copy_to_installers_repo(args.tag)
            return 0
        validate_draft(args.tag, publish=args.publish)
    except PublishedWithErrors as exc:
        print(f"Pažnja: {exc}", file=sys.stderr)
        return 1
    except (ReleaseError, release_signing.SignatureError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Izdanje nije objavljeno: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
