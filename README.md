# DriveGuard-AI

DriveGuard-AI is a driver-monitoring and fleet-telemetry prototype. The React dashboard sends browser camera frames to FastAPI for cabin analysis and receives cockpit telemetry over WebSocket. The backend combines driver observations and simulated vehicle signals into a risk score, stores fleet records in SQLite, and supports incident clips, geofences, alerts, and trip reports.

## Repository layout

| Path | Responsibility |
| --- | --- |
| `frontend/src/pages/` | Overview, live Cockpit, CrashSense, SafeTrace, Emergency, and Reports screens |
| `frontend/src/components/` | Cockpit video overlays and gauges, Copilot and rest-stop controls, telemetry charts, maps, blackbox playback, layout, and audio alerts |
| `frontend/src/services/` and `frontend/src/store/` | HTTP client, browser audio and speech, and Zustand state |
| `frontend/public/assets/audio/` | Bundled English, Urdu, and combined alert cues |
| `backend/main.py` and `backend/app/` | FastAPI entry point, API routes, settings, SQLAlchemy schemas, and database sessions |
| `backend/app/engine/` | Risk fusion, simulated telemetry, blackbox recording, PDF generation, and Telegram dispatch |
| `ai_models/` | Frame inference, preprocessing, and local face-enrollment source |
| `driverguard/` | Facial geometry, gaze, cabin detectors, biometric matching, tracking, inference workers, risk and alerts, audio, notifications, and recording helpers |
| `modules/analytics/` | Trip-report calculations and reporting helpers |
| `modules/copilot/` | Chat, prompt context, language detection, safety checks, sessions, telemetry, and speech |
| `modules/crash_sense/` | Telemetry simulation and analysis, anomaly classification, and severity scoring |
| `modules/safe_trace/` | GPS providers and simulation, geofences, rest-stop recommendations, incident management, and offline synchronization |
| `modules/emergency_response/` | Telegram notification provider |
| `app.py` and `dashboard_views.py` | Optional Streamlit simulator and Copilot interface |
| `docker-compose.yml` | Optional container setup for FastAPI and the Streamlit simulator |

## Local development

Use Python 3.11 and Node.js 20 or 22. Copy `.env.example` to `.env` at the repository root if you want to configure an external provider. Start the two services in separate terminals from the repository root. On Windows in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

On macOS or Linux, use `python3.11` to create the environment and `.venv/bin/python` for the last two commands.

```sh
cd frontend
npm ci
npm run dev
```

The React dashboard uses port 3000 and FastAPI uses port 8000. Open the dashboard through localhost and allow browser camera access to use live inference. Vite forwards `/api`, `/static`, and `/ws` to the backend. For a frontend build served by another host, configure the same paths on that host and enable WebSocket upgrades for `/ws`.

The backend creates a local SQLite database at `backend/driveguard.db` and seeds sample fleet records. Blackbox clips and generated reports are stored under `backend/storage/`. The optional Streamlit simulator can be started with `uv run streamlit run app.py`. Docker Compose serves that simulator on port 8501 alongside FastAPI. To use the React dashboard with the containerized backend, start Vite separately as shown above.

## API and features

Interactive API documentation is available at [FastAPI OpenAPI UI](http://localhost:8000/docs).

| Feature | Interface |
| --- | --- |
| Service status | `GET /api/health` |
| Cockpit state, camera analysis, and simulated anomalies | `/api/cockpit/*` and `WS /ws/cockpit` |
| Location history, geofences, and rest stops | `/api/gps/*`, `/api/geofences`, and `/api/poi/*` |
| Incident review and blackbox playback | `/api/incidents`, `/api/incidents/{incident_id}/blackbox`, and `/static/blackbox/` |
| Emergency notification checks | `/api/notifications/*` |
| Trip summary and PDF download | `GET /api/reports/trip-summary` and `POST /api/reports/trip-summary/pdf` |
| Copilot chat, voice queries, and alertness quiz | `/api/copilot/*` |

Set `GROQ_API_KEY` to enable Groq-backed Copilot responses and transcription. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` to enable Telegram delivery. The web email test records a simulated notification. The separate Python notification helper supports SMTP configuration through `.env.example`.

## Local model files

The repository includes inference and preprocessing code. Model weights, biometric enrollment artifacts, and training data are managed locally. To enable model-backed capabilities, put trusted files in `ai_models/trained_models/`.

| Local artifact | Purpose |
| --- | --- |
| `phone_yolo.pt`, `yolov8n.pt` | Dedicated phone detection and general COCO phone detection |
| `seatbelt_yolo.pt` | Seatbelt detection |
| `best.pt` | Mouth and yawn detection |
| `yolov8_drowsiness.pt` | Drowsiness detector |
| `owner_face_biometric.pkl` | Local face-matching enrollment artifact |

MediaPipe Face Mesh and OpenCV supply facial geometry and fallback detection. Local enrollment code reads reference photos from `data/authorized_driver/`. Keep those photos and the resulting biometric file private. Treat enrollment pickles as executable data and use only files you created or trust. The reusable detector modules also contain integration code for Keras and RF-DETR artifacts.

The dashboard, demo telemetry, and SQLite features use the source checkout without private model files. Live detection capabilities depend on the installed libraries, browser camera access, and the weights supplied locally.

## Development and verification

The frontend package defines `npm run build` for type-checking and bundling. For integration verification, check the health route, cockpit WebSocket, camera permissions, the SafeTrace incident player, and PDF export in a local development session. Configure test credentials separately if you need to exercise external providers.
