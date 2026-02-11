# Speech-to-Text Clipboard

**Right Control** (oder konfigurierbare Taste) gedrückt halten → Sprache aufnehmen → Whisper transkribiert → optional LLM-Nachbearbeitung → **Text in Zwischenablage und direkt ins aktuell fokussierte Textfeld eingefügt**. Ähnlich [Superwhisper](https://superwhisper.com), mit austauschbaren Modellen.

## Voraussetzungen

- Python 3.10+
- Mikrofon
- **macOS:** Für globale Tastenerkennung: **Systemeinstellungen → Datenschutz & Sicherheit → Barrierefreiheit** (oder „Eingabeüberwachung“) → Terminal/Python/IDE hinzufügen und aktivieren

## Installation

```bash
cd speech-to-text-clipboard
uv sync   # oder: pip install -e .
# Optional, für schnellere lokale Transkription: uv sync --extra local
```

## Konfiguration

1. **Config anlegen**
   ```bash
   cp config.example.yaml config.yaml
   ```
2. **API-Keys** in `.env` setzen (z. B. für OpenAI/LiteLLM):
   ```bash
   cp .env.example .env
   # .env bearbeiten: OPENAI_API_KEY=sk-...
   ```

In `config.yaml` kannst du anpassen:

- **`push_to_talk_key`** – Taste zum Halten (z. B. `ctrl_r`, `ctrl`, `alt_r`, `shift_r`)
- **`auto_paste`** – nach dem Kopieren automatisch Einfügen (Cmd+V / Strg+V) ins fokussierte Feld (`true`/`false`, Standard: `true`)
- **`language`** – Sprache für Whisper (`de`, `en` oder leer für Auto). **`de`** fest setzen verbessert die deutsche Transkription.
- **`whisper.backend`** – `openai` (API) oder `local` (faster-whisper, schneller, offline)
- **`whisper.model`** – bei API: Modellname (z. B. `whisper-1` oder Proxy-Name)
- **`whisper.prompt`** – optionaler Kontexthinweis für bessere Erkennung (z. B. deutsche Fachbegriffe)
- **`whisper.local_model`** – bei `backend: local`: Modellgröße (`tiny`, `base`, `small`, `medium`, `large-v3`)
- **`llm.enabled`** – ob der Text noch durch ein LLM bereinigt werden soll (aus = schneller)
- **`llm.model`** – welches LLM (LiteLLM-Format, z. B. `openai/gpt-4o-mini`, `anthropic/claude-3-5-haiku`, `ollama/llama3.2`)

## Start

```bash
python main.py
```

- **Taste gedrückt halten** → Aufnahme startet  
- **Taste loslassen** → Aufnahme stoppt, Transkription + optional LLM, Ergebnis in die Zwischenablage und (wenn `auto_paste: true`) direkt ins fokussierte Textfeld eingefügt  
- **Beenden:** `Ctrl+C`

## Modell tauschen

- **Whisper:** In `config.yaml` unter `whisper.model` (z. B. `whisper-1`).
- **LLM:** Unter `llm.model` beliebige LiteLLM-Modelle, z. B.:
  - `openai/gpt-4o-mini`
  - `anthropic/claude-3-5-haiku`
  - `ollama/llama3.2` (lokal)
  - `openrouter/google/gemini-2.0-flash`

Passende API-Keys in `.env` setzen (z. B. `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`). LiteLLM-Doku: [Supported Models](https://docs.litellm.ai/docs/providers).

---

## Bessere Qualität & weniger Latenz

### Deutsche Transkription verbessern

- **`language: "de"`** in `config.yaml` setzen (nicht leer lassen), damit Whisper nicht ins Englische kippt.
- **`whisper.prompt`** nutzen: Kurzer Kontext oder typische Begriffe helfen bei Erkennung und Schreibweise, z. B.  
  `prompt: "Deutscher Diktattext. Begriffe: LiteLLM, API, Transkription."`

### Schneller werden

1. **Lokale Transkription (faster-whisper)** – keine Netz-Rundreise, oft 2–5× schneller:
   ```bash
   pip install faster-whisper   # oder: uv sync --extra local
   ```
   In `config.yaml`: `whisper.backend: "local"`, optional `whisper.local_model: "small"` (oder `base` für noch schneller, etwas schlechtere Qualität). Beim ersten Start wird das Modell einmal heruntergeladen.

2. **LLM-Schritt weglassen** – ein Roundtrip weniger:  
   `llm.enabled: false` in `config.yaml`, wenn du nur rohe Transkription brauchst.

3. **Kürzer sprechen** – kürzere Aufnahmen = weniger zu verarbeiten.

---

## Speech-to-Text über LiteLLM-Proxy (z. B. mit Bedrock als LLM)

**LLM** (z. B. Claude auf Bedrock) und **Speech-to-Text** (Whisper) sind getrennt:

- **Bedrock** = nur Text/LLM, **kein** Speech-to-Text.
- **Whisper** = OpenAI-Transkription. Dafür musst du im **LiteLLM-Proxy** ein Whisper-Modell anlegen.

### 1. Whisper im LiteLLM-Proxy hinzufügen

In der **Proxy-**`config.yaml` (auf dem Server, wo LiteLLM läuft) einen Eintrag für Audio-Transkription ergänzen:

```yaml
model_list:
  # Dein bestehendes Bedrock/Claude-Modell (Beispiel)
  - model_name: claude-sonnet
    litellm_params:
      model: bedrock/eu.anthropic.claude-sonnet-4-5-20250929-v1:0
      # ... deine Bedrock-Parameter

  # Speech-to-Text: Whisper (OpenAI)
  - model_name: whisper
    litellm_params:
      model: whisper-1
      api_key: os.environ/OPENAI_API_KEY
    model_info:
      mode: audio_transcription
```

Dafür braucht der **Proxy** einen **OpenAI API-Key** (nur für Whisper, Abrechnung nach Nutzung). Den `OPENAI_API_KEY` in der Umgebung des Proxy-Servers setzen (nicht zwingend in deiner lokalen `.env` für die App).

### 2. In dieser App

- **BASE_URL** in `.env` zeigt auf deinen Proxy (z. B. `https://stargate.nerdware.ai/litellm`).
- **whisper.model** in `config.yaml` = der Name, den der Proxy für Whisper exponiert, z. B. **`whisper`** (wie in `model_name` oben).
- **llm.model** in `config.yaml` = dein Bedrock-Modellname im Proxy, z. B. **`claude-sonnet`** (oder wie du es in `model_list` benannt hast).

Beispiel `config.yaml` (lokal):

```yaml
whisper:
  model: "whisper"   # Name aus der Proxy-model_list

llm:
  enabled: true
  model: "claude-sonnet"   # dein Bedrock-Modell im Proxy
  system_prompt: |
    Du bist ein Assistent für Diktat-Nachbearbeitung.
    ...
```

Zusammenfassung: **Für STT** Whisper im Proxy mit `mode: audio_transcription` + OpenAI-Key einrichten. **Für LLM** weiterhin Bedrock/Claude wie bisher; die App schickt beide Anfragen an dieselbe BASE_URL.
