import asyncio
import html
import os
import re
import tempfile
import threading
import traceback

import pygame
import speech_recognition as sr

try:
    from edge_tts import Communicate
    EDGE_TTS_AVAILABLE = True
except ImportError:
    Communicate = None
    EDGE_TTS_AVAILABLE = False
    print("[Voice Warning] edge_tts package not installed; using fallback TTS.")

from config.settings import TTS_VOICE, TTS_RATE, TTS_PITCH, TTS_VOLUME, TTS_PAUSE_MS

# =========================================
# MICROPHONE CONFIG
# =========================================

MIC_INDEX = 1  # Your working microphone

recognizer = sr.Recognizer()
recognizer.energy_threshold = 280
recognizer.dynamic_energy_threshold = True
recognizer.pause_threshold = 0.6
recognizer.non_speaking_duration = 0.35

# =========================================
# AUDIO STATE
# =========================================

_audio_lock = threading.RLock()
_current_audio_path: str | None = None

# =========================================
# AUDIO INIT
# =========================================

def _init_audio() -> None:
    try:
        pygame.mixer.init()
        pygame.mixer.music.set_volume(1.0)
    except Exception as e:
        print(f"[TTS Audio Init Error] {e}")


def stop_speaking() -> None:
    """Stop current playback and clean up temporary audio."""
    global _current_audio_path
    with _audio_lock:
        try:
            if pygame.mixer.get_init() and pygame.mixer.music.get_busy():
                pygame.mixer.music.stop()
        except Exception as e:
            print(f"[TTS Stop Error] {e}")

        if _current_audio_path:
            try:
                os.remove(_current_audio_path)
            except OSError:
                pass
            _current_audio_path = None


def is_speaking() -> bool:
    """Return True if speech playback is active."""
    try:
        return pygame.mixer.get_init() and pygame.mixer.music.get_busy()
    except Exception:
        return False


def _normalize_text(text: str) -> str:
    text = re.sub(r"[\s\u00A0]+", " ", text.strip())
    text = re.sub(r"([.?!])\s+", rf"\1<break time=\"{TTS_PAUSE_MS}\"/> ", text)
    return html.escape(text)


def _build_ssml(text: str) -> str:
    return (
        f"<speak>"
        f"<voice name=\"{TTS_VOICE}\">"
        f"<prosody rate=\"{TTS_RATE}\" pitch=\"{TTS_PITCH}\" volume=\"{TTS_VOLUME}\">"
        f"{_normalize_text(text)}"
        f"</prosody>"
        f"</voice>"
        f"</speak>"
    )


def _generate_edge_audio(text: str) -> str:
    if not text:
        raise ValueError("No text provided for speech generation.")

    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
        output_path = tmp.name

    try:
        communicator = Communicate(
            _build_ssml(text),
            voice=TTS_VOICE,
            rate=TTS_RATE,
            pitch=TTS_PITCH,
            volume=TTS_VOLUME
        )
        communicator.save_sync(output_path)
        return output_path
    except Exception as e:
        try:
            os.remove(output_path)
        except OSError:
            pass
        raise RuntimeError(f"EdgeTTS generation failed: {e}") from e


def _play_audio_file(path: str) -> None:
    global _current_audio_path
    with _audio_lock:
        stop_speaking()

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
                pygame.mixer.music.set_volume(1.0)

            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            _current_audio_path = path

            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(30)
        except Exception as e:
            print(f"[TTS Play Error] {e}")
            raise
        finally:
            if _current_audio_path == path:
                _current_audio_path = None
                try:
                    os.remove(path)
                except OSError:
                    pass


def _edge_tts_speak(text: str) -> None:
    audio_path = _generate_edge_audio(text)
    try:
        _play_audio_file(audio_path)
    finally:
        if os.path.exists(audio_path):
            try:
                os.remove(audio_path)
            except OSError:
                pass


def _fallback_speak(text: str) -> None:
    try:
        import pyttsx3
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
    except Exception as fallback_error:
        print(f"[Voice Error] Fallback TTS failed: {fallback_error}")
        print(traceback.format_exc())


def speak(text: str) -> None:
    """Speak text with Edge TTS first, fallback to local synthesis if needed."""
    if not text:
        return

    print(f"[Toji] {text}")
    stop_speaking()
    try:
        if EDGE_TTS_AVAILABLE:
            _edge_tts_speak(text)
            return

        _fallback_speak(text)
    except Exception as e:
        print(f"[Voice Error] speak() failed: {e}")
        if EDGE_TTS_AVAILABLE:
            print("[Voice] Falling back to local TTS after EdgeTTS failure.")
            _fallback_speak(text)


async def speak_async(text: str) -> None:
    """Async wrapper for speech playback in async contexts."""
    await asyncio.to_thread(speak, text)


# =========================================
# MAIN LISTEN FUNCTION
# =========================================

def listen(timeout=5, phrase_limit=8) -> str | None:
    """Listen from microphone and return recognized text."""
    try:
        with sr.Microphone(device_index=MIC_INDEX) as source:
            print("[Toji] Listening...")
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(
                source,
                timeout=timeout,
                phrase_time_limit=phrase_limit
            )

        text = recognizer.recognize_google(audio)
        print(f"[Heard] {text}")
        return text.lower()

    except sr.WaitTimeoutError:
        return None
    except sr.UnknownValueError:
        return None
    except Exception as e:
        print(f"[Listen Error] {e}")
        return None


_init_audio()
