"""Record microphone audio and transcribe speech to text."""

from __future__ import annotations

import io
import threading
import tempfile
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf
import speech_recognition as sr


class PushToTalkRecorder:
    """Record audio while a button is held."""

    def __init__(self, sample_rate: int = 16_000, device: int | None = None) -> None:
        self.sample_rate = sample_rate
        self.device = device
        self._chunks: list[np.ndarray] = []
        self._stream: sd.InputStream | None = None
        self._lock = threading.Lock()

    def _callback(self, indata: np.ndarray, _frames: int, _time, status) -> None:  # noqa: ANN001
        if status:
            print(status)
        with self._lock:
            self._chunks.append(indata.copy())

    def start(self) -> None:
        with self._lock:
            self._chunks = []
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            device=self.device,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self) -> np.ndarray:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

        with self._lock:
            if not self._chunks:
                return np.array([], dtype="float32")
            return np.concatenate(self._chunks, axis=0).flatten()


def audio_to_wav_bytes(audio: np.ndarray, sample_rate: int = 16_000) -> bytes:
    buffer = io.BytesIO()
    sf.write(buffer, audio, sample_rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def transcribe_bilingual(
    wav_bytes: bytes,
    languages: tuple[str, ...] = ("mk-MK", "bg-BG"),
) -> str:
    for language in languages:
        text = transcribe_wav_bytes(wav_bytes, language=language)
        if text.strip():
            return text
    return ""


def transcribe_wav_bytes(
    wav_bytes: bytes,
    language: str = "en-US",
) -> str:
    if not wav_bytes:
        return ""

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(wav_bytes)
        tmp_path = Path(tmp.name)

    try:
        recognizer = sr.Recognizer()
        with sr.AudioFile(str(tmp_path)) as source:
            recorded = recognizer.record(source)
        return recognizer.recognize_google(recorded, language=language).strip()
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as exc:
        raise RuntimeError(f"Speech recognition failed: {exc}") from exc
    finally:
        tmp_path.unlink(missing_ok=True)


def transcribe_audio(
    audio: np.ndarray,
    sample_rate: int = 16_000,
    language: str = "en-US",
) -> str:
    if audio.size == 0:
        return ""

    wav_bytes = audio_to_wav_bytes(audio, sample_rate)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(wav_bytes)
        tmp_path = Path(tmp.name)

    try:
        recognizer = sr.Recognizer()
        with sr.AudioFile(str(tmp_path)) as source:
            recorded = recognizer.record(source)
        return recognizer.recognize_google(recorded, language=language).strip()
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as exc:
        raise RuntimeError(f"Speech recognition failed: {exc}") from exc
    finally:
        tmp_path.unlink(missing_ok=True)


def list_input_devices() -> list[tuple[int, str]]:
    devices = sd.query_devices()
    return [
        (index, device["name"])
        for index, device in enumerate(devices)
        if device["max_input_channels"] > 0
    ]
