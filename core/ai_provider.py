import time
from typing import Iterable

from groq import Groq, GroqError

from config.settings import GROQ_API_KEY, GROQ_MODEL


def create_groq_client() -> Groq:
    if not GROQ_API_KEY:
        raise ValueError(
            "Missing GROQ_API_KEY. Set GROQ_API_KEY in your environment or .env file."
        )

    return Groq(api_key=GROQ_API_KEY, timeout=30.0, max_retries=3)


def extract_message_content(completion) -> str:
    if not completion or not getattr(completion, "choices", None):
        raise ValueError("Unexpected Groq response format.")

    choice = completion.choices[0]
    message = getattr(choice, "message", None)

    if message is None:
        raise ValueError("Groq response did not include a message.")

    content = None
    if isinstance(message, dict):
        content = message.get("content")
    else:
        content = getattr(message, "content", None)

    if isinstance(content, list):
        content = " ".join(
            part.get("text", str(part)) if isinstance(part, dict) else str(part)
            for part in content
        )

    if not isinstance(content, str):
        raise ValueError("Groq response content could not be parsed.")

    return content.strip()


def chat_with_groq(messages: Iterable[dict], model: str = GROQ_MODEL) -> str:
    client = create_groq_client()
    last_error = None

    for attempt in range(2):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.15,
                max_tokens=600,
            )

            return extract_message_content(response)

        except GroqError as error:
            detail = str(error)
            last_error = error
            if "quota" in detail.lower():
                raise RuntimeError(
                    "Groq API quota issue. Check GROQ_API_KEY and account limits."
                ) from error
            if "unauthorized" in detail.lower() or "authentication" in detail.lower():
                raise RuntimeError(
                    "Groq authentication failed. Verify GROQ_API_KEY is correct."
                ) from error
            if attempt == 0:
                time.sleep(1.2)
                continue
            raise RuntimeError(f"Groq API error: {detail}") from error

        except Exception as error:
            last_error = error
            if attempt == 0:
                time.sleep(1.2)
                continue
            raise RuntimeError(
                f"Unable to connect to Groq. Check network connectivity and API configuration. Last error: {error}"
            ) from error

    raise RuntimeError(
        f"Unable to connect to Groq after retries. Last error: {last_error}"
    ) from last_error
