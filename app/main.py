"""Wedding Welcomer — listen, match guest to table, speak the welcome."""

from __future__ import annotations

import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk

import numpy as np
from anthropic import Anthropic
from dotenv import load_dotenv

from app.ai_assistant import WelcomeResult, generate_welcome
from app.config_loader import load_config
from app.speech_input import PushToTalkRecorder, list_input_devices, transcribe_audio
from app.tts_output import speak

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


class WeddingWelcomerApp:
    MIN_RECORD_SECONDS = 0.4

    def __init__(self) -> None:
        self.config = load_config()
        self.ui = self.config.ui
        self.client = self._build_client()
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")
        self.speech_language = os.getenv("SPEECH_LANGUAGE", "mk-MK")
        self.voice = os.getenv("TTS_VOICE", "mk-MK-MarijaNeural")
        self.voice_bg = os.getenv("TTS_VOICE_BG", "bg-BG-KalinaNeural")
        self.tts_rate = os.getenv("TTS_RATE", "+25%")
        self.input_device: int | None = None
        self.busy = False
        self.recorder: PushToTalkRecorder | None = None

        self.root = tk.Tk()
        self.root.title(self.ui.app_title)
        self.root.geometry("720x580")
        self.root.minsize(640, 480)

        self._build_ui()
        self._set_status(self.ui.status_ready)
        self.text_entry.focus_set()

    def _build_client(self) -> Anthropic:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            messagebox.showwarning(
                self.ui.missing_api_key_title,
                self.ui.missing_api_key_message,
            )
        return Anthropic(api_key=api_key)

    def _build_ui(self) -> None:
        header = ttk.Frame(self.root, padding=12)
        header.pack(fill="x")

        ttk.Label(
            header,
            text=self.config.personality.event_name,
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            header,
            text=self.ui.instructions,
            wraplength=680,
        ).pack(anchor="w", pady=(4, 0))

        controls = ttk.Frame(self.root, padding=(12, 0))
        controls.pack(fill="x")

        self.listen_btn = tk.Button(
            controls,
            text=self.ui.hold_to_listen,
            font=("Segoe UI", 14, "bold"),
            bg="#7b2cbf",
            fg="white",
            activebackground="#9d4edd",
            activeforeground="white",
            relief="raised",
            padx=20,
            pady=16,
        )
        self.listen_btn.pack(pady=8)
        self.listen_btn.bind("<ButtonPress-1>", self._on_press)
        self.listen_btn.bind("<ButtonRelease-1>", self._on_release)

        device_row = ttk.Frame(controls)
        device_row.pack(fill="x", pady=(4, 0))
        ttk.Label(device_row, text=self.ui.microphone).pack(side="left")

        self.device_var = tk.StringVar()
        devices = list_input_devices()
        device_labels = [self.ui.default_device] + [
            f"{idx}: {name}" for idx, name in devices
        ]
        self.device_combo = ttk.Combobox(
            device_row,
            textvariable=self.device_var,
            values=device_labels,
            state="readonly",
            width=60,
        )
        self.device_combo.set(self.ui.default_device)
        self.device_combo.pack(side="left", padx=(8, 0))

        text_row = ttk.Frame(controls)
        text_row.pack(fill="x", pady=(12, 0))
        ttk.Label(text_row, text=self.ui.type_guest_label).pack(side="left")

        self.text_var = tk.StringVar()
        self.text_entry = ttk.Entry(text_row, textvariable=self.text_var, width=40)
        self.text_entry.pack(side="left", padx=(8, 8), fill="x", expand=True)
        self.text_entry.bind("<Return>", self._on_text_submit)

        self.text_btn = ttk.Button(
            text_row,
            text=self.ui.welcome_guest,
            command=self._on_text_submit,
        )
        self.text_btn.pack(side="left")

        self.status_var = tk.StringVar()
        ttk.Label(self.root, textvariable=self.status_var, padding=(12, 8)).pack(
            anchor="w"
        )

        log_frame = ttk.LabelFrame(self.root, text=self.ui.session_log, padding=8)
        log_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.log = scrolledtext.ScrolledText(
            log_frame,
            height=14,
            font=("Consolas", 10),
            wrap="word",
        )
        self.log.pack(fill="both", expand=True)
        self.log.configure(state="disabled")

        footer = ttk.Frame(self.root, padding=(12, 0, 12, 12))
        footer.pack(fill="x")
        ttk.Button(footer, text=self.ui.reload_config, command=self._reload_config).pack(
            side="left"
        )
        ttk.Button(footer, text=self.ui.test_speakers, command=self._test_speakers).pack(
            side="left", padx=(8, 0)
        )

    def _selected_device(self) -> int | None:
        value = self.device_var.get()
        if value == self.ui.default_device or not value:
            return None
        return int(value.split(":", 1)[0])

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    def _append_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _voice_for(self, language: str) -> str:
        return self.voice_bg if language == "bg" else self.voice

    def _reload_config(self) -> None:
        self.config = load_config()
        self.ui = self.config.ui
        self.root.title(f"{self.ui.app_title} — {self.config.personality.event_name}")
        self._append_log(self.ui.log_reloaded)
        self._set_status(self.ui.status_config_reloaded)

    def _test_speakers(self) -> None:
        if self.busy:
            return
        self.busy = True
        self._set_status(self.ui.status_testing_speakers)

        def run() -> None:
            try:
                speak(
                    self.ui.test_speaker_phrase,
                    voice=self.voice,
                    rate=self.tts_rate,
                )
                self.root.after(
                    0, lambda: self._set_status(self.ui.status_speaker_test_done)
                )
            except Exception as exc:  # noqa: BLE001
                self.root.after(
                    0,
                    lambda: messagebox.showerror(
                        self.ui.speaker_test_failed_title, str(exc)
                    ),
                )
            finally:
                self.root.after(0, lambda: setattr(self, "busy", False))

        threading.Thread(target=run, daemon=True).start()

    def _on_press(self, _event: tk.Event) -> None:
        if self.busy:
            return
        self.busy = True
        self.listen_btn.configure(bg="#5a189a", text=self.ui.listening)
        self._set_status(self.ui.status_listening)
        self.input_device = self._selected_device()
        self.recorder = PushToTalkRecorder(device=self.input_device)
        self.recorder.start()

    def _on_release(self, _event: tk.Event) -> None:
        if not self.busy or self.recorder is None:
            return
        audio = self.recorder.stop()
        self.recorder = None
        self.listen_btn.configure(bg="#7b2cbf", text=self.ui.hold_to_listen)

        if audio.size < int(self.MIN_RECORD_SECONDS * 16_000):
            self.busy = False
            self._set_status(self.ui.status_hold_longer)
            return

        self._set_status(self.ui.status_processing)
        threading.Thread(target=self._process_recording, args=(audio,), daemon=True).start()

    def _on_text_submit(self, _event: tk.Event | None = None) -> None:
        if self.busy:
            return
        transcript = self.text_var.get().strip()
        if not transcript:
            self._set_status(self.ui.status_type_first)
            return

        self.busy = True
        self.text_btn.configure(state="disabled")
        self.listen_btn.configure(state="disabled")
        self._set_status(self.ui.status_processing)
        threading.Thread(
            target=self._process_transcript,
            args=(transcript, self.ui.log_typed),
            daemon=True,
        ).start()

    def _process_recording(self, audio: np.ndarray) -> None:
        try:
            self.root.after(0, lambda: self._set_status(self.ui.status_transcribing))
            transcript = transcribe_audio(audio, language=self.speech_language)
            self._process_transcript(transcript, self.ui.log_guest_said)
        except Exception as exc:  # noqa: BLE001
            self.root.after(
                0,
                lambda: messagebox.showerror(self.ui.error_title, str(exc)),
            )
            self.root.after(0, lambda: self._set_status(self.ui.status_error))
            self.root.after(0, self._set_idle)

    def _process_transcript(self, transcript: str, log_prefix: str) -> None:
        try:
            empty = self.ui.log_empty
            self.root.after(
                0,
                lambda: self._append_log(f"{log_prefix}: {transcript or empty}"),
            )

            self.root.after(0, lambda: self._set_status(self.ui.status_finding_table))
            result = generate_welcome(self.client, self.config, transcript, self.model)

            self.root.after(0, lambda: self._show_result(result, transcript))
            self.root.after(0, lambda: self._set_status(self.ui.status_speaking))

            speak(result.spoken_text, voice=self._voice_for(result.language), rate=self.tts_rate)
            self.root.after(0, lambda: self._set_status(self.ui.status_ready_next))
            self.root.after(0, lambda: self.text_var.set(""))
        except Exception as exc:  # noqa: BLE001
            self.root.after(
                0,
                lambda: messagebox.showerror(self.ui.error_title, str(exc)),
            )
            self.root.after(0, lambda: self._set_status(self.ui.status_error))
        finally:
            self.root.after(0, self._set_idle)

    def _set_idle(self) -> None:
        self.busy = False
        self.text_btn.configure(state="normal")
        self.listen_btn.configure(state="normal")

    def _show_result(self, result: WelcomeResult, transcript: str) -> None:
        if result.status in ("matched", "partial"):
            self._log_matched_guests(result)
            if result.status == "partial":
                self._append_log(self.ui.log_partial.format(transcript=transcript))
        elif result.status == "unknown":
            self._append_log(
                self.ui.log_unknown.format(transcript=transcript)
            )
        else:
            self._append_log(self.ui.log_unclear)
        self._append_log(self.ui.log_says.format(text=result.spoken_text))
        self._append_log("-" * 40)

    def _log_matched_guests(self, result: WelcomeResult) -> None:
        guests = result.guests
        if not guests and result.guest_name:
            self._append_log(
                self.ui.log_matched.format(
                    name=result.guest_name,
                    table=result.table,
                    table_name=result.table_name,
                )
            )
            return

        if len(guests) > 1:
            names = ", ".join(g.guest_name for g in guests)
            tables = {g.table for g in guests}
            if len(tables) == 1:
                first = guests[0]
                self._append_log(
                    self.ui.log_matched_multi.format(
                        names=names,
                        table=first.table,
                        table_name=first.table_name,
                    )
                )
            else:
                for guest in guests:
                    self._append_log(
                        self.ui.log_matched.format(
                            name=guest.guest_name,
                            table=guest.table,
                            table_name=guest.table_name,
                        )
                    )
            return

        if guests:
            guest = guests[0]
            self._append_log(
                self.ui.log_matched.format(
                    name=guest.guest_name,
                    table=guest.table,
                    table_name=guest.table_name,
                )
            )

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    WeddingWelcomerApp().run()


if __name__ == "__main__":
    main()
