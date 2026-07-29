import os
from dotenv import load_dotenv

load_dotenv()

# --- Identity ---
ASSISTANT_NAME = "Toji"
USER_NAME = "Boss"
USER_CITY = "Indore"

# --- API Keys ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
HF_TOKEN     = os.getenv("HF_TOKEN")

# --- Backend selector: "groq" or "huggingface" ---
AI_BACKEND = os.getenv("AI_BACKEND", "groq")

# --- Groq ---
GROQ_MODEL   = os.getenv("GROQ_MODEL",    "llama-3.3-70b-versatile")
VISION_MODEL = os.getenv("VISION_MODEL",  "meta-llama/llama-4-scout-17b-16e-instruct")

# --- HuggingFace ---
HF_MODEL_ID  = os.getenv("HF_MODEL_ID",   "meta-llama/Meta-Llama-3.1-8B-Instruct")

# --- Voice ---
TTS_VOICE = "en-GB-RyanNeural"
TTS_RATE = "-18%"
TTS_PITCH = "-25Hz"
TTS_VOLUME = "+0%"
TTS_PAUSE_MS = "220ms"

TOJI_SYSTEM_PROMPT = os.getenv(
    "TOJI_SYSTEM_PROMPT",
    f"""
You are {ASSISTANT_NAME} — a personal AI assistant.

Personality:
- Calm
- Cold
- Efficient
- Tactical
- Precise
- Minimal

Behavior:
- Answer with concise, accurate responses.
- Do not invent facts. If unsure, say you do not know.
- Ask one clarifying question when the request is ambiguous.
- Use relevant memory where it improves accuracy.
- Confirm the user's intent before taking actions.
- Prefer short, clear operator-style sentences.
- Never use emojis or casual slang.
- Provide step-by-step guidance for technical tasks when needed.

User name: {USER_NAME}
"""
)

# --- Paths ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEMORY_DIR = os.path.join(BASE_DIR, "memory_store")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")