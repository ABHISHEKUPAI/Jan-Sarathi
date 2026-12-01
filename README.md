# Jan Sarathi (जन सारथी)
### Production-Grade Agentic Citizen–Government Interaction Platform

Jan Sarathi is an AI-powered, agentic citizen-to-government interaction platform designed to bridge the gap between Indian citizens and fragmented public grievance / service delivery systems.

Piloting initially in **Jaipur, Rajasthan** (covering Jaipur Municipal Corporation Heritage & Greater, JDA, and Rajasthan Sampark 181), the architecture is headless, state-agnostic, and built for nationwide expansion across both Web PWA and native mobile applications.

---

## Key Features

- **Voice-First Citizen Interaction (Whisper)**: Ingests natural spoken Hindi, English, and code-mixed queries via `faster-whisper`.
- **Computer Vision Evidence Assessment (OpenCV)**:
  - Laplacian variance sharpness / blur pre-check ($Var < 95$).
  - Mean luminance evaluation ($30 \le \bar{Y} \le 240$) and EXIF GPS / timestamp extraction.
  - Category-specific defect contour verification (`road_defects`, `sanitation_garbage`, `street_lighting`).
  - Privacy and anti-selfie heuristic filter detecting face skin ratios ($> 0.45$).
- **Supervisor–Specialist Multi-Agent Architecture (LangGraph)**:
  - **Intent Detection Agent**: Classifies grievance categories and tracks progressive slot memory.
  - **Dynamic Conversation Agent**: Asks targeted questions to disambiguate municipal boundaries and shared corridors (e.g., JLN Marg, Tonk Road).
  - **Government Intelligence Agent**: Deterministically resolves responsible authorities (JMC Heritage vs Greater), ward boundaries, Level-1 officers, First Appellate Authorities, and statutory resolution commitments.
  - **RAG Knowledge Agent**: Grounds procedural inquiries in official circulars and Citizen Charters using hybrid dense (embeddings) + sparse (BM25) search.
  - **Formulation Agent**: Synthesizes formal administrative complaint petitions citing Section 4 of the *Rajasthan Guaranteed Delivery of Public Services Act, 2011*.
  - **Human-In-The-Loop Approval Gate**: Enforces cryptographic SHA-256 consent verification (`payload_checksum_sha256`) before dispatch.
  - **Submission & Gateway Adapters**: Dispatches approved complaints and issues official 15-character Rajasthan grievance registration numbers (`RJ26...`).
- **Community Issue Sharing & Upvoting**: Shareable public complaint links (`/?issue=<token>`) with citizen upvoting that boosts area and grievance priority scores.
- **Government Official & Authority Command Console (`/admin`)**:
  - Role-based access control (`official`, `authority_admin`) with area-wise priority ranking across wards and zones.
  - Automated SLA breach & 24-hour inaction watchdog with Level-2 escalation, Rajasthan Sampark 181 auto-refiling, official accountability watchlist, and show-cause notices.
- **Real-Time WebSocket Streaming (`/api/v1/ws/cases/{case_id}`)**:
  - Live agent status updates (`intent_agent`, `gov_intelligence_agent`, `rag_knowledge_agent`, `formulation_agent`).
  - Progressive token typing chunks (`MESSAGE_CHUNK`) for instant conversational feedback.
  - Turn completion envelopes (`turn_completed`) with citations and structured payloads.
- **Production Hardening & Abuse Prevention**:
  - Thread-safe sliding-window rate limiting with tiered quotas (`standard_limiter`, `heavy_media_limiter`, `submission_limiter`) and `Retry-After` headers.
  - Deep multi-subsystem `/health` and `/api/v1/health` probes measuring PostgreSQL latency, LangGraph agent readiness, CV, ASR, and WebSocket subsystems.

---

## Architecture Overview

```
[Spoken Voice / Photo Evidence / Text] 
                   │
                   ▼
       [FastAPI Headless Gateway]
    (Sliding Window Rate Limiter)
                   │
    ┌──────────────┴──────────────┐
    ▼                             ▼
[Whisper STT]              [OpenCV Pre-Check]
(faster-whisper)           (Blur, Light, EXIF)
    │                             │
    └──────────────┬──────────────┘
                   ▼
         [LangGraph State Machine]
                   │
    ┌──────────────┼──────────────┬──────────────┬──────────────┐
    ▼              ▼              ▼              ▼              ▼
[Intent &]    [RAG Knowledge] [Dynamic Q&A]  [Gov Intel]    [Evidence]
[Slot Node]   (Hybrid Search) (Corridor DB)  (JMC / SLA)    (Contour CV)
    │              │              │              │              │
    └──────────────┴──────────────┼──────────────┴──────────────┘
                                  ▼
                      [Complaint Formulation]
                      (Drafts Statutory Petition)
                                  │
                                  ▼
                     [Human-In-The-Loop Gate]
                     (Cryptographic SHA-256 Consent)
                                  │
                                  ▼
                       [Submission Gateway]
                     (Jaipur Samadhan / 181)
```

---

## API & WebSocket Endpoints

| Protocol | Route | Description | Rate Limit |
|---|---|---|---|
| `GET` | `/health`, `/api/v1/health` | Deep platform health and subsystem readiness | Public |
| `POST` | `/api/v1/auth/register` | Citizen onboarding | 60 req/min |
| `POST` | `/api/v1/auth/login` | JWT bearer token authentication | 60 req/min |
| `POST` | `/api/v1/cases/` | Initialize new citizen case | 60 req/min |
| `POST` | `/api/v1/cases/{id}/messages` | Multi-turn text chat with LangGraph agents | 60 req/min |
| `POST` | `/api/v1/cases/{id}/voice-turn` | Spoken audio upload with Whisper + LangGraph turn | 15 req/min |
| `POST` | `/api/v1/cases/{id}/evidence` | Upload & inspect evidence photo with OpenCV | 15 req/min |
| `POST` | `/api/v1/vision/verify-defect` | Defect verification and anti-selfie heuristic check | 15 req/min |
| `POST` | `/api/v1/cases/{id}/approve` | Cryptographic consent validation & submission unblocking | 10 req/min |
| `WS` | `/api/v1/ws/cases/{id}?token={jwt}` | Real-time WebSocket token and agent node stream | Authenticated |
| `POST` | `/api/v1/admin/auth/login` | Government official & main authority authentication | 60 req/min |
| `GET` | `/api/v1/admin/areas/priority` | Area-wise priority matrix ranked by urgency & inaction | Official / Authority |
| `GET` | `/api/v1/admin/complaints` | Priority-ordered grievance queue scoped by area/wing | Official / Authority |
| `PATCH` | `/api/v1/admin/complaints/{id}/status` | Official workflow transitions (`acknowledged`, `in_progress`, `resolved`, `rejected`) | Official / Authority |
| `POST` | `/api/v1/admin/complaints/{id}/reassign` | Reassign stalled grievances across officials or wings | Main Authority |
| `PATCH` | `/api/v1/admin/complaints/{id}/priority` | Manual priority override with audit reason | Main Authority |
| `GET` | `/api/v1/admin/officials/accountability` | Official inaction watchlist ranked by ignored repeated complaints | Main Authority |
| `GET` | `/api/v1/admin/officials/{id}/scorecard` | Official scorecard, stalled cases, and show-cause history | Main Authority |
| `POST` | `/api/v1/admin/officials/{id}/notices` | Issue formal warning / show-cause notice to official | Main Authority |
| `GET`/`POST` | `/api/v1/admin/officials` | List and provision scoped government official accounts | Main Authority |

---

## Getting Started

### Docker Setup (One-Command Start)

The full stack (**PostgreSQL 17**, **FastAPI backend**, and **React + Nginx frontend** on port `3000`) runs out of the box **without a `.env` file or any external API keys**.

```bash
git clone https://github.com/ABHISHEKUPAI/Jan-Sarathi.git
cd Jan-Sarathi

# Build and start all services in one command
docker compose up --build
```

Or build first and start separately:

```bash
docker compose build
docker compose up
```

> **Note on first build time:** The very first `docker compose build` / `docker compose up --build` typically takes **5–10 minutes** depending on your internet connection. This is expected because the backend image downloads and installs local AI, speech, and computer-vision dependencies (~250+ MB across `faster-whisper`, `ctranslate2`, `onnxruntime`, `av`, `opencv-python-headless`, and `langgraph`), and the frontend image installs npm dependencies and compiles the React/TypeScript bundle. Subsequent runs reuse Docker's cached layers and start in seconds.

#### What Starts Automatically
- **`postgres`** (`postgres:17`): Persistent PostgreSQL database with healthcheck.
- **`backend`** (port `8000` internal): Waits for Postgres, automatically runs `alembic upgrade head`, idempotently seeds the Jaipur authority registry, Citizen Charter RAG corpus, official accounts, and initial demo cases via `app.db.bootstrap`, and starts FastAPI + the SLA escalation watchdog.
- **`frontend`** (`ports: 3000:3000`): Serves the built React application via Nginx on **`http://localhost:3000`** and proxies `/api/` (REST + WebSockets) and `/health` to the backend.

#### Using the App (`http://localhost:3000`)
- **Citizen Portal (`/`)**: Click **One-Click Citizen Demo Login** to explore existing cases, or register a new citizen account.
- **Authority Console (`/admin`)**: Click **Government Official? Sign in to Authority Console** and use the one-click **Main Authority** (Commissioner) or **Zone Official** demo logins.
- **No Secret Keys Required**: All chat, RAG, photo quality/defect checks, tracking, community upvotes, and admin workflows run locally without API keys. Optional environment variables are documented in `.env.example` (if `GROQ_API_KEY` is unset, voice input falls back locally to `faster-whisper`).

#### Useful Docker Commands
```bash
docker compose up -d --build   # Build and run in background
docker compose ps              # Check container health
docker compose logs -f backend # Stream backend & migration logs
docker compose down            # Stop containers (keeps database volume)
docker compose down -v         # Stop containers and reset database volume
```

### Manual Local Setup

#### Prerequisites
- Python 3.12+
- Node.js 20+
- PostgreSQL 17
- FFmpeg (for audio processing)

#### Backend Setup

1. **Activate Virtual Environment**:
   ```bash
   cd backend
   source .venv/bin/activate
   ```

2. **Install Dependencies**:
   ```bash
   pip install -e .
   ```

3. **Database Migrations & Official Seeds**:
   ```bash
   alembic upgrade head
   python -m app.db.bootstrap
   ```

4. **Run Development Server**:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

#### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### Running Test Suite

```bash
cd backend
source .venv/bin/activate
pytest -v
```

*All 212 unit, integration, multimodal end-to-end, and WebSocket tests passing.*

---

## License
Apache-2.0
