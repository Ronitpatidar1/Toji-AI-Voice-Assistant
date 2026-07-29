import time
from typing import Iterable

from huggingface_hub import InferenceClient
from huggingface_hub.errors import HfHubHTTPError

from config.settings import HF_TOKEN, HF_MODEL_ID


def create_hf_client(model: str) -> InferenceClient:
    if not HF_TOKEN:
        raise ValueError(
            "Missing HF_TOKEN. Get a free token at huggingface.co/settings/tokens "
            "and add HF_TOKEN=hf_... to your .env file."
        )
    return InferenceClient(model=model, token=HF_TOKEN)


def chat_with_hf(messages: Iterable[dict], model: str = HF_MODEL_ID) -> str:
    client = create_hf_client(model)
    last_error = None

    for attempt in range(2):
        try:
            response = client.chat_completion(
                messages=list(messages),
                max_tokens=600,
                temperature=0.15,
            )
            content = response.choices[0].message.content
            return (content or "").strip()

        except HfHubHTTPError as error:
            detail = str(error)
            last_error = error
            if "401" in detail or "403" in detail:
                raise RuntimeError(
                    "HuggingFace authentication failed. Check HF_TOKEN in your .env."
                ) from error
            if "429" in detail:
                raise RuntimeError(
                    "HuggingFace rate limit hit. Free tier allows ~1000 requests/day. "
                    "Wait a moment or set AI_BACKEND=groq to switch back."
                ) from error
            if "gated" in detail.lower() or "license" in detail.lower():
                raise RuntimeError(
                    f"Model {model} is gated. Accept the license at "
                    f"huggingface.co/{model} while logged in, then try again."
                ) from error
            if attempt == 0:
                time.sleep(1.2)
                continue
            raise RuntimeError(f"HuggingFace API error: {detail}") from error

        except Exception as error:
            last_error = error
            if attempt == 0:
                time.sleep(1.2)
                continue
            raise RuntimeError(
                f"Unable to reach HuggingFace API. Check network. Last error: {error}"
            ) from error

    raise RuntimeError(
        f"HuggingFace request failed after retries. Last error: {last_error}"
    ) from last_error
