"""Verzija dodatka koju trenutno nudi svaka prodavnica (Firefox Add-ons, Edge Add-ons), za stranicu dodatka.

Prodavnice odobravaju novu verziju u različito vrijeme (6.12.2026: Edge 1.0.5, Firefox 1.0.4), pa sajt uz svako
dugme navodi verziju iz te prodavnice (Codexov pregled 6.12.2026). Spisak je u store_versions.json, da build sajta
ne zavisi od mreže. Kad prodavnica odobri novu verziju, osvježi ga i ponovo napravi sajt:

    python tools/store_versions.py
    python tools/build_site.py
"""

import json
import re
import sys
import urllib.request
from pathlib import Path

FILE = Path(__file__).with_name("store_versions.json")
STORES = ("firefox", "edge")
SOURCES = {
    "firefox": ("https://addons.mozilla.org/api/v5/addons/addon/video-download-abnps/",
                lambda data: data["current_version"]["version"]),
    "edge": ("https://microsoftedge.microsoft.com/addons/getproductdetailsbycrxid/glikmhiifcloegaachgkhinigmnhnjpo",
             lambda data: data["version"]),
}
VERSION = re.compile(r"^\d+(\.\d+){1,3}$")


def load() -> dict[str, str]:
    data = json.loads(FILE.read_text(encoding="utf-8"))
    return {store: data[store] for store in STORES}


def fetch(opener=urllib.request.urlopen, timeout: float = 20) -> dict[str, str]:
    versions = {}
    for store, (url, pick) in SOURCES.items():
        request = urllib.request.Request(url, headers={"User-Agent": "VideoDownload-site-build",
                                                       "Accept": "application/json"})
        with opener(request, timeout=timeout) as response:
            version = str(pick(json.load(response)))
        if not VERSION.match(version):
            raise ValueError(f"{store}: neočekivana verzija {version!r}")
        versions[store] = version
    return versions


def main() -> int:
    try:
        versions = fetch()
    except (OSError, ValueError, KeyError) as exc:
        print(f"Verzije iz prodavnica se ne mogu pročitati: {exc}", file=sys.stderr)
        return 1
    old = load() if FILE.exists() else {}
    FILE.write_text(json.dumps(versions, indent=2) + "\n", encoding="utf-8")
    for store in STORES:
        mark = "" if old.get(store) == versions[store] else f" (bilo {old.get(store, '—')})"
        print(f"{store}: {versions[store]}{mark}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
