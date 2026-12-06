"""Provjera javnog sajta poslije objave (ABNP 6.12.2026), pokreće je pages.yml.

Na javnim stranicama (početna, vodič verify.html, Android vodič, na svih 5 jezika) dugmad i vodič moraju se
poklapati sa spiskom izdanja (tools/release_files.json): svaki link na fajl izdanja je iz spiska, nijedan nije
/releases/latest/, a vodič prikazuje tačan naziv i SHA-256 svakog fajla. GitHub Pages ponekad kasni, pa se
provjera ponavlja; adresa dobije jedinstven dodatak (?provjera=…) da odgovor ne dođe iz keša.

  python tools/check_live_site.py                  javni sajt
  python tools/check_live_site.py --base http://localhost:8000/   lokalna kopija (npr. prije objave)
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_site  # noqa: E402
import release_files  # noqa: E402
import site_android  # noqa: E402
import site_verify  # noqa: E402

RELEASE_LINK = re.compile(r'href="(https://github\.com/abnps/video-download/releases/[^"#?]+)')


def pages() -> list[str]:
    """Stranice s dugmadima za preuzimanje i vodič, na svakom jeziku (putanje kao na sajtu)."""
    return [f"{build_site.TEXTS[lang]['dir']}{name}" for lang in build_site.LANGUAGES
            for name in ("index.html", site_verify.PAGE, site_android.PAGE)]


def problems_in(name: str, text: str, files: dict) -> list[str]:
    """Šta se na jednoj stranici ne poklapa sa spiskom izdanja (prazno = usklađeno)."""
    allowed = {entry["url"] for entry in files.values()}
    allowed |= {url + ".sha256" for url in allowed}
    problems = []
    for url in dict.fromkeys(RELEASE_LINK.findall(text)):  # isti link na stranici prijavi jednom
        if "/releases/latest/" in url:
            problems.append(f"{name}: link na /latest/ ({url})")
        elif "/releases/download/" in url and url not in allowed:
            problems.append(f"{name}: fajl nije iz spiska ({url})")
    page = name.rsplit("/", 1)[-1]
    if page == "index.html":
        problems += [f"{name}: nema dugmeta za {key}" for key, entry in files.items() if entry["url"] not in text]
    elif page == site_verify.PAGE:
        for key, entry in files.items():
            if entry["name"] not in text or f'data-copy-text="{entry["sha256"]}"' not in text:
                problems.append(f"{name}: kartica {key} nema {entry['name']} i njegov SHA-256")
    elif page == site_android.PAGE and files["android"]["url"] not in text:
        problems.append(f"{name}: nema dugmeta za android")
    return problems


def fetch(url: str, opener=urllib.request.urlopen, timeout: float = 30) -> str:
    request = urllib.request.Request(f"{url}?provjera={time.time_ns()}",
                                     headers={"User-Agent": "video-download-site-check", "Cache-Control": "no-cache"})
    with opener(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def check(base: str, files: dict, opener=urllib.request.urlopen, attempts: int = 10, delay: float = 30,
          sleep=time.sleep) -> list[str]:
    """Razlike na javnim stranicama; ponavlja dok ne bude usklađeno ili dok ne istekne `attempts` pokušaja."""
    problems: list[str] = []
    for attempt in range(attempts):
        if attempt:
            sleep(delay)
        problems = []
        for name in pages():
            try:
                problems += problems_in(name, fetch(base + name, opener), files)
            except OSError as error:
                problems.append(f"{name}: {error}")
        if not problems:
            return []
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", default=build_site.PUBLIC_URL, help="adresa sajta (sa / na kraju)")
    parser.add_argument("--attempts", type=int, default=10)
    parser.add_argument("--delay", type=float, default=30, help="sekunde između pokušaja")
    args = parser.parse_args(argv)
    data = release_files.load()
    problems = check(args.base, data["files"], attempts=args.attempts, delay=args.delay)
    if problems:
        print(f"Javni sajt nije usklađen sa spiskom izdanja {data['tag']}:\n  " + "\n  ".join(problems))
        return 1
    print(f"Javni sajt usklađen sa spiskom izdanja {data['tag']} ({len(pages())} stranica)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
