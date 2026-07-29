import psutil
import platform


def get_system_status() -> str:
    """Return a Toji-style system status report."""
    cpu     = psutil.cpu_percent(interval=1)
    ram     = psutil.virtual_memory()
    disk    = psutil.disk_usage("/")
    battery = psutil.sensors_battery()

    lines = []
    lines.append(f"CPU at {cpu}%.")
    lines.append(f"RAM: {ram.percent}% used ({_gb(ram.used)} of {_gb(ram.total)}).")
    lines.append(f"Disk: {disk.percent}% used ({_gb(disk.free)} free).")

    if battery:
        status = "charging" if battery.power_plugged else "on battery"
        lines.append(f"Battery: {round(battery.percent)}%, {status}.")

    lines.append(f"OS: {platform.system()} {platform.release()}.")
    return " ".join(lines)


def get_top_processes(n=5) -> str:
    """Return top CPU-consuming processes."""
    procs = sorted(
        psutil.process_iter(["name", "cpu_percent", "memory_percent"]),
        key=lambda p: p.info["cpu_percent"] or 0,
        reverse=True
    )[:n]
    result = "Top processes: "
    items = []
    for p in procs:
        items.append(f"{p.info['name']} ({p.info['cpu_percent']}% CPU)")
    return result + ", ".join(items) + "."


def _gb(bytes_val: int) -> str:
    return f"{bytes_val / (1024**3):.1f}GB"
