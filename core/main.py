import os
import sys
import time
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.voice       import speak, listen
from core.personality import chat
from core.memory      import save_memory, recall
from config.settings  import ASSISTANT_NAME, USER_NAME

from skills.pc_control    import handle_pc_command
from skills.music         import handle_music_command
from skills.system_monitor import get_system_status, get_top_processes
from skills.files_manager  import handle_file_command
from skills.pdf_query     import handle_pdf_command
from skills.screen_awareness import handle_screen_command
from skills.vision        import handle_vision_command

# HUD event hook (set by overlay if running)
hud_status_callback = None
hud_text_callback   = None
hud_text_command_callback = None


def set_status(status: str):
    print(f"[{ASSISTANT_NAME}] Status: {status}")
    if hud_status_callback:
        hud_status_callback(status)


def set_hud_text(text: str):
    if hud_text_callback:
        hud_text_callback(text)


def process_text_command(text: str):
    """Process a text command from the HUD input."""
    if hud_text_command_callback:
        hud_text_command_callback(text)
    else:
        # Fallback: process directly
        set_status("THINKING")
        response = route_command(text)
        set_status("SPEAKING")
        speak(response)
        set_status("READY")


def morning_brief():
    """Toji's startup brief."""
    speak(f"Online. {USER_NAME}.")
    time.sleep(0.4)

    speak("Online.")


def route_command(command: str) -> str:
    """Route a voice command to the right skill or AI."""
    cmd = command.lower()

    # Quick local replies
    if any(x in cmd for x in ["can you hear me", "hear me", "are you there", "are you listening"]):
        return "Yes. I hear you clearly."
    if any(x in cmd for x in ["hello", "hi", "hey", "good morning", "good afternoon", "good evening"]):
        return "Online."
    if any(x in cmd for x in ["thank you", "thanks"]):
        return "Acknowledged."

    # System status
    if any(x in cmd for x in ["system status", "system check", "how's the system", "cpu", "ram usage"]):
        return get_system_status()

    if "top processes" in cmd or "what's running" in cmd:
        return get_top_processes()

    # Music
    music_result = handle_music_command(cmd)
    if music_result:
        return music_result

    # PC Control
    pc_result = handle_pc_command(cmd)
    if pc_result:
        return pc_result

    # File management
    file_result = handle_file_command(cmd)
    if file_result:
        return file_result

    # PDF querying and overlay control
    if any(x in cmd for x in ["close overlay", "hide overlay", "close document", "hide document", "close pdf"]):
        from hud.overlay import hide_document_overlay
        hide_document_overlay()
        return "Document overlay closed."

    pdf_result = handle_pdf_command(cmd)
    if pdf_result:
        if isinstance(pdf_result, dict):
            from hud.overlay import hide_document_overlay, show_document_overlay, show_pdf_file_list, open_pdf_upload_dialog

            if pdf_result.get("pdf_list"):
                show_pdf_file_list(pdf_result["pdf_list"])
            elif pdf_result.get("upload_prompt"):
                open_pdf_upload_dialog()
            elif pdf_result.get("overlay"):
                overlay = pdf_result["overlay"]
                show_document_overlay(overlay["title"], overlay["lines"], overlay.get("path", ""))
            else:
                hide_document_overlay()
            return pdf_result.get("speech", "")
        return pdf_result

    # Vision — real screen understanding via LLM
    vision_result = handle_vision_command(cmd)
    if vision_result:
        set_status("ANALYZING")
        return vision_result

    # Screen awareness (window/process metadata fallback)
    screen_result = handle_screen_command(cmd)
    if screen_result:
        set_status("ANALYZING")
        return screen_result

    # Reset conversation
    if any(x in cmd for x in ["reset", "clear memory", "forget everything"]):
        from core.personality import reset_conversation
        reset_conversation()
        return "Memory cleared."

    # Goodbye
    if any(x in cmd for x in ["shutdown", "goodbye", "go offline", "sleep"]):
        speak("Understood. Going dark.")
        sys.exit(0)

    # Recall relevant memory
    past = recall(command, n_results=2)
    full_input = command
    if past:
        full_input = f"[Context from past conversations:\n{past}]\n\nUser: {command}"

    # Fall through to AI
    response = chat(full_input)
    save_memory(command, response)
    return response


def run():
    """Main loop."""
    morning_brief()
    set_status("READY")

    print(f"\n[{ASSISTANT_NAME}] Listening continuously...\n")

    while True:
        try:
            set_status("LISTENING")
            command = listen(timeout=8, phrase_limit=12)

            if command:
                set_status("THINKING")
                set_hud_text(command)
                response = route_command(command)
                set_status("SPEAKING")
                speak(response)
                set_status("READY")
            else:
                set_status("READY")
                continue

        except KeyboardInterrupt:
            speak("Going dark.")
            break
        except Exception as e:
            print(f"[Error] {e}")
            time.sleep(1)


if __name__ == "__main__":
    run()
