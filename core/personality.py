import os
import sys
from typing import List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.ai_provider import chat_with_groq
from config.settings import ASSISTANT_NAME, TOJI_SYSTEM_PROMPT, USER_NAME, AI_BACKEND

conversation_history: List[dict] = []


def _build_messages(user_input: str) -> list[dict]:
    recent_history = conversation_history[-16:]
    return [
        {"role": "system", "content": TOJI_SYSTEM_PROMPT},
        *recent_history,
        {"role": "user", "content": user_input},
    ]


def chat(user_input: str) -> str:
    global conversation_history

    user_input = (user_input or "").strip()
    if not user_input:
        return "I did not receive any text to process."

    try:
        messages = _build_messages(user_input)
        if AI_BACKEND == "huggingface":
            from core.hf_provider import chat_with_hf
            reply = chat_with_hf(messages)
        else:
            reply = chat_with_groq(messages)

        conversation_history.append({"role": "user", "content": user_input})
        conversation_history.append({"role": "assistant", "content": reply})
        conversation_history = conversation_history[-40:]

        return reply

    except Exception as e:
        print(f"Groq Error: {e}")
        return f"Connection issue, {USER_NAME}. Check the network and API key."


def reset_conversation():
    global conversation_history
    conversation_history = []