"""Whisper (STT) und optional LLM-Nachbearbeitung – Modell austauschbar."""
import os
import tempfile
from pathlib import Path

import litellm
from openai import OpenAI


def transcribe_with_whisper_openai(
    wav_bytes: bytes,
    *,
    model: str = "whisper-1",
    language: str | None = None,
    prompt: str | None = None,
) -> str:
    """Transkribiert Audio (OpenAI Whisper API) und gibt den Text zurück."""
    if not wav_bytes or len(wav_bytes) < 100:
        return ""

    base_url = os.environ.get("BASE_URL")
    api_key = (
        os.environ.get("OPENAI_API_KEY")
        or os.environ.get("ANTHROPIC_API_KEY")
    )
    if not api_key:
        raise ValueError(
            "Setze OPENAI_API_KEY oder ANTHROPIC_API_KEY in .env (bei Proxy reicht oft einer)."
        )
    client = OpenAI(
        api_key=api_key,
        base_url=base_url if base_url else None,
    )
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(wav_bytes)
        path = f.name
    try:
        with open(path, "rb") as audio_file:
            kwargs = {
                "model": model,
                "file": audio_file,
                "language": language or None,
                "response_format": "text",
            }
            if prompt:
                kwargs["prompt"] = prompt
            transcript = client.audio.transcriptions.create(**kwargs)
        return transcript if isinstance(transcript, str) else transcript.get("text", "")
    finally:
        Path(path).unlink(missing_ok=True)


def preload_local_whisper(model_size: str = "small") -> None:
    """Lädt das lokale Whisper-Modell im Hintergrund vor (damit die erste Aufnahme schnell geht)."""
    def _load():
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            return
        if not hasattr(transcribe_with_whisper_local, "_model_cache"):
            transcribe_with_whisper_local._model_cache = {}
        cache = transcribe_with_whisper_local._model_cache
        if model_size not in cache:
            cache[model_size] = WhisperModel(model_size, device="auto", compute_type="auto")

    import threading
    t = threading.Thread(target=_load, daemon=True)
    t.start()


def transcribe_with_whisper_local(
    wav_bytes: bytes,
    *,
    model_size: str = "small",
    language: str | None = None,
    prompt: str | None = None,
) -> str:
    """Transkribiert lokal mit faster-whisper (schnell, keine API)."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise ImportError(
            "Lokale Transkription braucht: pip install faster-whisper"
        ) from None

    if not wav_bytes or len(wav_bytes) < 100:
        return ""

    # Modell einmal laden und cachen (beim ersten Mal kann das 10–30 Sekunden dauern)
    if not hasattr(transcribe_with_whisper_local, "_model_cache"):
        transcribe_with_whisper_local._model_cache = {}
    cache = transcribe_with_whisper_local._model_cache
    if model_size not in cache:
        print("Whisper-Modell wird geladen (nur beim ersten Mal) …")
        cache[model_size] = WhisperModel(model_size, device="auto", compute_type="auto")

    model = cache[model_size]
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(wav_bytes)
        path = f.name
    try:
        segments, _info = model.transcribe(
            path,
            language=language or None,
            initial_prompt=prompt or None,
            vad_filter=True,
        )
        return " ".join((s.text or "") for s in segments).strip()
    finally:
        Path(path).unlink(missing_ok=True)


def transcribe_with_whisper(
    wav_bytes: bytes,
    *,
    backend: str = "openai",
    model: str = "whisper-1",
    language: str | None = None,
    prompt: str | None = None,
    local_model: str = "small",
) -> str:
    """Transkription je nach backend: openai (API) oder local (faster-whisper)."""
    if backend == "local":
        return transcribe_with_whisper_local(
            wav_bytes,
            model_size=local_model,
            language=language,
            prompt=prompt,
        )
    return transcribe_with_whisper_openai(
        wav_bytes,
        model=model,
        language=language,
        prompt=prompt,
    )


def process_with_llm(text: str, *, model: str, system_prompt: str) -> str:
    """Sendet den transkribierten Text an ein LLM (LiteLLM) und gibt die Antwort zurück."""
    if not text.strip():
        return text
    base_url = os.environ.get("BASE_URL")
    kwargs = {}
    if base_url:
        kwargs["api_base"] = base_url
    response = litellm.completion(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
        **kwargs,
    )
    content = response.choices[0].message.content
    return (content or "").strip()


def transcribe_and_optional_llm(
    wav_bytes: bytes,
    *,
    whisper_backend: str,
    whisper_model: str,
    whisper_local_model: str,
    language: str | None,
    whisper_prompt: str | None,
    llm_enabled: bool,
    llm_model: str | None,
    llm_system_prompt: str,
) -> str:
    """Transkription mit Whisper, optional Nachbearbeitung durch LLM."""
    text = transcribe_with_whisper(
        wav_bytes,
        backend=whisper_backend,
        model=whisper_model,
        language=language or None,
        prompt=whisper_prompt or None,
        local_model=whisper_local_model,
    )
    if not text:
        return ""
    if llm_enabled and llm_model and llm_system_prompt:
        text = process_with_llm(
            text,
            model=llm_model,
            system_prompt=llm_system_prompt,
        )
    return text
