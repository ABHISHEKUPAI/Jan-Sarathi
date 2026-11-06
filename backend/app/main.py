
from fastapi import FastAPI

from app.modules.cases.router import router as cases_router


app = FastAPI(
    title="CivicOS API",
    description="A multilingual citizen government workflow platform",
    version="0.1.0",
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "CivicOS",
        "version": "0.1.0",
    }


app.include_router(
    cases_router,
    prefix="/api/v1",
)
