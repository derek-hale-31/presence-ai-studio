
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from magic_hour import Client

app = FastAPI(title="Presence AI Studio")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class VideoRequest(BaseModel):
    type: str
    prompt: str

def get_client():
    token = os.getenv("MAGIC_HOUR_API_KEY")
    if not token:
        raise HTTPException(500, "API key missing")
    return Client(token=token)

@app.get("/")
def home():
    return {"app": "Presence AI Studio", "status": "online"}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/magic-hour-check")
def magic_hour_check():
    try:
        get_client().v1.account.list()
        return {"status": "connected"}
    except Exception:
        raise HTTPException(502, "Magic Hour connection failed")

@app.post("/generate")
def generate_video(request: VideoRequest):
    if request.type != "text":
        raise HTTPException(400, "Text-to-video only for now")

    if not request.prompt.strip():
        raise HTTPException(400, "Prompt is empty")

    try:
        result = get_client().v1.text_to_video.create(
            end_seconds=5.0,
            style={"prompt": request.prompt},
            aspect_ratio="16:9",
            audio=False,
            model="ltx-2.5",
            name="Presence AI Test",
            resolution="480p",
        )

        return {
            "status": "queued",
            "project_id": result.id,
            "credits_charged": result.credits_charged
        }

    except Exception:
        raise HTTPException(502, "Video request failed")

@app.get("/video-status/{project_id}")
def video_status(project_id: str):
    try:
        result = get_client().v1.video_projects.check_result(
            id=project_id,
            wait_for_completion=False,
            download_outputs=False
        )

        return {
            "project_id": result.id,
            "status": result.status,
            "downloads": result.downloads
        }

    except Exception:
        raise HTTPException(502, "Status check failed")
