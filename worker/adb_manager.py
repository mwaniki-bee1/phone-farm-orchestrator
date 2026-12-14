import os
import subprocess
from datetime import datetime, timezone
from typing import List, Dict

FLEET_SIZE = 5

PLATFORM_PACKAGES = {
    "tiktok": ["com.zhiliaoapp.musically", "com.ss.android.ugc.trill"],
    "instagram": ["com.instagram.android"],
    "youtube": ["com.google.android.youtube"],
}


def _run_adb(args: List[str], timeout: int = 15) -> str:
    """Run an ADB command safely with a timeout."""
    try:
        result = subprocess.run(
            ["adb"] + args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return result.stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


def get_battery_level(serial: str) -> int | None:
    """Fetch battery percentage from a real Android device."""
    output = _run_adb(["-s", serial, "shell", "dumpsys", "battery"])
    for line in output.splitlines():
        if "level:" in line:
            try:
                return int(line.split(":")[1].strip())
            except ValueError:
                return None
    return None


def get_real_devices() -> List[Dict]:
    """Query ADB for physically or wirelessly connected Android devices."""
    output = _run_adb(["devices", "-l"])
    devices = []

    for line in output.splitlines()[1:]:
        if not line.strip():
            continue
        parts = line.split()
        serial = parts[0]
        state = parts[1] if len(parts) > 1 else "unknown"

        model = "Android Device"
        for part in parts[2:]:
            if part.startswith("model:"):
                model = part.split(":", 1)[1].replace("_", " ")

        is_online = state == "device"
        devices.append(
            {
                "serial": serial,
                "name": f"Phone-{len(devices) + 1} ({model})",
                "type": "physical",
                "status": "online" if is_online else state,
                "battery": get_battery_level(serial) if is_online else None,
                "last_seen": datetime.now(timezone.utc).isoformat(),
            }
        )

    return devices


def get_fleet_status() -> List[Dict]:
    """Return real devices + simulated devices to form a 5-phone farm."""
    fleet = get_real_devices()

    while len(fleet) < FLEET_SIZE:
        idx = len(fleet) + 1
        fleet.append(
            {
                "serial": f"sim-device-0{idx}",
                "name": f"Phone-{idx} (Simulated Pixel)",
                "type": "simulated",
                "status": "online",
                "battery": 85 + (idx * 2),
                "last_seen": datetime.now(timezone.utc).isoformat(),
            }
        )

    return fleet


def launch_scrcpy(serial: str) -> bool:
    """Open a live scrcpy mirror window for a physical device."""
    try:
        subprocess.Popen(
            ["scrcpy", "-s", serial, "--window-title", f"Farm Control - {serial}"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except FileNotFoundError:
        return False


def push_video_to_device(serial: str, local_path: str) -> str:
    """Push a local video file to the phone's Camera roll and trigger media scan."""
    if not os.path.isfile(local_path):
        raise FileNotFoundError(f"Local video not found: {local_path}")

    filename = os.path.basename(local_path)
    remote_path = f"/sdcard/DCIM/Camera/{filename}"

    push_out = _run_adb(["-s", serial, "push", local_path, remote_path], timeout=60)
    if "error" in push_out.lower():
        raise RuntimeError(f"ADB push failed: {push_out}")

    _run_adb(
        [
            "-s",
            serial,
            "shell",
            "am",
            "broadcast",
            "-a",
            "android.intent.action.MEDIA_SCANNER_SCAN_FILE",
            "-d",
            f"file://{remote_path}",
        ]
    )
    return remote_path


def open_app(serial: str, platform: str) -> bool:
    """Try launching the target social app across known regional package IDs."""
    packages = PLATFORM_PACKAGES.get(platform.lower(), [])
    for package in packages:
        out = _run_adb(
            ["-s", serial, "shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"]
        )
        if "Events injected: 1" in out:
            return True
    return False
