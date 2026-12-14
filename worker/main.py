import os
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from worker.adb_manager import get_fleet_status, launch_scrcpy
from worker.flows.upload_flow import execute_publish_job
from worker.flows.qa_flow import execute_qa_job

app = FastAPI(title="Phone Farm Orchestrator API", version="0.4.0")

JOB_HISTORY: List[Dict] = []
DASHBOARD_PATH = os.path.join("dashboard", "index.html")


class PublishRequest(BaseModel):
    serial: str = Field(..., example="1100337412000571")
    video_path: str = Field(..., example="C:\\Users\\Administrator\\Videos\\sample.mp4")
    caption: str = Field(..., example="New short-form drop! #automation")
    platform: str = Field(default="tiktok", example="tiktok")


class QARequest(BaseModel):
    serial: str = Field(..., example="1100337412000571")
    package_name: str = Field(..., example="com.android.chrome")
    apk_path: Optional[str] = Field(default="", example="")


@app.get("/", include_in_schema=False)
def serve_dashboard():
    return FileResponse(DASHBOARD_PATH)


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/devices")
def list_devices():
    fleet = get_fleet_status()
    online_count = sum(1 for d in fleet if d["status"] == "online")
    return {
        "total_devices": len(fleet),
        "online_devices": online_count,
        "devices": fleet,
    }


@app.post("/devices/{serial}/mirror")
def mirror_device(serial: str):
    if serial.startswith("sim-"):
        return {"status": "skipped", "message": f"{serial} is a simulated device."}

    started = launch_scrcpy(serial)
    if not started:
        raise HTTPException(status_code=500, detail="scrcpy not found in PATH.")
    return {"status": "launched", "serial": serial}


@app.post("/jobs/publish")
def create_publish_job(req: PublishRequest):
    job_id = str(uuid.uuid4())[:8]
    job_record = {
        "job_id": job_id,
        "job_type": "publish",
        "serial": req.serial,
        "platform": req.platform,
        "caption": req.caption,
        "status": "running",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "result": None,
    }
    JOB_HISTORY.insert(0, job_record)

    try:
        result = execute_publish_job(
            serial=req.serial,
            video_path=req.video_path,
            caption=req.caption,
            platform=req.platform,
        )
        job_record["status"] = "completed"
        job_record["result"] = result
        return job_record
    except Exception as exc:
        job_record["status"] = "failed"
        job_record["result"] = {"error": str(exc)}
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/jobs/qa")
def create_qa_job(req: QARequest):
    job_id = str(uuid.uuid4())[:8]
    job_record = {
        "job_id": job_id,
        "job_type": "qa_health",
        "serial": req.serial,
        "platform": req.package_name,
        "caption": req.apk_path or "Installed package health check",
        "status": "running",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "result": None,
    }
    JOB_HISTORY.insert(0, job_record)

    try:
        result = execute_qa_job(
            serial=req.serial,
            package_name=req.package_name,
            apk_path=req.apk_path,
            job_id=job_id,
        )
        job_record["status"] = "completed" if result.get("alive") else "failed"
        job_record["result"] = result
        return job_record
    except Exception as exc:
        job_record["status"] = "failed"
        job_record["result"] = {"error": str(exc)}
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/jobs")
def list_jobs():
    return {"total_jobs": len(JOB_HISTORY), "jobs": JOB_HISTORY}
