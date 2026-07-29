import sys
import os
import threading

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer

from hud.overlay import TojiHUD, set_status, set_text
from core import main as toji_main
from config.settings import ASSISTANT_NAME


def start_toji_thread(hud: TojiHUD):
    """Hook Toji's status callbacks into the HUD then run the main loop."""
    toji_main.hud_status_callback = lambda s: hud.status_signal.emit(s)
    toji_main.hud_text_callback   = lambda t: hud.text_signal.emit(t)
    toji_main.hud_text_command_callback = lambda t: process_text_command_from_hud(t, hud)
    # Set the HUD's text command callback
    hud.set_text_command_callback(lambda t: process_text_command_from_hud(t, hud))
    toji_main.run()


def process_text_command_from_hud(text: str, hud: TojiHUD):
    """Process a text command from the HUD in the main thread."""
    # Import here to avoid circular imports
    from core.main import route_command, speak, set_status
    
    set_status("THINKING")
    hud.status_signal.emit("THINKING")
    response = route_command(text)
    set_status("SPEAKING") 
    hud.status_signal.emit("SPEAKING")
    speak(response)
    set_status("READY")
    hud.status_signal.emit("READY")


if __name__ == "__main__":
    print(f"""
╔══════════════════════════════════════╗
║         TOJI  SYSTEM  BOOT           ║
║      Personal AI — v1.0              ║
╚══════════════════════════════════════╝
    """)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    from hud.overlay import launch_hud
    hud = launch_hud()
    # Set callbacks
    hud.set_text_command_callback(lambda t: process_text_command_from_hud(t, hud))

    # Start Toji in a background thread
    t = threading.Thread(target=start_toji_thread, args=(hud,), daemon=True)
    t.start()

    sys.exit(app.exec_())
