# Presence AI Studio

A mobile-first dark creative workspace for planning AI video projects and submitting video jobs to the Magic Hour API.

## Features

- Text-to-Video and Image-to-Video submission (LTX-2.5, 480p, 5 seconds)
- Credit estimate before submission for the selected mode
- Explicit confirmation before a generation request is sent
- Storyboard scene editor
- Local character library with reference images
- Project and generation status tracking
- Installable PWA shell for Android

## Deploy on Render

This repository includes `render.yaml`. Create or connect a Render Web Service using this repository and the Blueprint configuration.

Required environment variable:

- `MAGIC_HOUR_API_KEY`: your private Magic Hour API key. Set it in Render's Environment settings. Never put it in frontend code or commit it to GitHub.

The configured start command is:

```bash
uvicorn server:app --host 0.0.0.0 --port $PORT
```

Health check: `/health`

## Android

1. Open the deployed HTTPS service in Chrome on Android.
2. Open Chrome's menu.
3. Choose **Install app** or **Add to Home screen** (wording depends on Chrome version).

The app shell and storyboard/character/project metadata are stored locally in the browser on that device. Clearing browser site data can remove those local records.

## API routes

- `GET /` - web application
- `GET /health` - health check
- `GET /magic-hour-check` - verifies the Magic Hour account connection
- `GET /estimate-image-video?type=image|text` - estimates a 5-second 480p LTX-2.5 job
- `POST /generate` - submits a video generation job
- `GET /video-status/{project_id}` - checks job status

## Validation

The GitHub Actions workflow checks Python syntax, validates the inline frontend JavaScript with Node.js, and runs backend request-schema tests with Python's built-in `unittest` runner.

Run the checks locally with:

```bash
python -m py_compile server.py
python scripts/validate_frontend.py
python -m unittest discover -s tests -v
```

## Credit safety

Credit estimates are read-only. A video job is submitted only when a user presses **Video üret** and confirms the browser prompt. The API key remains server-side.

## Current limitations

- Storyboard and character library data are currently stored in browser local storage, not synced between devices.
- Character images can be supplied as references for Image-to-Video. Persistent multi-shot identity locking is not yet implemented.
- The app currently generates one 5-second clip per request. Multi-scene assembly and native Android packaging are future work.
