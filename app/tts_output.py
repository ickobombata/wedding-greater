"""Text-to-speech output through the default speakers."""

from __future__ import annotations

import asyncio
import tempfile
import time
from pathlib import Path

import edge_tts


async def _synthesize(text: str, voice: str, output_path: Path, rate: str) -> None:
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    await communicate.save(str(output_path))


async def synthesize_to_bytes(
    text: str,
    voice: str = "en-US-JennyNeural",
    rate: str = "+0%",
) -> bytes:
    """Return MP3 bytes without playing on the server."""
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        output_path = Path(tmp.name)

    try:
        await _synthesize(text, voice, output_path, rate)
        return output_path.read_bytes()
    finally:
        output_path.unlink(missing_ok=True)


def synthesize_mp3(
    text: str,
    voice: str = "en-US-JennyNeural",
    rate: str = "+0%",
) -> bytes:
    return asyncio.run(synthesize_to_bytes(text, voice, rate))


def speak(
    text: str,
    voice: str = "en-US-JennyNeural",
    rate: str = "+0%",
) -> None:
    """Synthesize speech and play it through the default audio output."""
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        output_path = Path(tmp.name)

    try:
        asyncio.run(_synthesize(text, voice, output_path, rate))
        _play_mp3(output_path)
    finally:
        output_path.unlink(missing_ok=True)


def _play_mp3(path: Path) -> None:
    try:
        import pygame

        pygame.mixer.init()
        pygame.mixer.music.load(str(path))
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
        pygame.mixer.quit()
        return
    except ImportError:
        pass

    import os
    import sys

    if sys.platform == "win32":
        escaped = str(path).replace("'", "''")
        ps_script = (
            "$player = New-Object System.Media.SoundPlayer; "
            f"$player.SoundLocation = '{escaped}'; "
            "$player.PlaySync()"
        )
        # SoundPlayer is WAV-only; use WMP-style shell for MP3 on Windows
        os.startfile(str(path))  # noqa: S606
        time.sleep(max(3.0, len(path.read_bytes()) / 8000))
        return

    import subprocess

    for player in ("ffplay", "mpg123", "afplay"):
        try:
            subprocess.run(
                [player, "-nodisp", "-autoexit", str(path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue

    raise RuntimeError(
        "Could not play audio. Install pygame (`pip install pygame`) or ffmpeg."
    )
