
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.modules.assistant.router import router as assistant_router
from app.modules.auth.router import router as auth_router
from app.modules.cases.router import router as cases_router
from app.modules.complaints.router import router as complaints_router
from app.modules.dispatch.router import router as dispatch_router
from app.modules.jurisdiction.router import router as jurisdiction_router
from app.modules.knowledge.router import router as knowledge_router
from app.modules.streaming.router import router as streaming_router
from app.modules.vision.router import router as vision_router
from app.modules.voice.router import router as voice_router

app = FastAPI(
    title="JanSaarthi API",
    description="Nationwide citizen-government assistance platform with state-aware knowledge and verified government workflows",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "JanSaarthi",
        "version": "0.2.0",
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
