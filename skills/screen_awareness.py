import os
import sys
import time
import pyautogui
import psutil
import win32gui
import win32process
import win32api
from typing import Dict, List, Optional, Tuple
import subprocess

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import USER_NAME

class ScreenAwareness:
    """System for understanding what's currently happening on screen."""

    def __init__(self):
        self.last_screenshot = None
        self.last_window_info = None

    def get_active_window_info(self) -> Dict:
        """Get information about the currently active window."""
        try:
            hwnd = win32gui.GetForegroundWindow()
            if hwnd:
                title = win32gui.GetWindowText(hwnd)
                class_name = win32gui.GetClassName(hwnd)

                # Get process info
                try:
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    process = psutil.Process(pid)
                    process_name = process.name()
                    process_exe = process.exe()
                except:
                    process_name = "Unknown"
                    process_exe = "Unknown"

                return {
                    'title': title,
                    'class_name': class_name,
                    'process_name': process_name,
                    'process_exe': process_exe,
                    'hwnd': hwnd
                }
        except Exception as e:
            return {'error': str(e)}

        return {'title': 'Unknown', 'process_name': 'Unknown'}

    def get_running_applications(self) -> List[Dict]:
        """Get list of currently running applications."""
        apps = []
        for proc in psutil.process_iter(['pid', 'name', 'exe']):
            try:
                if proc.info['name'] and proc.info['exe']:
                    # Filter for GUI applications (not system processes)
                    if not any(sys_proc in proc.info['name'].lower() for sys_proc in
                             ['system', 'idle', 'svchost', 'csrss', 'smss', 'wininit', 'winlogon']):
                        apps.append({
                            'name': proc.info['name'],
                            'exe': proc.info['exe'],
                            'pid': proc.info['pid']
                        })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        return apps[:20]  # Limit to 20 most recent

    def detect_screen_activity(self) -> Dict:
        """Detect what the user might be doing based on screen content."""
        activity_info = {
            'active_window': self.get_active_window_info(),
            'running_apps': len(self.get_running_applications()),
            'timestamp': time.time()
        }

        window_title = activity_info['active_window'].get('title', '').lower()
        process_name = activity_info['active_window'].get('process_name', '').lower()

        # Infer activity based on window/process
        if 'chrome' in process_name or 'firefox' in process_name or 'edge' in process_name:
            activity_info['activity'] = 'browsing_web'
            if 'youtube' in window_title:
                activity_info['specific'] = 'watching_youtube'
            elif 'gmail' in window_title or 'mail' in window_title:
                activity_info['specific'] = 'checking_email'
            elif 'github' in window_title:
                activity_info['specific'] = 'coding_on_github'
            else:
                activity_info['specific'] = 'general_browsing'

        elif 'code' in process_name or 'vscode' in process_name:
            activity_info['activity'] = 'coding'
            activity_info['specific'] = 'using_vscode'

        elif 'word' in process_name or 'excel' in process_name or 'powerpoint' in process_name:
            activity_info['activity'] = 'office_work'
            if 'word' in process_name:
                activity_info['specific'] = 'writing_document'
            elif 'excel' in process_name:
                activity_info['specific'] = 'working_with_spreadsheet'
            else:
                activity_info['specific'] = 'creating_presentation'

        elif 'spotify' in process_name:
            activity_info['activity'] = 'listening_music'
            activity_info['specific'] = 'using_spotify'

        elif 'discord' in process_name:
            activity_info['activity'] = 'communication'
            activity_info['specific'] = 'chatting_on_discord'

        elif 'game' in window_title or any(game in process_name for game in ['steam', 'epic', 'origin']):
            activity_info['activity'] = 'gaming'
            activity_info['specific'] = 'playing_games'

        elif 'video' in window_title or 'vlc' in process_name or 'media' in window_title:
            activity_info['activity'] = 'watching_media'
            activity_info['specific'] = 'watching_videos'

        else:
            activity_info['activity'] = 'unknown'
            activity_info['specific'] = 'general_computer_use'

        return activity_info

    def get_screen_context(self) -> str:
        """Get a human-readable description of current screen context."""
        activity = self.detect_screen_activity()

        window_title = activity['active_window'].get('title', 'Unknown Window')
        process_name = activity['active_window'].get('process_name', 'Unknown App')

        # Build context description
        context_parts = []

        if activity['activity'] == 'browsing_web':
            if activity.get('specific') == 'watching_youtube':
                context_parts.append(f"You're watching YouTube in {process_name}")
            elif activity.get('specific') == 'checking_email':
                context_parts.append(f"You're checking email in {process_name}")
            elif activity.get('specific') == 'coding_on_github':
                context_parts.append(f"You're browsing GitHub in {process_name}")
            else:
                context_parts.append(f"You're browsing the web in {process_name}")

        elif activity['activity'] == 'coding':
            context_parts.append(f"You're coding in Visual Studio Code")

        elif activity['activity'] == 'office_work':
            if activity.get('specific') == 'writing_document':
                context_parts.append("You're writing a document in Microsoft Word")
            elif activity.get('specific') == 'working_with_spreadsheet':
                context_parts.append("You're working with a spreadsheet in Excel")
            else:
                context_parts.append("You're working with Microsoft Office")

        elif activity['activity'] == 'listening_music':
            context_parts.append("You're listening to music on Spotify")

        elif activity['activity'] == 'communication':
            context_parts.append("You're chatting on Discord")

        elif activity['activity'] == 'gaming':
            context_parts.append("You're playing games")

        elif activity['activity'] == 'watching_media':
            context_parts.append("You're watching videos or media")

        else:
            context_parts.append(f"You're using {process_name}")

        # Add window title if informative
        if window_title and window_title != 'Unknown Window' and len(window_title) < 50:
            context_parts.append(f"Window title: '{window_title}'")

        # Add running apps count
        context_parts.append(f"{activity['running_apps']} applications are currently running")

        return ". ".join(context_parts)

# Global screen awareness instance
screen_awareness = ScreenAwareness()

def get_screen_info() -> str:
    """Get information about what's currently on screen."""
    try:
        context = screen_awareness.get_screen_context()
        return f"Screen context: {context}"
    except Exception as e:
        return f"Unable to detect screen activity: {e}"

def get_active_window() -> str:
    """Get information about the active window."""
    try:
        window_info = screen_awareness.get_active_window_info()
        return f"Active window: {window_info.get('title', 'Unknown')} (Process: {window_info.get('process_name', 'Unknown')})"
    except Exception as e:
        return f"Unable to get window info: {e}"

def list_running_apps() -> str:
    """List currently running applications."""
    try:
        apps = screen_awareness.get_running_applications()
        if not apps:
            return "No applications detected."

        app_list = [f"• {app['name']}" for app in apps[:10]]
        response = "Running applications:\n" + "\n".join(app_list)

        if len(apps) > 10:
            response += f"\n...and {len(apps) - 10} more."

        return response
    except Exception as e:
        return f"Unable to list applications: {e}"

def handle_screen_command(command: str) -> str | None:
    """Handle window/process metadata commands (non-vision fallback)."""
    cmd = command.lower()

    if "active window" in cmd or "current window" in cmd:
        return get_active_window()
    elif "running apps" in cmd or "open programs" in cmd or "list apps" in cmd:
        return list_running_apps()

    return None