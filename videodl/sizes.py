"""Procjena veličine fajla za svaki format, prije preuzimanja (Ahmed 22.11.2026; ideja iz analize Video Downloader XT).

Za jedan video yt-dlp pri čitanju linka već zna sve formate sa sajta. Za svaki naš format (presets.py) ovdje se bira
tačno ono što bi preuzimanje izabralo (isti izraz formata i isti redoslijed, yt-dlp-ovim kodom), pa se saberu veličine
slike i zvuka. Kad sajt ne kaže veličinu, procjena ide iz bitrate-a i trajanja; kad ni toga nema, procjene nema.
MP3 se kodira na 192 kb/s, pa se računa iz trajanja. AVI za auto se pravi ponovo (veličina se ne da predvidjeti).
Greška ovdje nikad ne sprečava čitanje linka: tada jednostavno nema procjene.
"""

from .presets import PRESETS, Preset

MP3_KBPS = 192


class _Silent:
    def debug(self, _msg):
        pass

    warning = error = info = debug


def estimate_sizes(info: dict) -> dict[str, int]:
    """{ključ formata: bajtova} za jedan video (rezultat `extract_info` sa listom „formats")."""
    formats = [f for f in info.get("formats") or () if isinstance(f, dict) and f.get("format_id")]
    if not formats:
        return {}
    try:
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import FormatSorter
    except Exception:  # noqa: BLE001 - bez yt-dlp-a nema ni procjene
        return {}
    duration = info.get("duration") if isinstance(info.get("duration"), (int, float)) else None
    sizes: dict[str, int] = {}
    try:
        with YoutubeDL({"quiet": True, "no_warnings": True, "logger": _Silent()}) as ydl:
            for preset in PRESETS:
                size = _estimate(ydl, FormatSorter, preset, formats, info, duration)
                if size:
                    sizes[preset.key] = size
    except Exception:  # noqa: BLE001 - procjena je dodatak, nikad razlog da čitanje linka padne
        return sizes
    return sizes


def _estimate(ydl, sorter, preset: Preset, formats: list[dict], info: dict, duration) -> int | None:
    if preset.is_converted:
        return None
    if preset.audio_codec == "mp3":
        return int(duration * MP3_KBPS * 1000 / 8) if duration else None
    ydl.params["format_sort"] = list(preset.format_sort)
    ordered = sorted(formats, key=sorter(ydl, info.get("_format_sort_fields") or []).calculate_preference)
    selected = next(iter(ydl.build_format_selector(preset.format)({
        "formats": ordered,
        "has_merged_format": any("none" not in (f.get("acodec"), f.get("vcodec")) for f in ordered),
        "incomplete_formats": (all(f.get("vcodec") == "none" for f in ordered)
                               or all(f.get("acodec") == "none" for f in ordered)),
    })), None)
    if not selected:
        return None
    parts = selected.get("requested_formats") or (selected,)
    sizes = [_format_size(part, duration) for part in parts]
    return int(sum(sizes)) if all(sizes) else None


def _format_size(fmt: dict, duration) -> float | None:
    for key in ("filesize", "filesize_approx"):
        value = fmt.get(key)
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
    tbr = fmt.get("tbr")
    if isinstance(tbr, (int, float)) and tbr > 0 and duration:
        return tbr * 1000 / 8 * duration
    return None
