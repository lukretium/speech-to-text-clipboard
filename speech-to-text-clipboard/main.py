#!/usr/bin/env python3
"""
Sprache aufnehmen (Right-Ctrl gedrückt halten) → Whisper → optional LLM → Clipboard.

Starten: python main.py
Konfiguration: config.yaml (siehe config.example.yaml), API-Keys in .env
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

# Projektroot für Imports
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pyperclip
from pynput import keyboard
from pynput.keyboard import Controller as KeyController

from config import load_config
from recorder import Recorder, float32_to_wav_bytes
from transcribe import transcribe_and_optional_llm, preload_local_whisper

def _simulate_paste() -> None:
    """Simuliert Einfügen (Cmd+V auf macOS, Ctrl+V auf Windows/Linux) ins fokussierte Feld."""
    import platform
    time.sleep(0.15)
    ctrl = KeyController()
    modifier = keyboard.Key.cmd if platform.system() == "Darwin" else keyboard.Key.ctrl
    ctrl.press(modifier)
    ctrl.press("v")
    ctrl.release("v")
    ctrl.release(modifier)


KEY_MAP = {
    "ctrl_r": keyboard.Key.ctrl_r,
    "ctrl": keyboard.Key.ctrl,
    "alt_r": keyboard.Key.alt_r,
    "shift_r": keyboard.Key.shift_r,
}


def main() -> None:
    config = load_config()
    audio_cfg = config.get("audio", {})
    key_name = config.get("push_to_talk_key", "ctrl_r")
    target_key = KEY_MAP.get(key_name, keyboard.Key.ctrl_r)

    sample_rate = audio_cfg.get("sample_rate", 16000)
    channels = audio_cfg.get("channels", 1)
    input_device = audio_cfg.get("input_device")

    recorder = Recorder(
        sample_rate=sample_rate,
        channels=channels,
        input_device=input_device,
    )

    # Lokales Whisper-Modell sofort im Hintergrund laden, dann ist die erste Aufnahme schnell
    w_cfg = config.get("whisper", {})
    if w_cfg.get("backend") == "local":
        preload_local_whisper(w_cfg.get("local_model", "small"))
        print("Lade Whisper-Modell im Hintergrund … (erste Aufnahme ist gleich schnell)")

    recording = False
    lock = threading.Lock()

    def on_key_event(key: keyboard.Key | None, is_press: bool) -> None:
        nonlocal recording
        try:
            if key != target_key:
                return
        except (AttributeError, TypeError):
            return

        with lock:
            if is_press:
                if not recording:
                    recording = True
                    recorder.start()
                    print(f"Aufnahme gestartet ({key_name} loslassen zum Beenden) …")
            else:
                if recording:
                    recording = False
                    audio = recorder.stop()
                    print("Aufnahme beendet, verarbeite …")
                    process_and_copy(audio, config)

    def process_and_copy(audio, cfg: dict) -> None:
        """In separatem Thread: Whisper → optional LLM → Clipboard."""
        def run() -> None:
            try:
                wav = float32_to_wav_bytes(audio, sample_rate)
                if not wav:
                    print("Keine Aufnahme (zu kurz?).")
                    return
                w_cfg = cfg.get("whisper", {})
                backend = w_cfg.get("backend", "openai")
                model_name = w_cfg.get("local_model", "small") if backend == "local" else w_cfg.get("model", "whisper-1")
                print(f"Transkription: {'lokal' if backend == 'local' else 'OpenAI'} ({model_name}), Sprache: {cfg.get('language') or 'Auto'}")
                text = transcribe_and_optional_llm(
                    wav,
                    whisper_backend=w_cfg.get("backend", "openai"),
                    whisper_model=w_cfg.get("model", "whisper-1"),
                    whisper_local_model=w_cfg.get("local_model", "small"),
                    language=cfg.get("language") or None,
                    whisper_prompt=w_cfg.get("prompt") or None,
                    llm_enabled=cfg.get("llm", {}).get("enabled", False),
                    llm_model=cfg.get("llm", {}).get("model"),
                    llm_system_prompt=cfg.get("llm", {}).get("system_prompt", ""),
                )
                if text:
                    pyperclip.copy(text)
                    print("In Zwischenablage kopiert:", text[:80] + ("…" if len(text) > 80 else ""))
                    if cfg.get("auto_paste", True):
                        _simulate_paste()
                else:
                    duration_sec = audio.shape[0] / sample_rate if audio.size else 0
                    print(f"Kein Text erkannt (Aufnahme: {duration_sec:.1f}s).")
                    print("  Tipp: 2–3 Sekunden deutlich sprechen, Mikrofon prüfen (Systemeinstellungen).")
            except Exception as e:
                print("Fehler:", e)

        threading.Thread(target=run, daemon=True).start()

    print(f"Bereit. {key_name} gedrückt halten zum Aufnehmen, loslassen zum Abschließen.")
    print("Beenden: Ctrl+C")
    with keyboard.Listener(on_press=lambda k: on_key_event(k, True), on_release=lambda k: on_key_event(k, False)) as listener:
        listener.join()


if __name__ == "__main__":
    main()
