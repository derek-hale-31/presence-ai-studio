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

@app.get("/magic-hour-check")
def magic_hour_check():
    token = os.getenv("MAGIC_HOUR_API_KEY")

    if not token:
        raise HTTPException(
            status_code=500,
            detail="Magic Hour API key is missing."
        )

    try:
        client = Client(token=token)
        client.v1.account.list()

        return {
            "status": "connected",
            "message": "Magic Hour API key accepted!"
        }

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Magic Hour connection failed. Check API key."
        )
