from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Presence AI Studio")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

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
