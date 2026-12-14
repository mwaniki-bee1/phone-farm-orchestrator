# Phone Farm Orchestrator (n8n + FastAPI + ADB/Appium + scrcpy)

An extensible, API-first mobile device orchestrator and private device farm built to run multi-device short-form video publishing and automated Android app QA across a 5-phone fleet.

## Architecture

~~~mermaid
flowchart LR
    A[Job Trigger / n8n Workflow] --> B[FastAPI Orchestrator]
    B -->|Flow 1: Publishing| C[upload_flow.py: ADB Push + Appium 2]
    B -->|Flow 2: App QA| D[qa_flow.py: APK Install + PID & Screencap]
    C & D --> E[5-Phone Hybrid Fleet & scrcpy Control]
    F[Live Web Dashboard] -->|Polls /devices & /jobs| B
    A -->|Health Check Alert| G[Slack / Telegram Webhook]
~~~

## Key Capabilities
- **Modular Automation Flows (`worker/flows/`):**
  - **Short-Form Publisher (`POST /jobs/publish`):** Pushes `.mp4` assets via ADB, triggers Android's media scanner, and drives `Appium 2 (UiAutomator2)` with automatic ADB staging fallback.
  - **APK Installer & Health Runner (`POST /jobs/qa`):** Installs or upgrades `.apk` builds (`adb install -r -g`), resolves launcher activities via Package Manager, verifies process liveness (`pidof` / `ps -A`), and captures PNG verification screenshots.
- **Hybrid 5-Phone Fleet:** Combines physical USB/Wi-Fi Android devices with simulated fleet nodes for low-overhead local development and testing.
- **Live Fleet Dashboard & `scrcpy` Control:** Real-time web UI at `http://127.0.0.1:8000/` displaying online telemetry, battery levels, disconnect alerts, one-click `scrcpy` mirroring, and job logs.
- **Portable n8n Blueprints:** Includes exportable workflow JSONs (`n8n-workflows/`) for scheduling and offline device alerting.

## Quick Start

1. **Set up the Python environment:**
   ~~~bash
   python -m venv venv
   source venv/bin/activate  # Windows: .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ~~~
2. **Connect an Android device** over USB or Wi-Fi with USB Debugging enabled (`adb devices`).
3. **Start the FastAPI worker & dashboard:**
   ~~~bash
   uvicorn worker.main:app --reload
   ~~~
   Open `http://127.0.0.1:8000/` for the control dashboard or `http://127.0.0.1:8000/docs` for interactive Swagger API docs.
