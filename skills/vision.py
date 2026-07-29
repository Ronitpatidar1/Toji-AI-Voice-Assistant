import base64
import io
import os
import sys

import pyautogui
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import GROQ_API_KEY, VISION_MODEL

_SCREEN_PROMPT = (
    "You are a helpful AI assistant analyzing a screenshot. "
    "Describe what is on the screen: name the application, describe the visible content, "
    "and state what the user appears to be working on. "
    "Be specific and concise. Under 3 sentences."
)

_HELP_PROMPT = (
    "You are a helpful AI assistant. Analyze this screenshot and provide actionable help. "
    "Identify what the user is working on, note any visible errors or issues, "
    "and suggest the most useful next step. Be direct and concise."
)

_READ_PROMPT = (
    "Read and transcribe all visible text on this screen. "
    "Preserve structure where possible. Omit UI chrome like menus and toolbars — "
    "focus on the main content area."
)


def _capture() -> Image.Image:
    return pyautogui.screenshot()


def _to_base64(img: Image.Image) -> str:
    w, h = img.size
    if w > 1920:
        img = img.resize((1920, int(h * 1920 / w)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def _call_vision(b64: str, prompt: str) -> str:
    from groq import Groq
    client = Groq(api_key=GROQ_API_KEY)
    response = client.chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                ],
            }
        ],
        max_tokens=400,
        temperature=0.1,
    )
    return response.choices[0].message.content.strip()


def analyze_screen(prompt: str = _SCREEN_PROMPT) -> str:
    """Capture current screen and describe it using a vision model."""
    try:
        img = _capture()
        b64 = _to_base64(img)
        return _call_vision(b64, prompt)
    except Exception as e:
        return f"Vision analysis failed: {e}"


def get_screen_help() -> str:
    """Analyze screen and offer contextual help."""
    return analyze_screen(_HELP_PROMPT)


def read_screen_text() -> str:
    """Read and transcribe visible text on screen."""
    return analyze_screen(_READ_PROMPT)


def analyze_image_file(path: str, prompt: str = "Describe this image in detail.") -> str:
    """Analyze a specific image file."""
    try:
        with Image.open(path) as img:
            b64 = _to_base64(img.convert("RGB"))
        return _call_vision(b64, prompt)
    except Exception as e:
        return f"Image analysis failed: {e}"


def handle_vision_command(command: str) -> str | None:
    """Route vision-related voice commands."""
    cmd = command.lower()

    read_triggers = ["read my screen", "read the screen", "read what's on", "read screen"]
    if any(t in cmd for t in read_triggers):
        return read_screen_text()

    help_triggers = [
        "help me with this", "help me with what", "what should i do",
        "what do i do next", "assist me", "give me advice"
    ]
    if any(t in cmd for t in help_triggers):
        return get_screen_help()

    see_triggers = [
        "what's on my screen", "what is on my screen", "what do you see",
        "describe my screen", "analyze my screen", "analyze the screen",
        "what am i working on", "take a look", "look at my screen",
        "what's on screen", "screen context", "what am i doing"
    ]
    if any(t in cmd for t in see_triggers):
        return analyze_screen()

    return None
