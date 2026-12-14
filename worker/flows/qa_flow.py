import os
import subprocess
import time
from typing import Dict, Optional


def _run_adb(args: list[str], timeout: int = 30) -> tuple[int, str, str]:
    """Run an ADB command and return (returncode, stdout, stderr)."""
    try:
        res = subprocess.run(
            ["adb"] + args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        return 1, "", str(exc)


def _launch_package(serial: str, package_name: str) -> tuple[bool, str]:
    """Resolve the main launcher activity and start it via am start (with monkey fallback)."""
    _, res_out, _ = _run_adb(
        ["-s", serial, "shell", "cmd", "package", "resolve-activity", "--brief", package_name]
    )
    lines = [line.strip() for line in res_out.splitlines() if "/" in line]

    if lines:
        component = lines[-1]
        _, start_out, start_err = _run_adb(["-s", serial, "shell", "am", "start", "-W", "-n", component])
        combined = f"{start_out} {start_err}".strip()
        if "Error" not in combined and "Exception" not in combined:
            return True, f"Launched {component}"

    # Fallback to monkey if resolve-activity didn't return a component
    _, m_out, m_err = _run_adb(
        ["-s", serial, "shell", "monkey", "-p", package_name, "-c", "android.intent.category.LAUNCHER", "1"]
    )
    if "Events injected: 1" in m_out:
        return True, "Launched via monkey"

    reason = (m_err or m_out or "Activity launch blocked by device").splitlines()[-1]
    return False, reason


def _find_pid(serial: str, package_name: str) -> Optional[str]:
    """Check pidof first, then fall back to scanning ps -A for multi-process apps."""
    _, pid_out, _ = _run_adb(["-s", serial, "shell", "pidof", package_name])
    if pid_out.strip():
        return pid_out.strip().split()[0]

    _, ps_out, _ = _run_adb(["-s", serial, "shell", "ps", "-A"])
    for line in ps_out.splitlines():
        if package_name in line:
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                return parts[1]
    return None


def execute_qa_job(
    serial: str,
    package_name: str,
    apk_path: Optional[str] = None,
    job_id: str = "qa",
) -> Dict:
    """Install/update an optional APK, launch the app, verify its PID, and capture a screenshot."""
    if serial.startswith("sim-"):
        return {
            "mode": "simulated_qa",
            "package_name": package_name,
            "alive": True,
            "detail": f"Simulated APK/health check passed for {package_name} (PID 4812, 0 crashes).",
        }

    # 1. Optional APK installation
    cleaned_apk = (apk_path or "").strip()
    if cleaned_apk:
        if not os.path.isfile(cleaned_apk):
            raise FileNotFoundError(f"APK file not found: {cleaned_apk}")

        _, out, err = _run_adb(["-s", serial, "install", "-r", "-g", cleaned_apk], timeout=90)
        combined = f"{out} {err}"
        if "Success" not in combined:
            raise RuntimeError(f"APK install failed: {combined.strip()}")
        install_step = f"Installed {os.path.basename(cleaned_apk)}"
    else:
        install_step = "Tested pre-installed app"

    # 2. Verify package is installed on device
    _, pm_out, _ = _run_adb(["-s", serial, "shell", "pm", "path", package_name])
    if not pm_out.startswith("package:"):
        return {
            "mode": "adb_qa_runner",
            "package_name": package_name,
            "alive": False,
            "pid": None,
            "detail": f"{package_name} is not installed on this device.",
        }

    # 3. Launch target app
    launched, launch_note = _launch_package(serial, package_name)
    time.sleep(2.5)

    # 4. Verify process is alive
    pid = _find_pid(serial, package_name)
    is_alive = bool(pid)

    # 5. Capture verification screenshot
    os.makedirs("screenshots", exist_ok=True)
    screenshot_path = os.path.join("screenshots", f"qa_{job_id}.png")
    shot = subprocess.run(
        ["adb", "-s", serial, "exec-out", "screencap", "-p"],
        capture_output=True,
        timeout=15,
        check=False,
    )
    if shot.returncode == 0 and shot.stdout:
        with open(screenshot_path, "wb") as f:
            f.write(shot.stdout)
    else:
        screenshot_path = "unavailable"

    if is_alive:
        status_label = f"HEALTHY (PID {pid})"
    elif not launched:
        status_label = f"LAUNCH BLOCKED ({launch_note})"
    else:
        status_label = "CRASHED AFTER LAUNCH"

    return {
        "mode": "adb_qa_runner",
        "package_name": package_name,
        "alive": is_alive,
        "pid": pid,
        "screenshot": screenshot_path,
        "detail": f"{package_name}: {status_label} | {install_step} | Screenshot: {screenshot_path}",
    }
