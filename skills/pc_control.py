import subprocess
import os
import sys
import webbrowser
import pyautogui
import time
import re
import requests

pyautogui.FAILSAFE = True

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import USER_NAME

# Enhanced app mappings
APP_MAP = {
    # Development
    "vs code": "code",
    "vscode": "code",
    "visual studio code": "code",
    "pycharm": "pycharm",
    "sublime": "sublime_text",
    "atom": "atom",
    "notepad++": "notepad++",

    # Browsers
    "chrome": "chrome",
    "google chrome": "chrome",
    "firefox": "firefox",
    "edge": "msedge",
    "opera": "opera",
    "safari": "safari",

    # Communication
    "discord": "discord",
    "slack": "slack",
    "teams": "teams",
    "zoom": "zoom",
    "skype": "skype",
    "whatsapp": "whatsapp",

    # Media
    "spotify": "spotify",
    "vlc": "vlc",
    "itunes": "itunes",
    "netflix": "netflix",
    "prime video": "primevideo",

    # Office
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
    "outlook": "outlook",

    # System
    "calculator": "calc",
    "notepad": "notepad",
    "paint": "mspaint",
    "snipping tool": "snippingtool",
    "task manager": "taskmgr",
    "file explorer": "explorer",
    "command prompt": "cmd",
    "powershell": "powershell",
    "settings": "ms-settings:",
    "control panel": "control",

    # Games (common ones)
    "steam": "steam",
    "epic games": "epicgameslauncher",
    "origin": "origin",
    "uplay": "uplay",
    "battle.net": "battle.net",
}

SITE_MAP = {
    "google": "https://google.com",
    "youtube": "https://youtube.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "linkedin": "https://linkedin.com",
    "facebook": "https://facebook.com",
    "twitter": "https://twitter.com",
    "instagram": "https://instagram.com",
    "reddit": "https://reddit.com",
    "chatgpt": "https://chat.openai.com",
    "stackoverflow": "https://stackoverflow.com",
    "amazon": "amazon.com",
    "netflix": "https://netflix.com",
    "twitch": "https://twitch.tv",
    "discord": "https://discord.com",
    "spotify web": "https://open.spotify.com",
    "drive": "https://drive.google.com",
    "docs": "https://docs.google.com",
    "sheets": "https://sheets.google.com",
    "calendar": "https://calendar.google.com",
}


def open_app(command: str) -> str:
    """Open an application by voice command with enhanced matching."""
    cmd = command.lower()

    # Check for exact matches first
    for app_name, exe in APP_MAP.items():
        if app_name in cmd:
            try:
                if exe == "spotify":
                    subprocess.Popen("start spotify:", shell=True)
                elif exe.startswith("ms-settings:") or exe == "control":
                    subprocess.Popen(exe, shell=True)
                else:
                    subprocess.Popen(exe, shell=True)
                return f"Opening {app_name}."
            except Exception as e:
                return f"Failed to open {app_name}: {e}"

    # Try to find partial matches
    for app_name, exe in APP_MAP.items():
        if any(word in cmd for word in app_name.split()):
            try:
                if exe == "spotify":
                    subprocess.Popen("start spotify:", shell=True)
                else:
                    subprocess.Popen(exe, shell=True)
                return f"Opening {app_name}."
            except Exception:
                continue

    return f"Application not found. Available: {', '.join(list(APP_MAP.keys())[:10])}..."


def open_website(command: str) -> str:
    """Open a website by voice command with URL support."""
    cmd = command.lower()

    # Check for direct site names
    for site_name, url in SITE_MAP.items():
        if site_name in cmd:
            try:
                webbrowser.open(url)
                return f"Opening {site_name}."
            except Exception as e:
                return f"Failed to open {site_name}: {e}"

    # Check for URLs in the command
    url_pattern = r'https?://[^\s]+'
    urls = re.findall(url_pattern, cmd)
    if urls:
        try:
            webbrowser.open(urls[0])
            return f"Opening {urls[0]}."
        except Exception as e:
            return f"Failed to open URL: {e}"

    # Handle 'open X.com' style
    if "open " in cmd:
        parts = cmd.split("open ")
        if len(parts) > 1:
            site = parts[1].strip()
            if "." not in site:
                site = f"https://www.{site}.com"
            elif not site.startswith("http"):
                site = f"https://{site}"
            try:
                webbrowser.open(site)
                return f"Opening {site}."
            except Exception as e:
                return f"Failed to open {site}: {e}"

    return f"Website not recognized. Available: {', '.join(list(SITE_MAP.keys())[:8])}..."


def search_and_open_youtube(command: str) -> str:
    """Search YouTube and open the best matching video."""
    cmd = command.lower()

    video_title = cmd
    for token in ["play", "youtube", "video", "on youtube", "search"]:
        video_title = video_title.replace(token, "")
    video_title = video_title.strip()

    if not video_title:
        return "Please specify what video to play."

    query = "+".join(video_title.split())
    search_url = f"https://www.youtube.com/results?search_query={query}"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }

    try:
        resp = requests.get(search_url, headers=headers, timeout=8)
        resp.raise_for_status()
        matches = re.findall(r"watch\?v=([A-Za-z0-9_-]{11})", resp.text)
        if matches:
            video_id = matches[0]
            video_url = f"https://www.youtube.com/watch?v={video_id}"
            webbrowser.open(video_url)
            return f"Playing YouTube video for: {video_title.strip()}"
    except Exception:
        pass

    try:
        webbrowser.open(search_url)
        return f"Could not locate the exact video. Searching YouTube for: {video_title.strip()}"
    except Exception as e:
        return f"Failed to open YouTube: {e}"


def execute_system_command(command: str) -> str:
    """Execute system-level commands safely."""
    cmd = command.lower()

    # Volume controls
    if "volume up" in cmd or "increase volume" in cmd:
        for _ in range(5):
            pyautogui.press("volumeup")
        return "Volume increased."
    elif "volume down" in cmd or "decrease volume" in cmd:
        pyautogui.press("volumedown")
        return "Volume decreased."
    elif "mute" in cmd or "unmute" in cmd:
        pyautogui.press("volumemute")
        return "Volume toggled."

    # Screenshot
    elif "screenshot" in cmd or "take screenshot" in cmd:
        return take_screenshot()

    # System actions
    elif "lock computer" in cmd or "lock screen" in cmd:
        try:
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], shell=True)
            return "Computer locked."
        except Exception as e:
            return f"Failed to lock computer: {e}"

    elif "shutdown" in cmd:
        return "Use 'shutdown computer' for safety."
    elif "shutdown computer" in cmd:
        try:
            subprocess.run(["shutdown", "/s", "/t", "30"], shell=True)
            return "Computer will shutdown in 30 seconds."
        except Exception as e:
            return f"Failed to shutdown: {e}"

    elif "restart" in cmd or "reboot" in cmd:
        try:
            subprocess.run(["shutdown", "/r", "/t", "30"], shell=True)
            return "Computer will restart in 30 seconds."
        except Exception as e:
            return f"Failed to restart: {e}"

    return None


def take_screenshot() -> str:
    """Take a screenshot and save to Desktop."""
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    filename = os.path.join(desktop, f"toji_screenshot_{int(time.time())}.png")
    try:
        img = pyautogui.screenshot()
        img.save(filename)
        return f"Screenshot saved to Desktop."
    except Exception as e:
        return f"Screenshot failed. {e}"


def get_volume_control(command: str) -> str:
    """Control system volume."""
    if "mute" in command:
        pyautogui.press("volumemute")
        return "Muted."
    elif "volume up" in command:
        for _ in range(5):
            pyautogui.press("volumeup")
        return "Volume up."
    elif "volume down" in command:
        for _ in range(5):
            pyautogui.press("volumedown")
        return "Volume down."
    return None


def handle_pc_command(command: str) -> str | None:
    """Route a voice command to the right PC action with enhanced capabilities."""
    cmd = command.lower()

    # YouTube specific commands
    if "youtube" in cmd and ("play" in cmd or "search" in cmd):
        return search_and_open_youtube(cmd)

    # System commands
    system_result = execute_system_command(cmd)
    if system_result:
        return system_result

    # Application and website opening
    if any(word in cmd for word in ["open", "launch", "start", "run"]):
        if any(site in cmd for site in SITE_MAP.keys()) or "http" in cmd or "." in cmd:
            return open_website(cmd)
        else:
            return open_app(cmd)

    return None
