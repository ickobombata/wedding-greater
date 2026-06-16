"""AI guest matching and welcome message generation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from anthropic import Anthropic

from app.config_loader import AppConfig, guest_lookup_text


@dataclass
class MatchedGuest:
    guest_name: str
    table: int
    table_name: str
    language: str = "mk"


@dataclass
class WelcomeResult:
    spoken_text: str
    guest_name: str | None
    table: int | None
    table_name: str | None
    status: str
    language: str = "mk"
    guests: list[MatchedGuest] = field(default_factory=list)


SYSTEM_PROMPT = """\
Ти си асистент за поздрав на влез на свадба.
Гостите можат да зборуваат на македонски или бугарски — разбирај ги двата јазика.

Добиваш:
1. Мапа на седење (секој гостин може да има language: mk или bg, и персонална шега)
2. Поставки за личност (тон, шеги, резервни пораки)
3. Текст од влезот — може да содржи ЕДНО или ПОВЕЌЕ имиња (на пр. "Иван и Антонио")

Твоја задача:
- Извлечи ги СИТЕ имиња споменати во текстот
- Сопостави го секое име со мапата (прекари, прекар, само име)
- Ако повеќе гости седат на ИСТА маса, поздрави ги заедно во една порака
- Ако седат на РАЗЛИЧНИ маси, кажи им ја секоја маса јасно во една порака
- Ако само некои имиња се совпаѓаат, status = "partial" и поздрави ги најдените
- Ако ништо не се совпаѓа, status = "unknown"
- Ако текстот е премногу нејасен, status = "unclear"
- По желба вметни персонална шега од мапата или една од generic jokes

Јазик на spoken_text:
- Ако СИТЕ совпаѓани гости имаат language "bg", пиши на бугарски
- Ако БАРЕМ ЕДЕН има "mk" (или нема language), пиши на македонски
- За unknown/unclear користи македонски

Одговори САМО со валиден JSON (без markdown):
{
  "status": "matched" | "partial" | "unknown" | "unclear",
  "guests": [
    {"guest_name": "...", "table": 3, "table_name": "...", "language": "mk"}
  ],
  "language": "mk",
  "spoken_text": "..."
}

За еден гостин, guests има еден елемент. За група — сите совпаѓани гости.
spoken_text: 2-4 реченици, топло, погодно за читање на глас.
"""


def generate_welcome(
    client: Anthropic,
    config: AppConfig,
    transcript: str,
    model: str = "claude-haiku-4-5-20251001",
) -> WelcomeResult:
    guest_list = guest_lookup_text(config.guests, config.ui)
    personality = config.personality

    jokes = "\n".join(f"- {j}" for j in personality.jokes)
    personality_block = (
        f"Event: {personality.event_name}\n"
        f"Hosts: {personality.host_names}\n"
        f"Tone: {personality.tone}\n"
        f"Generic jokes (use sparingly):\n{jokes}\n"
        f"Unknown guest fallback: {personality.unknown_guest}\n"
        f"Unclear speech fallback: {personality.unclear_speech}"
    )

    user_message = (
        f"GUEST LIST:\n{guest_list}\n\n"
        f"PERSONALITY:\n{personality_block}\n\n"
        f"TRANSCRIPT:\n{transcript.strip()}"
    )

    response = client.messages.create(
        model=model,
        max_tokens=600,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    raw = response.content[0].text.strip()
    return _parse_response(raw, personality)


def _parse_response(raw: str, personality: Any) -> WelcomeResult:
    cleaned = raw
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        data: dict[str, Any] = json.loads(cleaned)
    except json.JSONDecodeError:
        return WelcomeResult(
            spoken_text=personality.unclear_speech,
            guest_name=None,
            table=None,
            table_name=None,
            status="unclear",
            language="mk",
        )

    status = data.get("status", "unclear")
    spoken = data.get("spoken_text", personality.unclear_speech)
    guests = _parse_guests(data.get("guests") or [])

    if not guests and status in ("matched", "partial"):
        legacy = _legacy_single_guest(data)
        if legacy:
            guests = [legacy]

    language = data.get("language") or _resolve_language(guests)
    first = guests[0] if guests else None

    return WelcomeResult(
        spoken_text=spoken,
        guest_name=first.guest_name if first else data.get("guest_name"),
        table=first.table if first else data.get("table"),
        table_name=first.table_name if first else data.get("table_name"),
        status=status,
        language=language,
        guests=guests,
    )


def _parse_guests(raw_guests: list[Any]) -> list[MatchedGuest]:
    guests: list[MatchedGuest] = []
    for item in raw_guests:
        if not isinstance(item, dict):
            continue
        name = str(item.get("guest_name", "")).strip()
        if not name:
            continue
        guests.append(
            MatchedGuest(
                guest_name=name,
                table=int(item.get("table", 0) or 0),
                table_name=str(item.get("table_name", "")),
                language=str(item.get("language", "mk") or "mk"),
            )
        )
    return guests


def _legacy_single_guest(data: dict[str, Any]) -> MatchedGuest | None:
    name = str(data.get("guest_name", "")).strip()
    if not name:
        return None
    return MatchedGuest(
        guest_name=name,
        table=int(data.get("table", 0) or 0),
        table_name=str(data.get("table_name", "")),
        language=str(data.get("language", "mk") or "mk"),
    )


def _resolve_language(guests: list[MatchedGuest]) -> str:
    if not guests:
        return "mk"
    if all(g.language == "bg" for g in guests):
        return "bg"
    return "mk"
