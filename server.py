from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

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

@app.get("/")
def home():
    return {
        "app": "Presence AI Studio",
        "status": "online",
        "message": "Backend is working!"
    }

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/generate")
def generate_video(request: VideoRequest):
    return {
        "status": "received",
        "message": "Your video request has reached Presence AI!",
        "type": request.type,
        "prompt": request.prompt
    }
