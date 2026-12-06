"""Lista izdanja za sajt (prijedlog ABNP, Ahmed „kreni" 6.12.2026).

Dugmad za preuzimanje, vodič verify.html i provjera javnog sajta čitaju isti spisak: za svaku platformu tag,
tačan naziv fajla, URL i SHA-256. Sajt ne nudi /releases/latest/ (taj fajl se mijenja s novim izdanjem, a
SHA-256 na stranici ostaje stari), nego tačan fajl jednog izdanja.

  python tools/release_files.py --tag v1.0.11   napravi spisak iz javnog GitHub izdanja (digest = SHA-256)
  python tools/release_files.py --check         uporedi spisak s GitHubom: izdanje javno, digest i .sha256 isti

Ovo je samo za sajt; program se ažurira preko release.json i potpisa kao i ranije.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

FILE = Path(__file__).with_name("release_files.json")
REPO = "https://github.com/abnps/video-download"
API = "https://api.github.com/repos/abnps/video-download"

# Redoslijed na sajtu i tačan oblik naziva (fajl s brojem verzije, ne stalna kopija bez broja).
PLATFORMS = (
    ("win", r"VideoDownload-Setup-\d+\.\d+\.\d+\.exe"),
    ("win_portable", r"VideoDownload-Windows-portable-\d+\.\d+\.\d+\.zip"),
    ("mac", r"VideoDownload-macOS-arm64-\d+\.\d+\.\d+\.dmg"),
    ("linux", r"VideoDownload-linux-x86_64-\d+\.\d+\.\d+\.AppImage"),
    ("android", r"VideoDownload-android-\d+\.\d+\.\d+\.apk"),
)
SHA256 = re.compile(r"[0-9a-f]{64}")
TAG = re.compile(r"v\d+\.\d+\.\d+")


def download_url(tag: str, name: str) -> str:
    return f"{REPO}/releases/download/{tag}/{name}"


def load(path: Path = FILE) -> dict:
    """{"tag", "version", "files": {platforma: {"platform", "tag", "name", "url", "sha256", "size"}}}; pogrešan spisak
    se ne prihvata. `version` je tag bez „v" (sajt ga piše uz dugmad)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    problems = validate(data)
    if problems:
        raise ValueError(f"{path.name}: " + "; ".join(problems))
    return {"tag": data["tag"], "version": data["tag"].removeprefix("v"),
            "files": {entry["platform"]: entry for entry in data["files"]}}


def validate(data: dict) -> list[str]:
    """Spisak mora imati sve platforme, isti tag, tačan oblik naziva, URL tog taga, SHA-256 od 64 znaka i veličinu."""
    tag = data.get("tag", "")
    problems = [] if TAG.fullmatch(tag) else [f"tag {tag!r}"]
    entries = data.get("files", [])
    if [entry.get("platform") for entry in entries] != [key for key, _ in PLATFORMS]:
        problems.append("platforme: " + ", ".join(str(entry.get("platform")) for entry in entries))
    patterns = dict(PLATFORMS)
    for entry in entries:
        key, name = entry.get("platform"), entry.get("name", "")
        if entry.get("tag") != tag:
            problems.append(f"{key}: tag {entry.get('tag')!r}")
        if key in patterns and not re.fullmatch(patterns[key], name):
            problems.append(f"{key}: naziv {name!r}")
        if entry.get("url") != download_url(tag, name):
            problems.append(f"{key}: url {entry.get('url')!r}")
        if not SHA256.fullmatch(entry.get("sha256", "")):
            problems.append(f"{key}: sha256")
        if not isinstance(entry.get("size"), int) or entry["size"] <= 0:
            problems.append(f"{key}: size")
    return problems


def _version(name: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.search(r"-(\d+\.\d+\.\d+)\.[A-Za-z]+$", name).group(1).split("."))


def from_release(release: dict) -> dict:
    """Spisak iz odgovora GitHub API-ja za jedno izdanje (SHA-256 je GitHubov `digest` fajla). Ako izdanje ima više
    fajlova iste platforme (publish_android.py --android-update doda novi APK, stari ostaje), uzima se najnoviji."""
    tag = release["tag_name"]
    if release.get("draft") or release.get("prerelease"):
        raise ValueError(f"{tag} nije javno izdanje")
    files = []
    for key, pattern in PLATFORMS:
        assets = [asset for asset in release["assets"] if re.fullmatch(pattern, asset["name"])]
        if not assets:
            raise ValueError(f"{tag}: nema fajla za {key}")
        asset = max(assets, key=lambda item: _version(item["name"]))
        digest = asset.get("digest") or ""
        if not digest.startswith("sha256:"):
            raise ValueError(f"{tag}: {asset['name']} nema SHA-256 na GitHubu")
        files.append({"platform": key, "tag": tag, "name": asset["name"],
                      "url": download_url(tag, asset["name"]), "sha256": digest.removeprefix("sha256:"),
                      "size": asset.get("size")})
    data = {"tag": tag, "files": files}
    problems = validate(data)
    if problems:
        raise ValueError("; ".join(problems))
    return data


def _get(url: str, opener, timeout: float) -> bytes:
    headers = {"User-Agent": "video-download-site-check"}
    if url.startswith("https://api.github.com/"):
        headers["Accept"] = "application/vnd.github+json"
        token = os.environ.get("GITHUB_TOKEN", "")
        if token:
            headers["Authorization"] = f"Bearer {token}"  # samo u GitHub Actions (veće ograničenje upita)
    with opener(urllib.request.Request(url, headers=headers), timeout=timeout) as response:
        return response.read()


def fetch_release(tag: str, opener=urllib.request.urlopen, timeout: float = 30) -> dict:
    return json.loads(_get(f"{API}/releases/tags/{tag}", opener, timeout))


def check(data: dict, opener=urllib.request.urlopen, timeout: float = 30) -> list[str]:
    """Razlike između spiska i javnog izdanja na GitHubu (prazno = usklađeno)."""
    try:
        expected = from_release(fetch_release(data["tag"], opener, timeout))
    except (OSError, ValueError, KeyError) as error:
        return [f"{data['tag']}: {error}"]
    problems = []
    current = {entry["platform"]: entry for entry in expected["files"]}
    for key, entry in data["files"].items():
        if current.get(key) != entry:
            problems.append(f"{key}: na GitHubu je {current.get(key)}")
            continue
        try:  # .sha256 pored fajla (to je ono što korisnik vidi na GitHubu) mora reći isto
            text = _get(entry["url"] + ".sha256", opener, timeout).decode("utf-8", "replace")
        except OSError as error:
            problems.append(f"{key}: {entry['name']}.sha256: {error}")
            continue
        words = text.split()
        if not words or words[0].lower() != entry["sha256"]:
            problems.append(f"{key}: {entry['name']}.sha256 ne odgovara")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--tag", help="napravi spisak iz ovog javnog izdanja (npr. v1.0.11)")
    group.add_argument("--check", action="store_true", help="uporedi postojeći spisak s GitHubom")
    args = parser.parse_args(argv)
    if args.tag:
        data = from_release(fetch_release(args.tag))
        FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"{FILE.name}: {args.tag}, {len(data['files'])} fajlova")
        return 0
    data = load()
    problems = check(data)
    if problems:
        print("Spisak izdanja nije usklađen s GitHubom:\n  " + "\n  ".join(problems))
        return 1
    print(f"{FILE.name}: {data['tag']} usklađen s GitHubom ({len(data['files'])} fajlova)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
