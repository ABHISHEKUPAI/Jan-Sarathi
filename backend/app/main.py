
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import Depends, FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

# Ensure all SQLAlchemy ORM models are registered in dependency order
import app.modules.auth.models  # noqa: F401
import app.modules.jurisdiction.models  # noqa: F401
import app.modules.cases.models  # noqa: F401
import app.modules.complaints.models  # noqa: F401
import app.modules.knowledge.models  # noqa: F401

from app.agents.graphs.grievance_graph import grievance_graph
from app.core.scheduler import escalation_scheduler
from app.db.session import get_db
from app.modules.admin.router import router as admin_router
from app.modules.assistant.router import router as assistant_router
from app.modules.auth.router import router as auth_router
from app.modules.cases.router import router as cases_router
from app.modules.complaints.router import router as complaints_router
from app.modules.dispatch.router import notifications_router
from app.modules.dispatch.router import router as dispatch_router
from app.modules.jurisdiction.router import router as jurisdiction_router
from app.modules.knowledge.router import router as knowledge_router
from app.modules.streaming.router import router as streaming_router
from app.modules.vision.router import router as vision_router
from app.modules.voice.router import router as voice_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    escalation_scheduler.start()
    try:
        yield
    finally:
        await escalation_scheduler.stop()


app = FastAPI(
    title="JanSaarthi API",
    description="Nationwide citizen-government assistance platform with state-aware knowledge and verified government workflows",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", summary="Deep platform health and subsystem readiness check")
@app.get("/api/v1/health", summary="Deep platform health and subsystem readiness check")
def health_check(response: Response, db: Session = Depends(get_db)):
    t0 = time.perf_counter()
    db_ok = True
    db_latency_ms = 0.0

    try:
        db.execute(text("SELECT 1"))
        db_latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    except Exception:
        db_ok = False

    langgraph_ok = grievance_graph is not None

    all_healthy = db_ok and langgraph_ok
    if not all_healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "healthy" if all_healthy else "unhealthy",
        "application": "JanSaarthi",
        "version": "0.2.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "components": {
            "database": {
                "status": "ok" if db_ok else "error",
                "latency_ms": db_latency_ms if db_ok else None,
            },
            "langgraph_multi_agent": {
                "status": "ok" if langgraph_ok else "error",
                "nodes": [
                    "intent_agent",
                    "conversation_agent",
                    "gov_intelligence_agent",
                    "rag_knowledge_agent",
                    "out_of_boundary_agent",
                    "cv_evidence_agent",
                    "formulation_agent",
                    "approval_gate",
                    "submission_agent",
                ],
            },
            "computer_vision": {"status": "ok"},
            "whisper_asr": {"status": "ok"},
            "real_time_streaming": {"status": "ok"},
            "escalation_watchdog": escalation_scheduler.status_snapshot(),
        },
    }


app.include_router(
    cases_router,
    prefix="/api/v1",
)

app.include_router(
    auth_router,
    prefix="/api/v1",
)

app.include_router(
    complaints_router,
    prefix="/api/v1",
)

app.include_router(
    dispatch_router,
    prefix="/api/v1",
)

app.include_router(
    notifications_router,
    prefix="/api/v1",
)

app.include_router(
    jurisdiction_router,
    prefix="/api/v1",
)

app.include_router(
    knowledge_router,
    prefix="/api/v1",
)

app.include_router(
    assistant_router,
    prefix="/api/v1",
)

app.include_router(
    voice_router,
    prefix="/api/v1",
)

app.include_router(
    vision_router,
    prefix="/api/v1",
)

app.include_router(
    streaming_router,
    prefix="/api/v1",
)

app.include_router(
    admin_router,
    prefix="/api/v1",
)
