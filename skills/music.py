import os
import sys
import subprocess

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from skills.pc_control import open_app


def handle_music_command(command: str) -> str | None:
    """Handle Spotify app-launch commands without API integration."""
    cmd = command.lower()
    if "spotify" in cmd:
        return open_app(command)
    return None
