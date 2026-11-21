# Jan Sarathi (जन सारथी)
### Production-Grade Agentic Citizen–Government Interaction Platform

Jan Sarathi is an AI-powered, agentic citizen-to-government interaction platform designed to bridge the gap between Indian citizens and fragmented public grievance / service delivery systems.

Piloting initially in **Jaipur, Rajasthan** (covering Jaipur Municipal Corporation Heritage & Greater, JDA, and Rajasthan Sampark 181), the architecture is state-agnostic and built for nationwide expansion.

---

## Key Features

- **Voice-First Citizen Interaction (Whisper)**: Ingests natural spoken Hindi, English, and code-mixed queries via `faster-whisper`.
- **Supervisor–Specialist Multi-Agent Architecture (LangGraph)**:
  - **Intent Detection Agent**: Classifies grievance categories and tracks multi-turn slot memory.
  - **Dynamic Conversation Agent**: Formulates targeted questions to collect missing statutory fields and disambiguates municipal boundaries.
  - **Government Intelligence Agent**: Deterministically resolves responsible authorities (JMC Heritage vs Greater), officer tiers, and statutory resolution commitments.
  - **RAG Knowledge Agent**: Grounds procedural inquiries in official circulars and Citizen Charters using hybrid dense (embeddings) + sparse (BM25) search.
  - **Formulation Agent**: Synthesizes formal administrative complaint petitions citing Section 4 of the *Rajasthan Guaranteed Delivery of Public Services Act, 2011*.
  - **Human-In-The-Loop Approval Gate**: Enforces cryptographic SHA-256 consent verification (`payload_checksum_sha256`) before dispatch.
  - **Submission & Gateway Adapters**: Emits official 15-character Rajasthan grievance registration numbers (`RJ26...`).

---

## Architecture Overview

```
[Spoken Voice / Text] ──► [Whisper STT Engine] ──► [LangGraph Supervisor]
                                                         │
         ┌───────────────────────────────┬───────────────┴───────────────┬───────────────────────────────┐
         ▼                               ▼                               ▼                               ▼
[Intent & Slot Node]           [RAG Knowledge Node]           [Dynamic Q&A Node]              [Gov Intel Node]
(Category & Entity Slots)      (Hybrid Vector Retrieval)      (Corridor Disambiguation)       (JMC Ward & SLA Resolver)
         │                               │                               │                               │
         └───────────────────────────────┴───────────────┬───────────────┴───────────────────────────────┘
                                                         ▼
                                             [Complaint Formulation]
                                             (Drafts Legal Petition)
                                                         │
                                                         ▼
                                            [Human-In-The-Loop Gate]
                                            (Awaits Explicit Citizen Consent)
                                                         │
                                                         ▼
                                             [Submission Dispatch]
                                        (Jaipur Samadhan / 181 Gateway)
```

---

## Getting Started

### Prerequisites
- Python 3.12+
- PostgreSQL 16 with `pgvector`
- FFmpeg (for audio processing)

### Backend Setup

1. **Activate Virtual Environment**:
   ```bash
   cd backend
   source .venv/bin/activate
   ```

2. **Install Dependencies**:
   ```bash
   pip install -e .
   ```

3. **Database Migrations**:
   ```bash
   alembic upgrade head
   ```

4. **Run Development Server**:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

### Running Test Suite

```bash
pytest tests
```
*Current test suite: 134 passing tests.*

---

## License
Apache-2.0
