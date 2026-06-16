"""Shared welcome logic for desktop and web clients."""

from __future__ import annotations

import base64
import os
import random
from dataclasses import asdict, dataclass, field

from anthropic import Anthropic
from dotenv import load_dotenv

from app.ai_assistant import MatchedGuest, WelcomeResult, generate_welcome
from app.config_loader import AppConfig, load_config
from app.speech_input import transcribe_bilingual
from app.tts_output import synthesize_mp3

load_dotenv()


@dataclass
class WelcomeResponse:
    status: str
    guest_name: str | None
    table: int | None
    table_name: str | None
    spoken_text: str
    transcript: str
    language: str
    audio_base64: str
    guests: list[MatchedGuest] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class WelcomerService:
    def __init__(self) -> None:
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")
        self.speech_language = os.getenv("SPEECH_LANGUAGE", "mk-MK")
        self.voice_mk = os.getenv("TTS_VOICE", "mk-MK-MarijaNeural")
        self.voice_bg = os.getenv("TTS_VOICE_BG", "bg-BG-KalinaNeural")
        self.tts_rate = os.getenv("TTS_RATE", "+25%")
        self.client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.config: AppConfig = load_config()
        self._wake_reply_pool: list[dict[str, str]] | None = None

    def reload_config(self) -> None:
        self.config = load_config()
        self._wake_reply_pool = None

    def _voice_for(self, language: str) -> str:
        return self.voice_bg if language == "bg" else self.voice_mk

    def _build_response(self, result: WelcomeResult, transcript: str) -> WelcomeResponse:
        voice = self._voice_for(result.language)
        audio = synthesize_mp3(result.spoken_text, voice=voice, rate=self.tts_rate)
        return WelcomeResponse(
            status=result.status,
            guest_name=result.guest_name,
            table=result.table,
            table_name=result.table_name,
            spoken_text=result.spoken_text,
            transcript=transcript,
            language=result.language,
            audio_base64=base64.b64encode(audio).decode("ascii"),
            guests=result.guests,
        )

    def welcome_text(self, text: str) -> WelcomeResponse:
        transcript = text.strip()
        result = generate_welcome(self.client, self.config, transcript, self.model)
        return self._build_response(result, transcript)

    def welcome_audio(self, wav_bytes: bytes) -> WelcomeResponse:
        transcript = transcribe_bilingual(wav_bytes)
        result = generate_welcome(self.client, self.config, transcript, self.model)
        return self._build_response(result, transcript)

    def test_audio(self) -> WelcomeResponse:
        phrase = self.config.ui.test_speaker_phrase
        audio = synthesize_mp3(phrase, voice=self.voice_mk, rate=self.tts_rate)
        return WelcomeResponse(
            status="test",
            guest_name=None,
            table=None,
            table_name=None,
            spoken_text=phrase,
            transcript=phrase,
            language="mk",
            audio_base64=base64.b64encode(audio).decode("ascii"),
        )

    def get_wake_reply_pool(self) -> list[dict[str, str]]:
        if self._wake_reply_pool is not None:
            return self._wake_reply_pool

        pool: list[dict[str, str]] = []
        for phrase in self.config.ui.wake_replies:
            audio = synthesize_mp3(phrase, voice=self.voice_mk, rate=self.tts_rate)
            pool.append(
                {
                    "spoken_text": phrase,
                    "audio_base64": base64.b64encode(audio).decode("ascii"),
                }
            )
        self._wake_reply_pool = pool
        return pool

    def wake_reply(self) -> dict[str, str]:
        return random.choice(self.get_wake_reply_pool())

    def ui_payload(self) -> dict:
        ui = self.config.ui
        return {
            "event_name": self.config.personality.event_name,
            "app_title": ui.app_title,
            "instructions": ui.instructions,
            "wake_phrase": ui.wake_phrase,
            "wake_phrase_hint": ui.wake_phrase_hint,
            "finished_speaking": ui.finished_speaking,
            "hold_to_listen": ui.hold_to_listen,
            "listening": ui.listening,
            "type_guest_label": ui.type_guest_label,
            "welcome_guest": ui.welcome_guest,
            "reload_config": ui.reload_config,
            "test_speakers": ui.test_speakers,
            "session_log": ui.session_log,
            "status_ready": ui.status_ready,
            "status_wake_listening": ui.status_wake_listening,
            "status_wake_reply": ui.status_wake_reply,
            "status_capturing": ui.status_capturing,
            "status_wake_no_speech": ui.status_wake_no_speech,
            "status_processing": ui.status_processing,
            "status_type_first": ui.status_type_first,
            "status_config_reloaded": ui.status_config_reloaded,
            "status_testing_speakers": ui.status_testing_speakers,
            "status_speaker_test_done": ui.status_speaker_test_done,
            "status_error": ui.status_error,
            "log_reloaded": ui.log_reloaded,
            "log_matched": ui.log_matched,
            "log_matched_multi": ui.log_matched_multi,
            "log_partial": ui.log_partial,
            "log_unknown": ui.log_unknown,
            "log_unclear": ui.log_unclear,
            "log_says": ui.log_says,
            "log_typed": ui.log_typed,
            "log_guest_said": ui.log_guest_said,
            "speech_language": self.speech_language,
            "speech_language_bg": "bg-BG",
        }
