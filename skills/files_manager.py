import os
import shutil
import subprocess
from pathlib import Path


DESKTOP  = Path.home() / "Desktop"
DOWNLOADS = Path.home() / "Downloads"
DOCUMENTS = Path.home() / "Documents"

LOCATION_MAP = {
    "desktop":   DESKTOP,
    "downloads": DOWNLOADS,
    "documents": DOCUMENTS,
    "home":      Path.home(),
}


def create_folder(command: str) -> str:
    """Create a folder. 'create folder ProjectX on Desktop'"""
    cmd = command.lower()
    location = DESKTOP  # default
    for key, path in LOCATION_MAP.items():
        if key in cmd:
            location = path
            break

    # Extract folder name — between 'folder' and 'on'
    try:
        parts = cmd.split("folder ")[1]
        name  = parts.split(" on ")[0].strip().replace(" ", "_").title()
        target = location / name
        target.mkdir(parents=True, exist_ok=True)
        return f"Folder '{name}' created on {location.name}."
    except Exception as e:
        return f"Couldn't create folder. {e}"


def find_files(command: str) -> str:
    """Find files by extension. 'find all PDFs in Downloads'"""
    cmd = command.lower()
    ext_map = {
        "pdf": ".pdf", "image": ".png", "images": ".jpg",
        "video": ".mp4", "audio": ".mp3", "word": ".docx",
        "excel": ".xlsx", "text": ".txt", "python": ".py",
    }
    ext = None
    for key, val in ext_map.items():
        if key in cmd:
            ext = val
            break

    location = DOWNLOADS
    for key, path in LOCATION_MAP.items():
        if key in cmd:
            location = path
            break

    if not ext:
        return "Specify a file type — PDF, image, video, etc."

    try:
        files = list(location.glob(f"*{ext}"))
        if not files:
            return f"No {ext} files found in {location.name}."
        names = [f.name for f in files[:5]]
        extra = f" and {len(files)-5} more." if len(files) > 5 else "."
        return f"Found {len(files)} {ext} files: {', '.join(names)}{extra}"
    except Exception as e:
        return f"Search failed. {e}"


def open_folder(command: str) -> str:
    """Open a folder in File Explorer."""
    cmd = command.lower()
    for key, path in LOCATION_MAP.items():
        if key in cmd:
            subprocess.Popen(f'explorer "{path}"', shell=True)
            return f"Opening {key}."
    return None


def handle_file_command(command: str) -> str | None:
    cmd = command.lower()
    if "create folder" in cmd or "make folder" in cmd:
        return create_folder(cmd)
    if "find" in cmd and any(x in cmd for x in ["pdf","image","video","audio","file","python"]):
        return find_files(cmd)
    if "open" in cmd and any(x in cmd for x in LOCATION_MAP):
        result = open_folder(cmd)
        if result:
            return result
    return None
