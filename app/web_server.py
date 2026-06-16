"""FastAPI web server — phone provides mic and speakers, laptop runs the brain."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.welcomer_service import WelcomerService

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
load_dotenv(ROOT / ".env")

service = WelcomerService()

app = FastAPI(title="Wedding Welcomer")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class WelcomeTextRequest(BaseModel):
    text: str = Field(min_length=1)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/ui")
def api_ui() -> dict:
    return service.ui_payload()


@app.post("/api/welcome")
def api_welcome_text(body: WelcomeTextRequest) -> dict:
    try:
        return service.welcome_text(body.text).to_dict()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/welcome/audio")
async def api_welcome_audio(audio: UploadFile = File(...)) -> dict:
    try:
        data = await audio.read()
        if not data:
            raise HTTPException(status_code=400, detail="Empty audio upload")
        return service.welcome_audio(data).to_dict()
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/reload-config")
def api_reload_config() -> dict:
    service.reload_config()
    return {"ok": True, "ui": service.ui_payload()}


@app.post("/api/test-audio")
def api_test_audio() -> dict:
    try:
        return service.test_audio().to_dict()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/wake-reply-pool")
def api_wake_reply_pool() -> dict:
    try:
        return {"pool": service.get_wake_reply_pool()}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/wake-reply")
def api_wake_reply() -> dict:
    try:
        return service.wake_reply()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
