"""Pretvaranje fajlova (bez Qt-a), preko istog ffmpeg-a koji koristi preuzimanje.

Dva puta do istog koda:
- dugme „MP3" na kartici preuzetog MP4 videa (`convert_to_mp3`);
- „Pretvori fajlove s diska" (D9, 7.12.2026): bilo koji video ili zvuk u jedan od 4 cilja (`convert_file`).

Original ostaje netaknut. Novi fajl dobija isto ime u istom folderu; ako takav fajl već postoji,
dodaje se „ (1)", „ (2)"… da se ništa ne pregazi. MP3 je 192 kbps, kao format „MP3".
"""

import json
import os
import subprocess
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .i18n import tr
from .presets import CAR_ARGS, CAR_AUDIO_ARGS
from .runtime import find_tool

MP3_BITRATE = "192k"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Ciljevi pretvaranja s diska, istim redom kao u prozoru. Isti su kao istoimeni formati preuzimanja.
TARGETS = ("mp4", "mp3", "car", "mp3car")
# Kraj imena novog fajla. Za auto ide oznaka [car], kao kod preuzimanja (MP3 za auto ≠ obični MP3).
_ENDINGS = {"mp4": ".mp4", "mp3": ".mp3", "car": " [car].avi", "mp3car": " [car].mp3"}
_NEEDS_VIDEO = {"mp4", "car"}
# Šta se nudi u prozoru za izbor fajlova (sve što ffmpeg iz paketa čita, a ljudi najčešće imaju).
MEDIA_PATTERNS = ("*.mp4", "*.m4v", "*.mkv", "*.webm", "*.mov", "*.avi", "*.wmv", "*.flv", "*.ts", "*.mts",
                  "*.m2ts", "*.mpg", "*.mpeg", "*.3gp", "*.ogv", "*.mp3", "*.m4a", "*.aac", "*.opus", "*.ogg",
                  "*.oga", "*.wav", "*.flac", "*.wma")
# Kompatibilni MP4: H.264 + AAC, kao „Video – najbolji kvalitet". Slika koja je već takva se samo prepiše.
_COPYABLE_PIXELS = ("yuv420p", "yuvj420p")
MP4_VIDEO_ARGS = ("-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                  "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2")  # H.264 u yuv420p traži parne dimenzije
MP4_AUDIO_ARGS = ("-c:a", "aac", "-b:a", "192k")


class ConvertError(Exception):
    """Pretvaranje nije uspjelo; poruka je kratka i bez putanja korisnika."""


@dataclass(frozen=True)
class MediaInfo:
    """Šta ffprobe kaže o fajlu. `known` je False kad ga nije mogao pročitati (tada se ništa ne pretpostavlja)."""

    known: bool = False
    duration: float | None = None
    video: str | None = None  # kodek prve prave slike (omot pjesme se ne računa); None = nema slike
    pixels: str | None = None
    audio: str | None = None  # kodek prvog zvuka; None = nema zvuka


def is_convertible(path: str | None) -> bool:
    return bool(path) and path.lower().endswith(".mp4") and os.path.isfile(path)


def target_path(source: Path, target: str = "mp3") -> Path:
    """Slobodno ime za novi fajl pored originala."""
    ending = _ENDINGS[target]
    candidate = source.with_name(source.stem + ending)
    stem, _, suffix = ending.rpartition(".")
    number = 1
    while candidate.exists():
        candidate = source.with_name(f"{source.stem}{stem} ({number}).{suffix}")
        number += 1
    return candidate


def reserve_target(source: Path, target: str = "mp3") -> Path:
    """Slobodno ime za novi fajl, odmah zauzeto praznim fajlom (O_EXCL): dvije istovremene konverzije
    istog videa ne mogu izabrati isto ime ni pregaziti tuđi rezultat."""
    for _ in range(1000):
        candidate = target_path(source, target)
        try:
            os.close(os.open(candidate, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return candidate
        except FileExistsError:
            continue  # neko ga je uzeo u međuvremenu: sljedeće ime
    raise ConvertError("Nema slobodnog imena za novi fajl.")


def probe_media(source: str, ffprobe: str | None = None, run=subprocess.run) -> MediaInfo:
    """Kodeci i trajanje; kad ffprobe nema ili ne uspije, MediaInfo() (sve nepoznato)."""
    ffprobe = ffprobe or find_tool("ffprobe")
    if not ffprobe:
        return MediaInfo()
    try:
        done = run([ffprobe, "-v", "error", "-show_entries",
                    "format=duration:stream=codec_type,codec_name,pix_fmt:stream_disposition=attached_pic",
                    "-of", "json", source], capture_output=True, text=True, encoding="utf-8", errors="replace",
                   timeout=60, creationflags=_NO_WINDOW)
        data = json.loads(done.stdout or "{}") if done.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        data = None
    if not isinstance(data, dict) or not data.get("streams"):
        return MediaInfo()
    streams = data["streams"]
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not (s.get("disposition") or {}).get("attached_pic")), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    try:
        duration = float((data.get("format") or {}).get("duration"))
    except (TypeError, ValueError):
        duration = None
    return MediaInfo(True, duration if duration and duration > 0 else None, video and video.get("codec_name"),
                     video and video.get("pix_fmt"), audio and audio.get("codec_name"))


def _target_args(target: str, info: MediaInfo) -> list[str]:
    """ffmpeg opcije za cilj. `0:V` je slika bez omota pjesme; `?` = taj dio nije obavezan."""
    if target == "mp3":
        return ["-vn", "-map_metadata", "0", "-c:a", "libmp3lame", "-b:a", MP3_BITRATE, "-id3v2_version", "3",
                "-f", "mp3"]
    if target == "mp3car":
        # Bez slike omota i na 44,1 kHz, kao „MP3 za auto" pri preuzimanju.
        return ["-map", "0:a:0", "-vn", "-map_metadata", "0", "-c:a", "libmp3lame", "-b:a", MP3_BITRATE,
                *CAR_AUDIO_ARGS, "-f", "mp3"]
    if target == "car":
        return ["-map", "0:V:0", "-map", "0:a:0?", "-sn", "-dn", "-map_metadata", "0", *CAR_ARGS, "-f", "avi"]
    copy_video = info.video == "h264" and info.pixels in _COPYABLE_PIXELS
    return ["-map", "0:V:0", "-map", "0:a:0?", "-sn", "-dn", "-map_metadata", "0",
            *(("-c:v", "copy") if copy_video else MP4_VIDEO_ARGS),
            *(("-c:a", "copy") if info.audio == "aac" else MP4_AUDIO_ARGS),
            "-movflags", "+faststart", "-f", "mp4"]


def convert_to_mp3(source: str, on_progress: Callable[[float | None], None] | None = None,
                   cancel_event: threading.Event | None = None, duration: float | None = None,
                   ffmpeg: str | None = None, popen=subprocess.Popen) -> str:
    """Vraća putanju napravljenog MP3 fajla. Prekid ili greška brišu nedovršen MP3."""
    return convert_file(source, "mp3", on_progress, cancel_event, duration, ffmpeg, popen)


def convert_file(source: str, target: str = "mp3", on_progress: Callable[[float | None], None] | None = None,
                 cancel_event: threading.Event | None = None, duration: float | None = None,
                 ffmpeg: str | None = None, popen=subprocess.Popen, probe=probe_media) -> str:
    """Vraća putanju napravljenog fajla. Prekid ili greška brišu nedovršen fajl; original se ne dira."""
    if target not in TARGETS:
        raise ValueError(target)
    src = Path(source)
    if not src.is_file():
        raise ConvertError("Fajl više ne postoji.")
    ffmpeg = ffmpeg or find_tool("ffmpeg")
    if not ffmpeg:
        raise ConvertError("ffmpeg nije pronađen.")
    # MP3 s kartice već zna trajanje i ne bira kodeke: tu se fajl ne čita dvaput.
    info = probe(str(src)) if target != "mp3" or duration is None else MediaInfo()
    if info.known and target in _NEEDS_VIDEO and not info.video:
        raise ConvertError(tr("convert.no_video"))
    if info.known and target not in _NEEDS_VIDEO and not info.audio:
        raise ConvertError(tr("convert.no_audio"))
    duration = duration or info.duration
    target_file = reserve_target(src, target)
    # Privremeni fajl je samo ovog pokušaja; tuđi rezultat se nikad ne dira.
    partial = target_file.with_name(f"{target_file.name}.{uuid.uuid4().hex[:8]}.part")
    command = [ffmpeg, "-hide_banner", "-nostdin", "-y", "-i", str(src), *_target_args(target, info),
               "-progress", "pipe:1", "-nostats", str(partial)]
    try:
        process = popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                        errors="replace", creationflags=_NO_WINDOW)
    except OSError as exc:
        _release(target_file)
        raise ConvertError(f"ffmpeg se nije pokrenuo: {exc}") from exc
    stderr_tail: list[str] = []
    reader = threading.Thread(target=_drain, args=(process.stderr, stderr_tail), daemon=True)
    reader.start()
    # Prekid ne zavisi od toga da li ffmpeg nešto ispisuje: čuvar ga provjerava sam.
    watcher = threading.Thread(target=_watch_cancel, args=(process, cancel_event), daemon=True)
    watcher.start()
    try:
        for line in process.stdout:
            if cancel_event is not None and cancel_event.is_set():
                break
            key, _, value = line.strip().partition("=")
            if key == "out_time_us" and on_progress and duration:
                try:
                    on_progress(min(int(value) / 1_000_000 / duration, 1.0))
                except ValueError:
                    pass
        process.wait()
        reader.join(timeout=5)
        if cancel_event is not None and cancel_event.is_set():
            raise ConvertError("Prekinuto.")
        if process.returncode != 0 or not partial.is_file() or partial.stat().st_size == 0:
            detail = next((line for line in reversed(stderr_tail) if line.strip()), "")
            raise ConvertError(f"ffmpeg: {detail[:200]}" if detail else "ffmpeg nije uspio.")
        os.replace(partial, target_file)
    except BaseException:
        if process.poll() is None:  # prvo se ffmpeg ugasi, tek onda se brišu njegovi fajlovi
            process.kill()
            process.wait()
        partial.unlink(missing_ok=True)
        _release(target_file)
        raise
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        for stream in (process.stdout, process.stderr):
            if stream is not None:
                stream.close()
    if on_progress:
        on_progress(1.0)
    return str(target_file)


def _watch_cancel(process, cancel_event: threading.Event | None) -> None:
    if cancel_event is None:
        return
    while process.poll() is None:
        if cancel_event.wait(0.2):
            if process.poll() is None:
                process.kill()
            return


def _release(target: Path) -> None:
    """Oslobađa rezervisano ime samo ako je još naš prazan fajl (nikad tuđi ili gotov MP3)."""
    try:
        if target.stat().st_size == 0:
            target.unlink()
    except OSError:
        pass


def _drain(stream, tail: list[str]) -> None:
    """Čita stderr da se ffmpeg ne zaglavi na punom baferu; pamti samo posljednje redove."""
    for line in stream:
        tail.append(line)
        del tail[:-20]
