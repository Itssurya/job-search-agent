"""
HTTP API + dashboard backend.

- Public: GET /health
- Bearer API_SECRET: POST /v1/run/daily, POST /v1/run/schedule-tick (cron every minute)
- Bearer API_SECRET: GET/POST /api/schedules, GET /api/jobs, POST /api/jobs/{id}/apply

Run locally:
  uvicorn api_server:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, FastAPI, HTTPException, Query, Security, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
import shutil
import os

import database
from agents.apply_agent import run_apply_agent
from config import API_SECRET, FRONTEND_ORIGINS, SCHEDULER_TZ
from main import run_cron_daily

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

bearer = HTTPBearer(auto_error=False)


def require_secret(creds: HTTPAuthorizationCredentials | None = Security(bearer)) -> None:
    if not API_SECRET:
        raise HTTPException(
            status_code=503,
            detail="API_SECRET is not set in environment; refusing to expose protected routes.",
        )
    token = (creds.credentials if creds else "") or ""
    if token != API_SECRET:
        raise HTTPException(status_code=401, detail="Invalid or missing bearer token")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        database.connect_db()
        database.create_table()
        if not database.list_schedule_slots():
            database.replace_schedule_slots(
                [
                    {"hour": 9, "minute": 0, "enabled": True, "label": "Morning"},
                    {"hour": 18, "minute": 0, "enabled": True, "label": "Evening"},
                ]
            )
            logger.info("Seeded default schedule slots (DB was empty).")
    except Exception as e:
        logger.warning("Startup DB init: %s", e)
    yield


app = FastAPI(title="Job Search Agent", version="1.1", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS or ["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/public-config")
def public_config():
    """Non-secret UI hints (frontend uses same timezone for display)."""
    return {"scheduler_tz": SCHEDULER_TZ}


@app.post("/v1/run/daily", dependencies=[Depends(require_secret)])
def trigger_daily(email_top: int = Query(20, ge=1, le=200)):
    try:
        return run_cron_daily(email_top_n=email_top)
    except Exception as e:
        logger.exception("run/daily failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e


def _scheduler_now():
    try:
        tz = ZoneInfo(SCHEDULER_TZ)
    except ZoneInfoNotFoundError as e:
        raise HTTPException(status_code=500, detail=f"Invalid SCHEDULER_TZ: {SCHEDULER_TZ}") from e
    return datetime.now(tz)


@app.post("/v1/run/schedule-tick", dependencies=[Depends(require_secret)])
def schedule_tick(email_top: int = Query(20, ge=1, le=200)):
    """
    Call every minute (cron-job.org). If current local time matches any enabled slot,
    runs the daily scrape+email once for that minute (deduped in DB).
    """
    now = _scheduler_now()
    slots = database.list_schedule_slots()
    enabled = [s for s in slots if s.get("enabled")]
    matched = any(s["hour"] == now.hour and s["minute"] == now.min for s in enabled)
    bucket = now.strftime("%Y-%m-%dT%H:%M")
    if not matched:
        return {"matched": False, "fired": False, "bucket": bucket, "tz": SCHEDULER_TZ}

    if not database.try_acquire_scheduler_bucket(bucket):
        return {"matched": True, "fired": False, "bucket": bucket, "reason": "already_fired_this_minute"}

    try:
        result = run_cron_daily(email_top_n=email_top)
        return {"matched": True, "fired": True, "bucket": bucket, "result": result}
    except Exception as e:
        logger.exception("schedule-tick run failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e


class ScheduleSlotIn(BaseModel):
    hour: int = Field(..., ge=0, le=23)
    minute: int = Field(..., ge=0, le=59)
    enabled: bool = True
    label: str = ""


class ScheduleSaveBody(BaseModel):
    slots: List[ScheduleSlotIn]


@app.get("/api/schedules", dependencies=[Depends(require_secret)])
def get_schedules():
    database.connect_db()
    return {"slots": database.list_schedule_slots(), "scheduler_tz": SCHEDULER_TZ}


@app.post("/api/schedules", dependencies=[Depends(require_secret)])
def save_schedules(body: ScheduleSaveBody):
    database.connect_db()
    try:
        saved = database.replace_schedule_slots([s.model_dump() for s in body.slots])
        return {"slots": saved, "scheduler_tz": SCHEDULER_TZ}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.post("/api/resume/upload", dependencies=[Depends(require_secret)])
async def upload_resume(file: UploadFile = File(...)):
    import config
    file_location = f"uploaded_{file.filename}"
    with open(file_location, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    config.RESUME_PATH = file_location
    
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            lines = f.readlines()
        with open(env_path, "w") as f:
            found = False
            for line in lines:
                if line.startswith("RESUME_PATH="):
                    f.write(f"RESUME_PATH={file_location}\n")
                    found = True
                else:
                    f.write(line)
            if not found:
                f.write(f"\nRESUME_PATH={file_location}\n")
                
    return {"message": "Resume uploaded successfully", "path": file_location}


def _parse_applied_query(raw: Optional[str]) -> Optional[bool]:
    """
    Query-string booleans are unreliable across clients/proxies.
    Accept: omit / empty / 'all' -> None; 'true'/'false'/0/1 -> bool.
    """
    if raw is None:
        return None
    s = str(raw).strip().lower()
    if s in ("", "all", "any"):
        return None
    if s in ("true", "1", "yes", "on"):
        return True
    if s in ("false", "0", "no", "off"):
        return False
    raise HTTPException(
        status_code=400,
        detail="Invalid query parameter 'applied'. Use true, false, or omit for all jobs.",
    )


@app.get("/api/jobs", dependencies=[Depends(require_secret)])
def list_jobs(
    limit: int = Query(100, ge=1, le=500),
    applied: Optional[str] = Query(None, description="true | false | omit for all"),
):
    database.connect_db()
    parsed = _parse_applied_query(applied)
    jobs = database.get_jobs(limit=limit, applied=parsed)
    return {"jobs": jobs, "count": len(jobs), "applied_filter": parsed}


@app.post("/api/jobs/{job_id}/apply", dependencies=[Depends(require_secret)])
def apply_job(job_id: int):
    database.connect_db()
    job = database.get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.get("applied"):
        raise HTTPException(status_code=400, detail="Already applied")
    link = job.get("link") or ""
    if not link:
        raise HTTPException(status_code=400, detail="Job has no link")
    ok = run_apply_agent(job_id, link)
    return {"ok": ok, "job_id": job_id}
