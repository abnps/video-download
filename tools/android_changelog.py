"""Bilješke o izmjenama za Android (Postavke → Verzija → Šta je novo), iz istog izvora kao računar.

    python tools/android_changelog.py   → android/app/src/main/assets/changelog.json

Uzima posljednjih 5 verzija s Android izmjenama iz videodl/changelog.py, samo stavke za Android (Ahmed 6.12.2026:
„svaka platforma za sebe"); 5 jezika, srpski i hrvatski u aplikaciji koriste bosanski.
Test (tests/test_android_changelog.py) pada ako fajl nije osvježen poslije izmjene bilješki.
"""

import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from videodl.changelog import CHANGES, entries  # noqa: E402

TARGET = PROJECT / "android" / "app" / "src" / "main" / "assets" / "changelog.json"
KEEP = 5


def build() -> str:
    languages = list(CHANGES[0][2])
    android = {language: {version: items for version, _date, items in entries(language, "android")}
               for language in languages}
    versions = [(version, date) for version, date, _notes in CHANGES if version in android[languages[0]]][:KEEP]
    data = [{"version": version, "date": date, "notes": {language: android[language][version] for language in languages}}
            for version, date in versions]
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    TARGET.write_text(build(), encoding="utf-8")
    print(TARGET)
