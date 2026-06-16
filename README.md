# Wedding Greeter

A wedding entrance assistant that listens for guest names, looks them up in a seating map, and speaks a personalized welcome with table directions. Built for Macedonian and Bulgarian guests, with optional per-guest jokes.

**Recommended setup:** run the server on a laptop and open the web app on a phone (mic + speakers on the phone, logic on the laptop).

## Features

- **Wake phrase** — say „Здраво живо“; the assistant replies with a short prompt, then listens for name(s)
- **Multiple guests** — e.g. „Иван и Антонио“ in one request
- **Speech or text** — hold-free voice flow on phone, or type names as fallback
- **Macedonian & Bulgarian** — UI, speech recognition, and TTS; per-guest `language: bg` in config
- **Configurable** — seating map, jokes, tone, and UI strings in YAML (reload without restart)
- **Desktop mode** — optional tkinter app using the laptop mic and speakers

## How it works

```
Phone mic → speech-to-text (browser / Google) → text only
     ↓
Laptop server → Claude matches names + writes welcome (Anthropic API)
     ↓
Edge TTS → MP3 → phone speakers
```

Audio never goes to Anthropic. Tokens are used only for guest matching and welcome text.

## Requirements

- Python 3.10+
- [Anthropic API key](https://console.anthropic.com/) (Claude Haiku is enough)
- Same Wi‑Fi for laptop and phone (web mode)
- Chrome on the phone (for wake phrase + microphone)

## Quick start

```bash
git clone https://github.com/ickobombata/wedding-greater.git
cd wedding-greater

python cli/parts.py install
```

Edit `.env` and set your API key:

```env
ANTHROPIC_API_KEY=sk-ant-...
```

Start the web server:

```bash
python cli/parts.py serve
```

Open the **Phone URL** printed in the terminal (e.g. `https://192.168.x.x:8443`). Accept the self-signed certificate once and allow the microphone.

### At the entrance

1. Say **„Здраво живо“**
2. Listen for the assistant’s reply (e.g. „Здраво, кажи како се викаш!“)
3. Say the guest name(s)
4. Pause briefly, or tap **„Готов сум“** — the welcome plays on the phone

## CLI commands

| Command | Description |
|--------|-------------|
| `python cli/parts.py install` | Install dependencies; creates `.env` from `.env.example` |
| `python cli/parts.py serve` | HTTPS web server for phone browser |
| `python cli/parts.py run` | Desktop GUI (laptop mic + speakers) |
| `python cli/parts.py test-tts` | Play a test phrase on laptop speakers |
| `python cli/parts.py list-mics` | List microphones (desktop mode) |

## Configuration

Reload from the phone with **„Превчитај конфиг“**, or restart the server after editing `.env`.

| File | Purpose |
|------|---------|
| `config/seating.yaml` | Guests, aliases, table, optional `joke` and `language: bg` |
| `config/personality.yaml` | Event name, tone, generic jokes, fallback messages |
| `config/ui.yaml` | UI text, wake phrase, wake reply phrases, status messages |
| `.env` | API key, models, voices, port (not committed to git) |

### Example guest entry

```yaml
- name: "Иван Димитров"
  aliases: ["Девер", "Иван"]
  table: 3
  table_name: "Пријатели на Мартин"
  language: bg
  joke: "Вземи вземи девере, чашка по чашка!"
```

### Wake phrase and replies

In `config/ui.yaml`:

```yaml
wake_phrase: "Здраво живо"
wake_replies:
  - "Здраво, кажи како се викаш!"
  - "Добредојде! Кого да го поздравам?"
```

## Environment variables

See `.env.example`:

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | — | Required |
| `ANTHROPIC_MODEL` | `claude-haiku-4-5-20251001` | Claude model for matching |
| `SPEECH_LANGUAGE` | `mk-MK` | Default STT language |
| `TTS_VOICE` | `mk-MK-MarijaNeural` | Macedonian voice (Edge TTS) |
| `TTS_VOICE_BG` | `bg-BG-KalinaNeural` | Bulgarian voice |
| `TTS_RATE` | `+25%` | Speech speed |
| `WEB_PORT` | `8443` | HTTPS port for web app |

## Project layout

```
app/           Python backend (AI, TTS, web server, desktop GUI)
cli/parts.py   Project CLI
config/        YAML configuration
web/           Mobile web UI (HTML, JS, CSS)
certs/         Auto-generated HTTPS certs (local, gitignored)
```

## License

Apache 2.0 — see [LICENSE](LICENSE).
