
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
        raise HTTPException(status_code=500, detail="API key missing.")
    return Client(token=token)

@app.get("/")
def home():
    return {
        "app": "Presence AI Studio",
        "status": "online"
    }

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/magic-hour-check")
def magic_hour_check():
    try:
        get_client().v1.account.list()
        return {
            "status": "connected",
            "message": "Magic Hour API key accepted!"
        }
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Magic Hour connection failed."
        )

@app.post("/generate")
def generate_video(request: VideoRequest):
    if request.type != "text":
        raise HTTPException(
            status_code=400,
            detail="Only text-to-video is enabled for now."
        )

    if not request.prompt.strip():
        raise HTTPException(
            status_code=400,
            detail="Prompt cannot be empty."
        )

    try:
        client = get_client()

        estimate = client.v1.estimate.video.list(
            tool="text-to-video",
            model="ltx-2.5",
            resolution="480p",
            end_seconds=5,
            audio=False
        )

        if estimate.estimated_credits > 300:
            raise HTTPException(
                status_code=400,
                detail="The estimated cost exceeds the test budget."
            )

        result = client.v1.text_to_video.generate(
            end_seconds=5,
            style={"prompt": request.prompt},
            aspect_ratio="16:9",
            audio=False,
            model="ltx-2.5",
            name="Presence AI Test Video",
            resolution="480p",
            wait_for_completion=False,
            download_outputs=False
        )

        return {
            "status": "queued",
            "project_id": result.id,
            "estimated_credits": estimate.estimated_credits,
            "message": "Video generation started!"
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Video generation request failed."
        )

@app.get("/video-status/{project_id}")
def video_status(project_id: str):
    try:
        project = get_client().v1.video_projects.get(
            id=project_id
        )

        downloads = getattr(project, "downloads", []) or []

        video_url = None
        if downloads:
            video_url = getattr(downloads[0], "url", None)

        return {
            "project_id": project.id,
            "status": project.status,
            "video_url": video_url,
            "credits_charged": project.credits_charged
        }

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Could not retrieve video status."
        )
