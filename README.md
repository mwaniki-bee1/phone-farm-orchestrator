# Phone Farm Orchestrator (n8n + FastAPI + ADB/Appium + scrcpy)

An API-first, multi-device mobile automation system built to schedule, publish, and monitor short-form video across a 5-phone fleet while prioritizing official platform APIs over UI automation.

## Architecture

~~~mermaid
flowchart LR
    A[Video Library / Sheet] --> B[n8n Orchestrator]
    B -->|API Supported| C[Official APIs: YouTube / Meta / TikTok]
    B -->|UI-Only Features| D[FastAPI Worker Service]
    D --> E[ADB File Push & Media Scan]
    D --> F[Appium 2 UiAutomator2]
    E & F --> G[5-Phone Fleet & scrcpy Control]
    H[Web Monitoring Dashboard] -->|Polls /devices & /jobs| D
    B -->|Health Check Alert| I[Slack / Telegram Webhook]
~~~

## Key Features
- **API-First Routing:** Uses official platform APIs whenever supported and falls back to device automation only for native-only actions.
- **Hybrid 5-Phone Fleet:** Connects physical Android devices via ADB + `scrcpy` alongside simulated fleet nodes for low-overhead local testing.
- **Automated Media Transfer:** Pushes `.mp4` assets via `adb push` and broadcasts `MEDIA_SCANNER_SCAN_FILE` so videos appear immediately in mobile app pickers.
- **Appium 2 + ADB Fallback:** Executes `UiAutomator2` sessions when Appium Server is active, with automatic ADB app-launch staging fallback.
- **Live Fleet Dashboard & Alerting:** Real-time web UI showing device online status, battery health, one-click `scrcpy` screen mirroring, and disconnect alerts.

## Quick Start

1. **Install dependencies:**
   ~~~bash
   python -m venv venv
   source venv/bin/activate  # Windows: .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ~~~
2. **Connect an Android device** with USB Debugging enabled (`adb devices`).
3. **Start the FastAPI worker & dashboard:**
   ~~~bash
   uvicorn worker.main:app --reload
   ~~~
   Open `http://127.0.0.1:8000/` for the dashboard or `http://127.0.0.1:8000/docs` for Swagger API docs.
4. **Import n8n workflows:**
   Import `n8n-workflows/publish_pipeline.json` and `n8n-workflows/device_health_alert.json` into any local or cloud n8n instance.
