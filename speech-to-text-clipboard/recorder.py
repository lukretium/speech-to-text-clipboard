"""Audio-Aufnahme: Start bei Key-Down, Stop bei Key-Up."""
import io
import queue
import threading
import wave

import numpy as np
import sounddevice as sd


class Recorder:
    """Zeichnet Audio auf. start() beginnt, stop() beendet und liefert die Aufnahme."""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        input_device: int | None = None,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.input_device = input_device
        self._stream: sd.InputStream | None = None
        self._queue: queue.Queue = queue.Queue()
        self._chunks: list[np.ndarray] = []
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        self._stop_event.clear()
        self._chunks = []

        def callback(indata, _frames, _time, _status):
            if _status:
                print("Audio:", _status)
            try:
                self._queue.put_nowait(indata.copy())
            except queue.Full:
                pass

        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="float32",
            device=self.input_device,
            blocksize=int(self.sample_rate * 0.1),
            callback=callback,
        )
        self._stream.start()

        def collect():
            while not self._stop_event.is_set():
                try:
                    block = self._queue.get(timeout=0.05)
                    self._chunks.append(block)
                except queue.Empty:
                    continue
            if self._stream:
                self._stream.stop()
                self._stream.close()
                self._stream = None
            # restliche Blöcke
            while True:
                try:
                    self._chunks.append(self._queue.get_nowait())
                except queue.Empty:
                    break

        self._thread = threading.Thread(target=collect, daemon=True)
        self._thread.start()

    def stop(self) -> np.ndarray:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None
        if not self._chunks:
            return np.array([], dtype=np.float32)
        return np.concatenate(self._chunks, axis=0)


def float32_to_wav_bytes(audio: np.ndarray, sample_rate: int) -> bytes:
    """Konvertiert float32-Mono zu WAV-Bytes (16-bit PCM) für die Whisper API."""
    if audio.size == 0:
        return b""
    audio = np.squeeze(audio)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    audio_int16 = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(audio_int16.tobytes())
    return buf.getvalue()
