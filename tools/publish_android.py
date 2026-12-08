"""Priprema potpisan Android APK i postavlja ga samo u izričito navedeni nacrt.

    python tools/publish_android.py --dry-run       → samo gradi i priprema lokalne fajlove
    python tools/publish_android.py --tag v0.9.8    → dodaje APK postojećem nacrtu tog taga
    python tools/publish_android.py --android-update → samo Android: nova verzija u javno izdanje
                                                       (Ahmedov nalog „objavi", npr. 0.2.1 2.10.2026)

Objava cijelog izdanja ide kroz tools/publish_release.py, tek po Ahmedovom nalogu.
Ključ je van repoa; nova Android verzija traži veći versionCode.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from publish_release import (ReleaseError, check_android_apk, check_android_upgrade, check_checkout, draft, record_own,
                             run, tools_folder)

PROJECT = Path(__file__).resolve().parent.parent
ANDROID = PROJECT / "android"
# JDK i Android SDK (vidi 00_plan/android_plan.md). Traže se i iznad projekta: worktree u folderu Build (8.12.2026)
# bi inače tražio Build/Alati i pisao u Build/Build/android.
TOOLS = tools_folder(PROJECT)
OUT = TOOLS.parent / "Build" / "android"
REPO = "abnps/video-download"
KEY = Path.home() / ".videodl" / "android-release.properties"


def version() -> tuple[int, str]:
    text = (ANDROID / "app" / "build.gradle.kts").read_text(encoding="utf-8")
    code = int(re.search(r"versionCode\s*=\s*(\d+)", text).group(1))
    name = re.search(r'versionName\s*=\s*"([^"]+)"', text).group(1)
    return code, name


def build() -> Path:
    if not KEY.is_file():
        sys.exit(f"Nema ključa za potpis: {KEY}")
    env = dict(os.environ, JAVA_HOME=str(TOOLS / "jdk-21"))
    gradlew = ANDROID / ("gradlew.bat" if os.name == "nt" else "gradlew")
    subprocess.run([str(gradlew), "lintDebug", "testDebugUnitTest", "assembleRelease", "--console=plain", "-q"], cwd=ANDROID, env=env, check=True)
    return ANDROID / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"


def prepare(apk: Path, code: int, name: str) -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    versioned = OUT / f"VideoDownload-android-{name}.apk"
    shutil.copyfile(apk, versioned)
    stable = OUT / "VideoDownload-android.apk"  # stalni link na sajtu
    shutil.copyfile(apk, stable)
    digest = hashlib.sha256(versioned.read_bytes()).hexdigest()
    checksum = OUT / f"{versioned.name}.sha256"
    checksum.write_text(f"{digest}  {versioned.name}\n", encoding="utf-8")
    manifest = OUT / "android.json"
    manifest.write_text(json.dumps({"versionCode": code, "versionName": name, "apk": versioned.name,
                                    "sha256": digest, "size": versioned.stat().st_size}) + "\n", encoding="utf-8")
    return [versioned, checksum, stable, manifest]


def publish(files: list[Path], tag: str) -> str:
    check_checkout(tag)
    draft(tag)
    subprocess.run(["gh", "release", "upload", tag, *map(str, files), "--repo", REPO, "--clobber"], check=True)
    return tag


def publish_android_update(files: list[Path], code: int, name: str) -> str:
    """Samo Android: APK u postojeće JAVNO izdanje (aplikacije ga nađu preko releases/latest/android.json).
    Kod mora biti poslan (HEAD = origin/main, bez lokalnih izmjena), a versionCode veći od objavljenog."""
    if run("git", "status", "--porcelain", "--untracked-files=no", cwd=PROJECT):
        raise ReleaseError("Praćeni fajlovi imaju lokalne izmjene; prvo commit.")
    run("git", "fetch", "-q", "origin", cwd=PROJECT)
    if run("git", "rev-parse", "HEAD", cwd=PROJECT) != run("git", "rev-parse", "origin/main", cwd=PROJECT):
        raise ReleaseError("HEAD nije origin/main; prvo pošalji commit.")
    tag = run("gh", "release", "view", "--repo", REPO, "--json", "tagName", "--jq", ".tagName")
    previous = json.loads(run("gh", "release", "download", tag, "--repo", REPO, "--pattern", "android.json",
                              "--output", "-"))
    record_own(["android.json"], run)
    current = json.loads((OUT / "android.json").read_text(encoding="utf-8"))
    if current["versionCode"] <= previous["versionCode"]:
        raise ReleaseError(f"versionCode {code} nije veći od objavljenog {previous['versionCode']}.")
    check_android_upgrade(current, previous)
    subprocess.run(["gh", "release", "upload", tag, *map(str, files), "--repo", REPO, "--clobber"], check=True)
    return tag


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="samo gradi i pripremi, bez postavljanja na GitHub")
    parser.add_argument("--tag", help="tačan tag postojećeg nacrta; obavezno osim uz --dry-run")
    parser.add_argument("--android-update", action="store_true",
                        help="samo Android: nova verzija u postojeće javno izdanje (po Ahmedovom nalogu)")
    args = parser.parse_args()
    if not args.dry_run and not args.android_update:
        if not args.tag:
            parser.error("--tag je obavezan; APK se više ne postavlja u implicitno posljednje izdanje")
        check_checkout(args.tag)
        draft(args.tag)
    code, name = version()
    apk = build()
    check_android_apk(apk, code, name)
    files = prepare(apk, code, name)
    print(f"Android {name} (versionCode {code}) spreman u {OUT}")
    if args.android_update and not args.dry_run:
        print(f"Android {name} postavljen u javno izdanje {publish_android_update(files, code, name)}")
    elif not args.dry_run:
        print(f"Postavljeno u izdanje {publish(files, args.tag)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
