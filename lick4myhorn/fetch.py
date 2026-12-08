"""Download a recording (YouTube or any yt-dlp site) and keep a local WAV for analysis."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def fetch(url: str, work_dir: Path, on_progress=None, transpose: int = 0) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    try:
        import yt_dlp
    except ImportError as e:
        raise RuntimeError("yt-dlp is not installed (run setup_mac.sh).") from e

    opts = {
        "format": "bestaudio/best",
        "outtmpl": str(work_dir / "download.%(ext)s"),
        "quiet": False,
        "noplaylist": True,
    }
    if on_progress:
        def hook(d):
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                on_progress(d.get("downloaded_bytes", 0) / total if total else 0.0, total)
        opts["progress_hooks"] = [hook]
        opts["quiet"] = True
        opts["no_warnings"] = True
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        downloaded = Path(ydl.prepare_filename(info))
    wav = work_dir / "audio.wav"
    if on_progress:
        on_progress(1.0, -1)  # downloaded; converting next
    to_wav(downloaded, wav, transpose)
    (work_dir / "source.json").write_text(json.dumps(
        {"url": url, "title": info.get("title"), "duration": info.get("duration"),
         "uploader": info.get("uploader"), "file": downloaded.name, "transpose": transpose}, indent=1))
    return wav


def to_wav(src: Path, wav: Path, transpose: int = 0) -> Path:
    """Convert to 44.1 kHz WAV, optionally moving the pitch by `transpose` semitones at the same tempo."""
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is not installed (brew install ffmpeg).")
    shift = []
    if transpose:
        ratio = 2 ** (transpose / 12)
        # play faster/slower to move the pitch, then stretch time back; atempo only goes down to 0.5, which covers +12
        shift = ["-af", f"aresample=44100,asetrate={round(44100 * ratio)},aresample=44100,atempo={44100 / round(44100 * ratio):.8f}"]
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(src), "-vn", *shift, "-ar", "44100", str(wav)], check=True)
    return wav
