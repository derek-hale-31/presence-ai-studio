from fastapi import FastAPI

app = FastAPI(title="Presence AI Studio")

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
