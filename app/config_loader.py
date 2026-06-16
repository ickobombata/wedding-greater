"""Load seating, personality, and UI configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"


@dataclass
class Guest:
    name: str
    table: int
    table_name: str
    aliases: list[str] = field(default_factory=list)
    joke: str | None = None
    language: str = "mk"


@dataclass
class Personality:
    event_name: str
    host_names: str
    tone: str
    jokes: list[str]
    unknown_guest: str
    unclear_speech: str


@dataclass
class UIStrings:
    app_title: str
    instructions: str
    wake_phrase: str
    wake_phrase_hint: str
    finished_speaking: str
    wake_replies: list[str]
    hold_to_listen: str
    listening: str
    microphone: str
    default_device: str
    type_guest_label: str
    welcome_guest: str
    session_log: str
    reload_config: str
    test_speakers: str
    status_ready: str
    status_wake_listening: str
    status_wake_reply: str
    status_capturing: str
    status_wake_no_speech: str
    status_config_reloaded: str
    status_testing_speakers: str
    status_speaker_test_done: str
    status_listening: str
    status_hold_longer: str
    status_processing: str
    status_transcribing: str
    status_finding_table: str
    status_speaking: str
    status_ready_next: str
    status_type_first: str
    status_error: str
    log_reloaded: str
    log_typed: str
    log_guest_said: str
    log_empty: str
    log_matched: str
    log_matched_multi: str
    log_partial: str
    log_unknown: str
    log_unclear: str
    log_says: str
    missing_api_key_title: str
    missing_api_key_message: str
    speaker_test_failed_title: str
    error_title: str
    test_speaker_phrase: str
    default_table_name: str
    alias_none: str
    seating_line: str
    guest_joke_line: str
    guest_language_line: str


@dataclass
class AppConfig:
    guests: list[Guest]
    personality: Personality
    ui: UIStrings


def _normalize_language(value: Any) -> str:
    if value is None:
        return "mk"
    text = str(value).strip().lower()
    if text in ("bg", "bulgarian", "bu", "български", "bugarski", "бугarski"):
        return "bg"
    return "mk"


def _language_label(code: str) -> str:
    return "бугарски" if code == "bg" else "македонски"


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def _ui_from_raw(raw: dict[str, Any]) -> UIStrings:
    return UIStrings(
        app_title=str(raw.get("app_title", "Wedding Welcomer")),
        instructions=str(raw.get("instructions", "")).strip(),
        wake_phrase=str(raw.get("wake_phrase", "Здраво живо")),
        wake_phrase_hint=str(raw.get("wake_phrase_hint", 'Кажете „Здраво живо"…')),
        finished_speaking=str(raw.get("finished_speaking", "Готов сум")),
        wake_replies=[
            str(item).strip()
            for item in raw.get("wake_replies", [])
            if str(item).strip()
        ]
        or [
            "Здраво, кажи како се викаш!",
            "Здраво! Кажи ми го твоето име.",
            "Добредојде! Кого да го поздравам?",
        ],
        hold_to_listen=str(raw.get("hold_to_listen", "Hold to Listen")),
        listening=str(raw.get("listening", "Listening…")),
        microphone=str(raw.get("microphone", "Microphone:")),
        default_device=str(raw.get("default_device", "Default")),
        type_guest_label=str(raw.get("type_guest_label", "Or type guest name:")),
        welcome_guest=str(raw.get("welcome_guest", "Welcome Guest")),
        session_log=str(raw.get("session_log", "Session log")),
        reload_config=str(raw.get("reload_config", "Reload config")),
        test_speakers=str(raw.get("test_speakers", "Test speakers")),
        status_ready=str(raw.get("status_ready", "Ready.")),
        status_wake_listening=str(
            raw.get("status_wake_listening", 'Listening — say "Здраво живо"…')
        ),
        status_wake_reply=str(
            raw.get("status_wake_reply", "Greeting guest — say your name…")
        ),
        status_capturing=str(
            raw.get("status_capturing", "Say the guest names… (stops when you pause)")
        ),
        status_wake_no_speech=str(
            raw.get("status_wake_no_speech", "No names heard. Try again.")
        ),
        status_config_reloaded=str(raw.get("status_config_reloaded", "Config reloaded.")),
        status_testing_speakers=str(raw.get("status_testing_speakers", "Testing speakers…")),
        status_speaker_test_done=str(raw.get("status_speaker_test_done", "Speaker test complete.")),
        status_listening=str(raw.get("status_listening", "Listening…")),
        status_hold_longer=str(raw.get("status_hold_longer", "Hold the button longer.")),
        status_processing=str(raw.get("status_processing", "Processing…")),
        status_transcribing=str(raw.get("status_transcribing", "Transcribing…")),
        status_finding_table=str(raw.get("status_finding_table", "Finding table…")),
        status_speaking=str(raw.get("status_speaking", "Speaking…")),
        status_ready_next=str(raw.get("status_ready_next", "Ready for next guest.")),
        status_type_first=str(raw.get("status_type_first", "Type a guest name first.")),
        status_error=str(raw.get("status_error", "Something went wrong.")),
        log_reloaded=str(raw.get("log_reloaded", "Config reloaded")),
        log_typed=str(raw.get("log_typed", "Typed")),
        log_guest_said=str(raw.get("log_guest_said", "Guest said")),
        log_empty=str(raw.get("log_empty", "(empty)")),
        log_matched=str(raw.get("log_matched", "Matched: {name} -> Table {table} ({table_name})")),
        log_matched_multi=str(
            raw.get("log_matched_multi", "Matched: {names} -> Table {table} ({table_name})")
        ),
        log_partial=str(raw.get("log_partial", "Partial match — not all names were found.")),
        log_unknown=str(raw.get("log_unknown", "Unknown guest: {transcript!r}")),
        log_unclear=str(raw.get("log_unclear", "Could not understand.")),
        log_says=str(raw.get("log_says", "Says: {text}")),
        missing_api_key_title=str(raw.get("missing_api_key_title", "Missing API key")),
        missing_api_key_message=str(raw.get("missing_api_key_message", "Set ANTHROPIC_API_KEY in .env")),
        speaker_test_failed_title=str(raw.get("speaker_test_failed_title", "Speaker test failed")),
        error_title=str(raw.get("error_title", "Error")),
        test_speaker_phrase=str(raw.get("test_speaker_phrase", "Speakers are working.")),
        default_table_name=str(raw.get("default_table_name", "Table {table}")),
        alias_none=str(raw.get("alias_none", "none")),
        seating_line=str(
            raw.get(
                "seating_line",
                "- {name} (aliases: {aliases}) -> Table {table} ({table_name})",
            )
        ),
        guest_joke_line=str(
            raw.get("guest_joke_line", "  персонална шега/белешка: {joke}")
        ),
        guest_language_line=str(
            raw.get("guest_language_line", "  јазик на одговор: {language}")
        ),
    )


def load_config(
    seating_path: Path | None = None,
    personality_path: Path | None = None,
    ui_path: Path | None = None,
) -> AppConfig:
    seating_path = seating_path or CONFIG_DIR / "seating.yaml"
    personality_path = personality_path or CONFIG_DIR / "personality.yaml"
    ui_path = ui_path or CONFIG_DIR / "ui.yaml"

    seating = _load_yaml(seating_path)
    personality_raw = _load_yaml(personality_path)
    ui_raw = _load_yaml(ui_path)
    ui = _ui_from_raw(ui_raw)

    guests = [
        Guest(
            name=item["name"],
            table=int(item["table"]),
            table_name=str(
                item.get("table_name")
                or ui.default_table_name.format(table=item["table"])
            ),
            aliases=list(item.get("aliases") or []),
            joke=_optional_text(item.get("joke")),
            language=_normalize_language(item.get("language")),
        )
        for item in seating.get("guests", [])
    ]

    personality = Personality(
        event_name=str(personality_raw.get("event_name", "Wedding")),
        host_names=str(personality_raw.get("host_names", "the hosts")),
        tone=str(personality_raw.get("tone", "Warm and friendly.")).strip(),
        jokes=[str(j).strip() for j in personality_raw.get("jokes", [])],
        unknown_guest=str(
            personality_raw.get(
                "unknown_guest",
                "Sorry, I could not find you on the guest list.",
            )
        ).strip(),
        unclear_speech=str(
            personality_raw.get(
                "unclear_speech",
                "I did not catch that. Please say your name again.",
            )
        ).strip(),
    )

    return AppConfig(guests=guests, personality=personality, ui=ui)


def guest_lookup_text(guests: list[Guest], ui: UIStrings) -> str:
    lines = []
    for guest in guests:
        alias_text = ", ".join(guest.aliases) if guest.aliases else ui.alias_none
        line = ui.seating_line.format(
            name=guest.name,
            aliases=alias_text,
            table=guest.table,
            table_name=guest.table_name,
        )
        if guest.joke:
            line += "\n" + ui.guest_joke_line.format(joke=guest.joke)
        if guest.language != "mk":
            line += "\n" + ui.guest_language_line.format(
                language=_language_label(guest.language)
            )
        lines.append(line)
    return "\n".join(lines)
