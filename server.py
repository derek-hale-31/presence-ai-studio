
import os
import json
import base64
import urllib.request
import hmac
import time
import threading

from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict, field_validator
from magic_hour import Client

app = FastAPI(title="Presence AI Studio")

@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
        "script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    )
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


_GENERATION_WINDOW_SECONDS = 300
_GENERATION_LIMIT = 5
_generation_attempts = {}
_generation_lock = threading.Lock()


def enforce_generation_rate_limit(client_ip: str):
    now = time.monotonic()
    with _generation_lock:
        recent = [
            stamp for stamp in _generation_attempts.get(client_ip, [])
            if now - stamp < _GENERATION_WINDOW_SECONDS
        ]
        if len(recent) >= _GENERATION_LIMIT:
            retry_after = max(1, int(_GENERATION_WINDOW_SECONDS - (now - recent[0])))
            _generation_attempts[client_ip] = recent
            raise HTTPException(
                status_code=429,
                detail="Too many video requests. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )
        recent.append(now)
        _generation_attempts[client_ip] = recent



app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://presence-ai-studio.onrender.com",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_methods=["*"],
    allow_headers=["Content-Type", "X-App-Password"],
)

class VideoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: str = Field(pattern="^(text|image)$")
    prompt: str = Field(min_length=1, max_length=2000)
    image_data: str | None = None
    character_name: str | None = Field(default=None, max_length=80)
    character_desc: str | None = Field(default=None, max_length=1000)

    @field_validator("prompt")
    @classmethod
    def prompt_must_contain_text(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Prompt cannot be blank")
        return value

def get_client():
    token = os.getenv("MAGIC_HOUR_API_KEY")
    if not token:
        raise HTTPException(503, "Server setup incomplete: MAGIC_HOUR_API_KEY is missing")
    return Client(token=token)


def require_app_access(password: str | None):
    expected = os.getenv("APP_ACCESS_PASSWORD")
    if not expected or len(expected) < 12:
        raise HTTPException(503, "Video features are locked until APP_ACCESS_PASSWORD is configured with at least 12 characters")
    if not password or not hmac.compare_digest(password, expected):
        raise HTTPException(401, "Studio access code is missing or incorrect")


def setup_status():
    missing = []
    if not os.getenv("MAGIC_HOUR_API_KEY"):
        missing.append("MAGIC_HOUR_API_KEY")
    access_password = os.getenv("APP_ACCESS_PASSWORD", "")
    if len(access_password) < 12:
        missing.append("APP_ACCESS_PASSWORD (minimum 12 characters)")
    return {"status": "healthy", "generation_enabled": not missing, "setup_required": missing}

@app.get("/")
def home():
    return FileResponse("index.html", media_type="text/html")

@app.get("/manifest.json")
def manifest():
    return FileResponse("manifest.json", media_type="application/manifest+json")

@app.get("/sw.js")
def service_worker():
    return FileResponse("sw.js", media_type="application/javascript")

@app.get("/health")
def health():
    return setup_status()

@app.get("/auth-check")
def auth_check(x_app_password: str | None = Header(default=None)):
    require_app_access(x_app_password)
    status = setup_status()
    if not status["generation_enabled"]:
        raise HTTPException(503, "Server setup is incomplete")
    return {"status": "authenticated", "generation_enabled": True}

@app.get("/magic-hour-check")
def magic_hour_check(x_app_password: str | None = Header(default=None)):
    require_app_access(x_app_password)
    try:
        get_client().v1.account.list()
        return {"status": "connected"}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Magic Hour connection failed")

@app.get("/estimate-image-video")
def estimate_image_video(type: str = "image", x_app_password: str | None = Header(default=None)):
    require_app_access(x_app_password)
    try:
        if type not in ("image", "text"):
            raise HTTPException(400, "Type must be image or text")

        tool = "text-to-video" if type == "text" else "image-to-video"
        client = get_client()
        estimate = client.v1.estimate.video.list(
            tool=tool,
            end_seconds=5.0,
            model="ltx-2.5",
            resolution="480p",
            audio=False
        )
        account = client.v1.account.list()

        return {
            "estimated_credits": estimate.estimated_credits,
            "credits_available": getattr(account, "credits", None),
            "tool": tool,
            "model": "ltx-2.5",
            "resolution": "480p",
            "duration": 5
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Estimate failed")

def upload_character_image(data_url):
    try:
        header, encoded = data_url.split(",", 1)
        image_bytes = base64.b64decode(encoded, validate=True)

        if len(image_bytes) > 2 * 1024 * 1024:
            raise HTTPException(413, "Image exceeds 2 MB")

        mime = header.split(";")[0].replace("data:", "")

        signatures = {
            "image/jpeg": image_bytes.startswith(bytes([255, 216, 255])),
            "image/png": image_bytes.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10])),
            "image/webp": image_bytes.startswith(b"RIFF") and image_bytes[8:12] == b"WEBP",
        }
        if not signatures.get(mime, False):
            raise HTTPException(400, "Image content does not match its declared format")

        extensions = {
            "image/jpeg": "jpg",
            "image/png": "png",
            "image/webp": "webp"
        }

        extension = extensions.get(mime)

        if not extension:
            raise HTTPException(400, "Unsupported image format")

        token = os.getenv("MAGIC_HOUR_API_KEY")

        upload_request = urllib.request.Request(
            "https://api.magichour.ai/v1/files/upload-urls",
            data=json.dumps({
                "items": [{
                    "type": "image",
                    "extension": extension
                }]
            }).encode(),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            },
            method="POST"
        )

        with urllib.request.urlopen(upload_request, timeout=30) as response:
            upload_data = json.loads(response.read())

        item = upload_data["items"][0]

        put_request = urllib.request.Request(
            item["upload_url"],
            data=image_bytes,
            headers={"Content-Type": mime},
            method="PUT"
        )

        with urllib.request.urlopen(put_request, timeout=60):
            pass

        return item["file_path"]

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Character image upload failed")

@app.post("/generate")
def generate_video(
    request: VideoRequest,
    http_request: Request,
    x_app_password: str | None = Header(default=None),
):
    require_app_access(x_app_password)
    client_ip = http_request.client.host if http_request.client else "unknown"
    enforce_generation_rate_limit(client_ip)
    if not request.prompt.strip():
        raise HTTPException(400, "Prompt is empty")

    if request.type == "image" and not request.image_data:
        raise HTTPException(400, "Image data is required for image-to-video")
    if request.type == "text" and request.image_data:
        raise HTTPException(400, "Image data is only accepted for image-to-video")
    if request.image_data and len(request.image_data) > 3 * 1024 * 1024:
        raise HTTPException(413, "Encoded image is too large")

    try:
        client = get_client()

        if request.image_data:
            image_path = upload_character_image(request.image_data)

            result = client.v1.image_to_video.generate(
                assets={"image_file_path": image_path},
                end_seconds=5.0,
                style={"prompt": request.prompt + (("\nCharacter consistency notes: " + request.character_desc) if request.character_desc else "")},
                audio=False,
                model="ltx-2.5",
                name="Presence AI - " + (request.character_name or "Character"),
                resolution="480p",
                wait_for_completion=False,
                download_outputs=False
            )

        else:
            result = client.v1.text_to_video.generate(
                end_seconds=5.0,
                style={"prompt": request.prompt + (("\nCharacter consistency notes: " + request.character_desc) if request.character_desc else "")},
                aspect_ratio="16:9",
                audio=False,
                model="ltx-2.5",
                name="Presence AI - " + (request.character_name or "Text Video"),
                resolution="480p",
                wait_for_completion=False,
                download_outputs=False
            )

        return {
            "status": "queued",
            "project_id": result.id,
            "credits_charged": result.credits_charged
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Video request failed")

@app.get("/video-status/{project_id}")
def video_status(project_id: str, x_app_password: str | None = Header(default=None)):
    require_app_access(x_app_password)
    if not project_id or len(project_id) > 160:
        raise HTTPException(400, "Invalid project ID")
    try:
        result = get_client().v1.video_projects.get(id=project_id)

        downloads = getattr(result, "downloads", []) or []

        video_url = None
        if downloads:
            video_url = getattr(downloads[0], "url", None)

        return {
            "project_id": result.id,
            "status": result.status,
            "video_url": video_url,
            "credits_charged": result.credits_charged
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Status check failed")
