# TOJI — Personal AI Assistant

TOJI is a local-first, voice-driven personal assistant for Windows, combining voice I/O, on-screen HUDs, document querying, vision helpers and short system automation skills.

This repository bundles a lightweight HUD (a PyQt5 overlay), continuous listening + routing logic, local memory via ChromaDB and a set of modular skills for music, files, PDF querying, system monitoring, vision and more.

Key design goals:
- Local-first operation for privacy (local audio + ChromaDB memory)
- Modular skills that route commands to small handlers under `skills/`
- Multiple UI options: compact HUD and a themed Anime HUD
- Extensible AI provider layer (OpenAI and Hugging Face supported)

---

## Quick Start

- Clone the repository and open it in a terminal.

1) Create a Python virtual environment and activate it:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2) Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

3) Copy `.env.example` → `.env` and fill API keys as required (see "Configuration" below).

4) Run the full assistant (HUD + background assistant):

```powershell
python run.py
```

Alternative UI (standalone HUD preview):

```powershell
python hud/overlay.py
```

Anime-style HUD (larger themed UI):

```powershell
python anime_hud.py
```

---

## Configuration

- Copy `.env.example` to `.env` and set keys. Sensitive items must not be committed.
- Typical variables:
    - `OPENAI_API_KEY` — OpenAI API key (if using OpenAI provider)
    - `NEWS_API_KEY` — NewsAPI key (optional)
    - `WEATHER_API_KEY` — OpenWeatherMap key (optional)
    - `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` — optional for Spotify control

Configuration file: see [config/settings.py](config/settings.py) for adjustable defaults.

Important: do NOT commit `.env` to git. The repository includes a `.gitignore` that excludes `.env` and local memory.

---

## What TOJI Can Do (Features)

- Continuous voice listening and spoken responses (`core/main.py`, `core/voice.py`).
- Natural language routing to specialized skills: music control, PC control, file management, system monitoring, PDF question-answering, screen-aware commands, and vision helpers (`skills/`).
- Local semantic memory using ChromaDB stored under `memory_store/` for context-aware replies (`core/memory.py`).
- HUD overlay showing status, transcripts, and document overlays (`hud/overlay.py`).
- Alternative Anime HUD with richer visuals and a PDF browser (`anime_hud.py`).
- PDF querying: upload and ask questions about PDFs; results can be shown in the HUD overlay (`skills/pdf_query.py`).
- Vision & screen awareness: basic object/region detection and window/process metadata integration (`skills/vision.py`, `skills/screen_awareness.py`).
- Multiple AI backends: OpenAI & Hugging Face provider layers are available (`core/ai_provider.py`, `core/hf_provider.py`).
- Offline-friendly TTS via `edge-tts` and local audio playback (`core/voice.py`).

---

## Voice Commands & Examples

TOJI accepts plain-language voice commands. Examples:

- "Toji" — wake word to get attention.
- "Play <song name>" — play music via Spotify integration.
- "Pause" / "Skip song" — control playback.
- "What's the weather" — current conditions via OpenWeatherMap.
- "Show PDFs" / "Search my PDFs for `<term>`" — PDF querying and overlay.
- "Take a screenshot" — saves a screenshot to your Desktop.
- "Create folder X on Desktop" — file/folder automation.
- "System status" — CPU, RAM, disk usage and top processes.
- "Describe this screen" — vision-based descriptions (where supported).
- "Reset" or "Clear memory" — clear conversation memory.

If a command is not matched by a skill, it falls back to the configured AI provider for an open-ended reply.

---

## Project Layout (important files)

- `run.py` — main launcher that starts the HUD and assistant thread. See [run.py](run.py).
- `anime_hud.py` — larger themed HUD UI for an alternative visual experience. See [anime_hud.py](anime_hud.py).
- `requirements.txt` — pinned dependencies. See [requirements.txt](requirements.txt).
- `core/` — core runtime code:
    - `core/main.py` — command router and main loop. See [core/main.py](core/main.py).
    - `core/voice.py` — TTS / STT glue.
    - `core/personality.py` — AI chat interface.
    - `core/memory.py` — ChromaDB integration.
    - `core/ai_provider.py`, `core/hf_provider.py` — provider adapters.
- `skills/` — modular skill handlers (`music.py`, `pc_control.py`, `pdf_query.py`, `vision.py`, etc.).
- `hud/` — HUD code and overlays (`hud/overlay.py`).
- `memory_store/` — local ChromaDB files (ignored by git).

---

## Development & Extending

- Add a new skill by creating a handler in `skills/` and exporting a function like `handle_<skill>_command(cmd)`; then import and route it from `core/main.py`.
- AI providers: implement the same `chat()` interface in `core/ai_provider.py` or `core/hf_provider.py`.
- HUD integration: the HUD exposes signals used in `core/main.py` (`hud_status_callback`, `hud_text_callback`) so UI can receive status updates and transcripts.

Testing locally:

```powershell
python -m pip install -r requirements.txt
python -c "from core.main import run; print('smoke test imports OK')"
```

---

## Troubleshooting

- Microphone not detected: ensure `PyAudio` is installed and your device is enabled in Windows Audio settings.
- PyQt5 HUD not showing: check that `PyQt5` is installed and no conflicting Qt platform plugins exist.
- Slow startup / missing models: optional vision/face packages (dlib/opencv/face_recognition) are not required but can be heavy to install.

Logs and runtime errors are printed to the terminal where `run.py` was started.

---

## Contributing

1. Fork the repo and create a feature branch.
2. Keep secrets out of commits — use `.env` and ensure it is listed in `.gitignore`.
3. Open a pull request with a clear description and small, focused changes.

If you'd like, I can add a `CONTRIBUTING.md` and a simple `LICENSE` file for you.

---

## Acknowledgements & Libraries

- Speech input: `SpeechRecognition`, `PyAudio`
- TTS: `edge-tts`, `pygame` for playback
- UI: `PyQt5` for HUDs
- Local memory: `chromadb`

---

If you'd like the README to include even more detail (example transcripts, environment screenshots, or per-skill docs), tell me which parts to expand and I'll add them.
---

## What's New (Latest Features)

- Vision interactions: object detection and simple screen reading via `skills/vision.py`.
- PDF querying: ask questions over PDF documents using `skills/pdf_query.py`.
- Screen awareness: context-aware actions based on the active window in `skills/screen_awareness.py`.
- Anime HUD: an alternate HUD UI available as `anime_hud.py` for a themed overlay preview.
- Multiple AI providers: support for OpenAI and Hugging Face models (`core/ai_provider.py`, `core/hf_provider.py`).
- Persistent local memory stored in `memory_store/` using ChromaDB.
- Improved offline TTS support via `edge-tts` integration in `core/voice.py`.

## Contributing & Pushing to GitHub

- Do NOT commit your `.env` file — keep API keys private. Copy `.env.example` → `.env` and fill values.
- Create an isolated environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

- Common git workflow:

```bash
git init
git add .
git commit -m "Initial commit: update README and add .gitignore"
git branch -M main
git remote add origin <YOUR_REPO_URL>
git push -u origin main
```

## Notes

- The repo includes a local `memory_store/` SQLite DB — this is ignored by `.gitignore` by default.
- If you add large assets (models, recordings), place them outside the repo or add specific ignores.

If you'd like, I can also create a short `CONTRIBUTING.md` and a `LICENSE` file before you push.
